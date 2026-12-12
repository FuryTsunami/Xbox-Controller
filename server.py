"""Phone-as-Xbox-controller receiver for Windows.  Run: python server.py"""
import asyncio, datetime, ipaddress, json, secrets, socket, ssl
from pathlib import Path
from aiohttp import web, WSMsgType
import vgamepad as vg
from cryptography import x509
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

HERE, PORT = Path(__file__).parent, 8443
PIN = f"{secrets.randbelow(10000):04d}"
B = vg.XUSB_BUTTON
BUTTONS = {n: getattr(B, "XUSB_GAMEPAD_" + v) for n, v in {
    "A": "A", "B": "B", "X": "X", "Y": "Y", "LB": "LEFT_SHOULDER", "RB": "RIGHT_SHOULDER",
    "LS": "LEFT_THUMB", "RS": "RIGHT_THUMB", "VIEW": "BACK", "MENU": "START", "GUIDE": "GUIDE",
    "UP": "DPAD_UP", "DOWN": "DPAD_DOWN", "LEFT": "DPAD_LEFT", "RIGHT": "DPAD_RIGHT"}.items()}

def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect(("10.255.255.255", 1))
    ip = s.getsockname()[0]
    s.close()
    return ip

def make_cert(ip):
    """Gyro only works over HTTPS, so create a self-signed certificate."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, ip)])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=365))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(ip))]), False)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), False)
            .sign(key, hashes.SHA256()))
    (HERE / "cert.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (HERE / "key.pem").write_bytes(key.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))

def apply(pad, s):
    pad.reset()
    for n in s.get("b", []):
        if n in BUTTONS:
            pad.press_button(button=BUTTONS[n])
    c = lambda v, lo=-1.0: max(lo, min(1.0, float(v)))
    pad.left_joystick_float(c(s.get("lx", 0)), c(s.get("ly", 0)))
    pad.right_joystick_float(c(s.get("rx", 0)), c(s.get("ry", 0)))
    pad.left_trigger_float(c(s.get("lt", 0), 0))
    pad.right_trigger_float(c(s.get("rt", 0), 0))
    pad.update()

async def index(_):
    return web.FileResponse(HERE / "controller.html")

async def socket_handler(request):
    if request.query.get("k") != PIN:
        raise web.HTTPForbidden()
    ws = web.WebSocketResponse(heartbeat=5)
    await ws.prepare(request)
    pad = vg.VX360Gamepad()          # each phone is its own player
    print("Phone connected:", request.remote)
    try:
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                try:
                    apply(pad, json.loads(msg.data))
                except (ValueError, TypeError, AttributeError):
                    pass
    finally:
        apply(pad, {})               # release everything
        del pad
        print("Phone disconnected")
    return ws

if __name__ == "__main__":
    ip = local_ip()
    make_cert(ip)
    ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    ctx.load_cert_chain(HERE / "cert.pem", HERE / "key.pem")
    app = web.Application()
    app.add_routes([web.get("/", index), web.get("/ws", socket_handler)])
    print(f"\nOpen this on your phone (same WiFi):\n\n  https://{ip}:{PORT}/?k={PIN}\n")
    web.run_app(app, host="0.0.0.0", port=PORT, ssl_context=ctx, print=None)
