"""Windows window for the phone controller. Serves both the phone app and the browser."""
import asyncio, ssl, threading, tkinter as tk
from tkinter import messagebox

try:
    import server                      # loads the virtual gamepad driver
    from aiohttp import web
except Exception as e:
    tk.Tk().withdraw()
    messagebox.showerror("Phone Controller", f"Could not start:\n{e}\n\nCheck that the ViGEmBus driver is installed.")
    raise SystemExit(1)

phones, error = 0, None

async def counted(request):
    global phones
    if request.query.get("k") != server.PIN:
        raise web.HTTPForbidden()
    phones += 1
    try:
        return await server.socket_handler(request)
    finally:
        phones -= 1

async def serve(ip):
    server.make_cert(ip)
    ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    ctx.load_cert_chain(server.HERE / "cert.pem", server.HERE / "key.pem")
    app = web.Application()
    app.add_routes([web.get("/", server.index), web.get("/ws", counted)])
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", 8443, ssl_context=ctx).start()   # browser
    await web.TCPSite(runner, "0.0.0.0", 8080).start()                    # phone app
    await asyncio.Event().wait()

def run(ip):
    global error
    try:
        asyncio.run(serve(ip))
    except Exception as e:
        error = str(e)

try:
    ip = server.local_ip()
except OSError:
    ip = "127.0.0.1"
    error = "No network found. Connect to WiFi and reopen."

root = tk.Tk()
root.title("Phone Controller")
root.configure(bg="#24272d", padx=36, pady=24)
root.resizable(False, False)

def label(text, size, color="#e8eaee"):
    w = tk.Label(root, text=text, font=("Segoe UI", size), bg="#24272d", fg=color, wraplength=440)
    w.pack(pady=3)
    return w

label("PIN", 11)
label(server.PIN, 40, "#5fd35f")
label(f"Phone app IP:  {ip}", 14)
url = f"https://{ip}:8443/?k={server.PIN}"
label(f"Or open in your phone’s browser:\n{url}", 11)
tk.Button(root, text="Copy link", command=lambda: (root.clipboard_clear(), root.clipboard_append(url))).pack(pady=8)
status = label("", 12)

def refresh():
    status.config(text=error or f"Phones connected: {phones}")
    root.after(500, refresh)

if not error:
    threading.Thread(target=run, args=(ip,), daemon=True).start()
refresh()
root.mainloop()
