// Usage: node shoot.mjs <outdir> <json-list of {name,url,wait,clip?,click?}>
import { spawn } from 'node:child_process';
import { writeFileSync, mkdirSync } from 'node:fs';
const [,, out, specFile] = process.argv;
const specs = JSON.parse((await import('node:fs')).readFileSync(specFile, 'utf8'));
mkdirSync(out, { recursive: true });
const PORT = 9333;
const chrome = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', [
  '--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${out}/../chrome-profile`,
  '--window-size=1440,900', '--hide-scrollbars', '--no-first-run', '--no-default-browser-check', 'about:blank'], { stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let ws; for (let i = 0; i < 50; i++) { try { const t = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); const p = t.find((x) => x.type === 'page'); if (p) { ws = p.webSocketDebuggerUrl; break; } } catch {} await sleep(200); }
const sock = new WebSocket(ws); await new Promise((r) => sock.addEventListener('open', r));
let id = 0; const pending = new Map();
sock.addEventListener('message', (e) => { const m = JSON.parse(e.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } });
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); sock.send(JSON.stringify({ id: i, method, params })); });
await send('Page.enable'); await send('Runtime.enable');
await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 2, mobile: false });
const log = [];
for (const s of specs) {
  await send('Page.navigate', { url: s.url });
  await sleep(s.wait || 4000);
  for (let i = 0; i < 30; i++) { const r = await send('Runtime.evaluate', { expression: "document.querySelectorAll('.ant-spin-spinning').length", returnByValue: true }); if (r.result?.result?.value === 0) break; await sleep(500); }
  if (s.click) { for (const label of s.click) { await send('Runtime.evaluate', { expression: `[...document.querySelectorAll('button')].find(b=>b.innerText.trim()===${JSON.stringify(label)})?.click()` }); await sleep(1200); } }
  const params = { format: 'png', captureBeyondViewport: false };
  if (s.clip) params.clip = { ...s.clip, scale: 1 };
  const r = await send('Page.captureScreenshot', params);
  writeFileSync(`${out}/${s.name}.png`, Buffer.from(r.result.data, 'base64'));
  const when = new Date().toISOString();
  log.push({ name: s.name, url: s.url, captured_at: when, viewport: '1440x900@2x', clip: s.clip || null, clicked: s.click || [] });
  console.log('shot', s.name, when);
}
writeFileSync(`${out}/capture_log.json`, JSON.stringify(log, null, 2));
sock.close(); chrome.kill();
