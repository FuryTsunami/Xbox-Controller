import { useEffect, useRef, useState } from 'react';
import { View, Text, TextInput, Pressable, StyleSheet, BackHandler } from 'react-native';
import { WebView } from 'react-native-webview';
import { DeviceMotion } from 'expo-sensors';
import * as ScreenOrientation from 'expo-screen-orientation';
import { useKeepAwake } from 'expo-keep-awake';
import html from './controller';

export default function App() {
  const [ip, setIp] = useState('');
  const [pin, setPin] = useState('');
  const [play, setPlay] = useState(false);
  const [ready, setReady] = useState(false);
  const web = useRef(null);
  const ws = useRef(null);
  const [type, setType] = useState('classic');
  useKeepAwake();

  useEffect(() => {
    const back = BackHandler.addEventListener('hardwareBackPress', () => {
      if (!play) return false;
      setPlay(false); setReady(false);
      return true;
    });
    return () => back.remove();
  }, [play]);

  useEffect(() => {
    ScreenOrientation.lockAsync(ScreenOrientation.OrientationLock.LANDSCAPE_RIGHT).catch(() => {});
  }, []);

  useEffect(() => {
    if (!play || !ready) return;
    let stopped = false, retry, sub;
    const run = (js) => web.current?.injectJavaScript(js + ';true;');
    const connect = () => {
      const s = new WebSocket(`ws://${ip.trim()}:8080/ws?k=${pin.trim()}`);
      ws.current = s;
      s.onopen = () => run('setStatus("Connected")');
      s.onclose = () => {
        if (stopped) return;
        run('setStatus("Not connected. Check IP, PIN and WiFi.")');
        retry = setTimeout(connect, 1500);
      };
    };
    connect();
    DeviceMotion.requestPermissionsAsync().then(() => {
      if (stopped) return;
      DeviceMotion.setUpdateInterval(16);
      sub = DeviceMotion.addListener(({ rotation: r }) => {
        if (!r) return;
        const d = 180 / Math.PI;
        run(`window.orient&&orient({alpha:${r.alpha * d},beta:${r.beta * d},gamma:${r.gamma * d}})`);
      });
    });
    return () => { stopped = true; clearTimeout(retry); sub?.remove(); ws.current?.close(); };
  }, [play, ready]);

  if (play) {
    return (
      <View style={styles.full}>
        <WebView ref={web} source={{ html: html[type] }} originWhitelist={['*']} scrollEnabled={false}
          onLoadEnd={() => setReady(true)}
          onMessage={(e) => ws.current?.readyState === 1 && ws.current.send(e.nativeEvent.data)} />
      </View>
    );
  }
  return (
    <View style={[styles.full, styles.center]}>
      <TextInput style={styles.input} placeholder="PC IP address" placeholderTextColor="#999"
        value={ip} onChangeText={setIp} keyboardType="numbers-and-punctuation" />
      <TextInput style={styles.input} placeholder="PIN" placeholderTextColor="#999"
        value={pin} onChangeText={setPin} keyboardType="number-pad" />
      <View style={styles.row}>
        {[['classic', 'Classic'], ['big', 'Big buttons']].map(([id, name]) => (
          <Pressable key={id} style={[styles.choice, type === id && styles.picked]} onPress={() => setType(id)}>
            <Text style={styles.label}>{name}</Text>
          </Pressable>
        ))}
      </View>
      <Pressable style={styles.button} onPress={() => ip && pin && setPlay(true)}>
        <Text style={styles.label}>Connect</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  full: { flex: 1, backgroundColor: '#24272d' },
  center: { alignItems: 'center', justifyContent: 'center', gap: 14 },
  input: { width: 260, padding: 14, borderRadius: 10, backgroundColor: '#14161a', color: '#fff', fontSize: 18 },
  button: { width: 260, padding: 14, borderRadius: 10, backgroundColor: '#107c10', alignItems: 'center' },
  row: { flexDirection: 'row', gap: 10 },
  choice: { width: 125, padding: 12, borderRadius: 10, backgroundColor: '#14161a', alignItems: 'center', borderWidth: 2, borderColor: '#14161a' },
  picked: { borderColor: '#d7263d' },
  label: { color: '#fff', fontSize: 18, fontWeight: '700' },
});
