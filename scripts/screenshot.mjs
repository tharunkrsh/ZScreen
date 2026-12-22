// Screenshot a company page's header and summary card at phone width, via the Chrome DevTools
// Protocol (Node 22+, no packages). Usage: node scripts/screenshot.mjs URL OUT.png [width]
// Used for docs/img/gsk-summary.png: node scripts/screenshot.mjs https://zscreen-credit.pages.dev/company/GSK docs/img/gsk-summary.png
import { spawn } from 'node:child_process';
import { writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const [url, out, width = '375'] = process.argv.slice(2);
const chrome = spawn('C:/Program Files/Google/Chrome/Application/chrome.exe', [
  '--headless=new', '--disable-gpu', '--hide-scrollbars', '--remote-debugging-port=9333',
  `--user-data-dir=${mkdtempSync(join(tmpdir(), 'zs-shot-'))}`, 'about:blank',
], { stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let targets;
for (let i = 0; i < 50; i++) {
  try { targets = await (await fetch('http://127.0.0.1:9333/json')).json(); break; } catch { await sleep(200); }
}
const page = targets.find((t) => t.type === 'page');
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r));
let id = 0; const waiting = new Map();
ws.addEventListener('message', (e) => { const m = JSON.parse(e.data); if (m.id && waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); } });
const send = (method, params = {}) => new Promise((r) => { const i = ++id; waiting.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const evaluate = async (expr) => (await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true })).result.result.value;

await send('Emulation.setDeviceMetricsOverride', { width: Number(width), height: 900, deviceScaleFactor: 2, mobile: true });
await send('Page.navigate', { url });
for (let i = 0; i < 100 && !(await evaluate("document.body && document.body.innerText.includes('credit profile')")); i++) await sleep(200);
await evaluate('document.fonts.ready.then(() => true)');
await sleep(1500); // chart animation
const box = await evaluate(`(() => { const h=[...document.querySelectorAll('h2')].find(e=>e.textContent.trim()==='Summary'); const r=h.closest('section').getBoundingClientRect(); return {bottom: r.bottom + scrollY + 16}; })()`);
await send('Emulation.setDeviceMetricsOverride', { width: Number(width), height: Math.ceil(box.bottom), deviceScaleFactor: 2, mobile: true });
await sleep(800);
const shot = await send('Page.captureScreenshot', { format: 'png', clip: { x: 0, y: 0, width: Number(width), height: Math.ceil(box.bottom), scale: 1 } });
writeFileSync(out, Buffer.from(shot.result.data, 'base64'));
console.log('wrote', out, Math.ceil(box.bottom), 'css px tall');
ws.close(); chrome.kill();
