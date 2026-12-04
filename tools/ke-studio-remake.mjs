// Làm lại (remake) bộ ảnh bằng KE Studio (C:\KE-Studio\dist\KE-Studio.html) — chạy ngầm, không tốn token.
// Dùng: node tools/ke-studio-remake.mjs <thư mục ảnh gốc> <thư mục ra> [--seed N]
// Cách làm: mở Edge headless qua Chrome DevTools Protocol, nạp ảnh vào ô chọn ảnh, bấm "🎲 Ngẫu nhiên" (mẫu sinh ngẫu nhiên,
// mỗi lần một kiểu khác), bấm "Áp dụng cho cả N ảnh", lấy các file JPG 1920 px vừa tạo, lưu 01.jpg, 02.jpg… vào thư mục ra.
// Số WhatsApp in lên ảnh: +84 855 555 490 (số chung mọi nick SM). Logo KE luôn có (app tự vẽ).
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';

const [inDir, outDir] = process.argv.slice(2);
if (!inDir || !outDir) { console.error('Dùng: node tools/ke-studio-remake.mjs <thư mục ảnh gốc> <thư mục ra>'); process.exit(2); }
const APP = 'file:///C:/KE-Studio/dist/KE-Studio.html';
const EDGE = ['C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe'].find(p => fs.existsSync(p));
const WA = '+84 855 555 490';
const imgs = fs.readdirSync(inDir).filter(f => /\.(jpe?g|png|heic|heif|webp)$/i.test(f)).sort().slice(0, 12).map(f => path.resolve(inDir, f));
if (!imgs.length) { console.error('Không có ảnh trong ' + inDir); process.exit(3); }
const port = 9300 + Math.floor(Math.random() * 500);
const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'ke-studio-'));
const edge = spawn(EDGE, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, '--no-first-run', '--disable-extensions',
  '--allow-file-access-from-files', '--window-size=1400,1000', 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const done = code => { try { edge.kill(); } catch (e) {} setTimeout(() => { try { fs.rmSync(prof, { recursive: true, force: true }); } catch (e) {} process.exit(code); }, 800); };
setTimeout(() => { console.error('Quá 3 phút, dừng.'); done(4); }, 180000);

let ws, id = 0; const wait = {};
const cdp = (method, params = {}) => new Promise((ok, bad) => { const i = ++id; wait[i] = { ok, bad }; ws.send(JSON.stringify({ id: i, method, params })); });
const js = async (expr) => { const r = await cdp('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
const until = async (expr, ms = 60000) => { const t = Date.now(); while (Date.now() - t < ms) { if (await js(expr)) return true; await sleep(400); } throw new Error('Hết giờ chờ: ' + expr); };

try {
  let list; for (let i = 0; i < 40; i++) { try { list = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); break; } catch (e) { await sleep(250); } }
  const page = list.find(t => t.type === 'page');
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((ok, bad) => { ws.onopen = ok; ws.onerror = bad; });
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id && wait[d.id]) { (d.error ? wait[d.id].bad : wait[d.id].ok)(d.error ? new Error(d.error.message) : d.result); delete wait[d.id]; } };
  await cdp('Page.enable'); await cdp('Runtime.enable'); await cdp('DOM.enable');
  await cdp('Page.navigate', { url: APP }); await until(`document.readyState === 'complete' && !!document.getElementById('files')`);
  // số WhatsApp chung + bật in số lên ảnh, rồi nạp lại để app đọc
  await js(`(() => { const k = 'ke-studio:pref'; let p = {}; try { p = JSON.parse(localStorage.getItem(k) || '{}'); } catch (e) {} p.wa = true; p.waNumber = ${JSON.stringify(WA)}; localStorage.setItem(k, JSON.stringify(p)); return 1; })()`);
  await cdp('Page.reload'); await sleep(500); await until(`document.readyState === 'complete' && !!document.getElementById('files')`);
  const { root } = await cdp('DOM.getDocument', { depth: -1 });
  const { nodeId } = await cdp('DOM.querySelector', { nodeId: root.nodeId, selector: '#files' });
  await cdp('DOM.setFileInputFiles', { nodeId, files: imgs });   // tự bắn sự kiện change (không bắn thêm, kẻo nạp ảnh 2 lần)
  const btn = t => `[...document.querySelectorAll('button')].find(b => b.textContent.trim().startsWith(${JSON.stringify(t)}))`;
  await until(`!!${btn('🎲')}`, 90000);
  await js(`${btn('🎲')}.click(), 1`);
  // 04/12 người dùng: mẫu GHÉP nhiều ảnh trong 1 khung → mỗi ảnh xuất ra đều chứa cả bộ, đăng lên bị lặp → chỉ xuất 1 ảnh.
  // Đếm số ô ảnh của mẫu: chạy renderSpec với danh sách ảnh bọc Proxy, đếm số lần lấy ảnh theo chỉ số.
  const slots = await js(`(() => { const hit = new Set(); const px = new Proxy(PS.photos, { get(t, k) { if (/^\\d+$/.test(String(k))) hit.add(String(k)); return t[k]; } });
    let n = 0; try { renderSpec(PS.spec, px, PS.assets, 0.2, false); } catch (e) {} return hit.size; })()`).catch(() => 1);
  const exportBtn = imgs.length > 1 && slots <= 1 ? 'Áp dụng cho cả' : 'Tải ảnh này';
  console.error(`mẫu có ${slots} ô ảnh → xuất ${exportBtn === 'Tải ảnh này' ? '1 ảnh' : imgs.length + ' ảnh'}`);
  await until(`!!${btn(exportBtn)}`, 60000); await sleep(800);
  await js(`${btn(exportBtn)}.click(), 1`);
  await until(`document.querySelectorAll('a[download]').length >= ${exportBtn === 'Tải ảnh này' ? 1 : imgs.length}`, 120000);
  // mỗi ảnh có thể có 2 thẻ a[download] cùng href → lấy theo href duy nhất
  const files = await js(`Promise.all([...new Map([...document.querySelectorAll('a[download]')].map(a => [a.href, a])).values()].map(async a => { const b = await (await fetch(a.href)).blob();
    const s = await new Promise(r => { const f = new FileReader(); f.onload = () => r(f.result.split(',')[1]); f.readAsDataURL(b); }); return { name: a.download, b64: s }; }))`);
  fs.mkdirSync(outDir, { recursive: true });
  files.forEach((f, i) => fs.writeFileSync(path.join(outDir, String(i + 1).padStart(2, '0') + '.jpg'), Buffer.from(f.b64, 'base64')));
  console.log(`OK ${files.length} ảnh → ${outDir} (${files.map(f => f.name.replace(/^KE_.*?_(?=[^_]+_[^_]+\.jpg$)/, '')).join(', ')})`);
  done(0);
} catch (e) { console.error('Lỗi: ' + e.message); done(1); }
