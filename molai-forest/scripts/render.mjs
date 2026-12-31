#!/usr/bin/env node
// Render film frames in headless Chromium (SwiftShader) — supports proof stills & chunked manifests across 20 GitHub Actions workers.
import { createRequire } from 'module';
import http from 'http';
import fs from 'fs';
import path from 'path';
import { execSync } from 'child_process';

const args = process.argv.slice(2);
const opt = (n, d) => { const i = args.indexOf('--' + n); return i < 0 ? d : args.splice(i, 2)[1]; };
const manifestPath = opt('manifest', '');
const workerId = opt('worker', '0');
const page = opt('page', 'index.html');
const outName = opt('name', '');
const [out, qs = '', spec = '0'] = args;

const require = createRequire(import.meta.url);
let pw;
try { pw = require('playwright'); } catch { pw = require(path.join(execSync('npm root -g').toString().trim(), 'playwright')); }

const root = process.cwd();
const T = {
  '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript',
  '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.glb': 'model/gltf-binary', '.gltf': 'model/gltf+json', '.woff2': 'font/woff2',
};
const srv = http.createServer((q, r) => {
  const p = path.join(root, decodeURIComponent(q.url.split('?')[0]));
  if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'content-type': T[path.extname(p)] || 'application/octet-stream', 'cache-control': 'no-store' });
  fs.createReadStream(p).pipe(r);
});
await new Promise(r => srv.listen(0, '127.0.0.1', r));

fs.mkdirSync(out, { recursive: true });
const b = await pw.chromium.launch({
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox'],
});
const pg = await b.newPage();
const seen = new Set();
let bad = 0;
pg.on('console', m => {
  const t = m.text().slice(0, 1500);
  if (/GPU stall|no longer repeat|Unknown extension/.test(t) || seen.has(t)) return;
  seen.add(t);
  if (m.type() === 'error') bad = 1;
  console.log(t);
});
pg.on('pageerror', e => { bad = 1; console.log('PAGE ERROR', e.stack?.slice(0, 800)); });

try {
  if (manifestPath) {
    const tasks = JSON.parse(fs.readFileSync(manifestPath, 'utf8'))[workerId] || [];
    // Group consecutive tasks by shot_id so each look/scene loads only once per shot!
    const groups = [];
    for (const tk of tasks) {
      if (!groups.length || groups[groups.length - 1].shot_id !== tk.shot_id) {
        groups.push({ shot_id: tk.shot_id, look: tk.look, items: [tk] });
      } else {
        groups[groups.length - 1].items.push(tk);
      }
    }
    let done = 0;
    for (const g of groups) {
      const url = `http://127.0.0.1:${srv.address().port}/${page}?${qs}&shot=${encodeURIComponent(g.shot_id)}&look=${encodeURIComponent(g.look)}`;
      await pg.goto(url);
      await pg.waitForFunction('window.ready', null, { timeout: 180000 });
      console.log(`SHOT ${g.shot_id} ready`, JSON.stringify(await pg.evaluate('window.stats')));
      for (const it of g.items) {
        const fname = path.join(out, `frame_${String(it.global_idx).padStart(5, '0')}.png`);
        if (fs.existsSync(fname)) { done++; continue; }
        const info = await pg.evaluate(f => renderFrame(f), it.local_frame);
        fs.writeFileSync(fname + '.tmp', Buffer.from(await pg.evaluate('grab()'), 'base64'));
        fs.renameSync(fname + '.tmp', fname);
        done++;
        if (done % 10 === 0 || done === 1) console.log(`  [${done}/${tasks.length}] g=${it.global_idx} lf=${it.local_frame} ${info.ms}ms tris=${info.triangles}`);
      }
    }
    console.log(`WORKER ${workerId} DONE (${done} frames)`);
  } else {
    let frames = [];
    for (const p of spec.split(',')) {
      const m = p.match(/^(\d+)-(\d+)$/);
      if (m) for (let i = +m[1]; i <= +m[2]; i++) frames.push(i);
      else frames.push(+p);
    }
    await pg.goto(`http://127.0.0.1:${srv.address().port}/${page}?${qs}`);
    await pg.waitForFunction('window.ready', null, { timeout: 180000 });
    console.log('scene ready', JSON.stringify(await pg.evaluate('window.stats')));
    for (const f of frames) {
      const i = await pg.evaluate(f => renderFrame(f), f);
      const n = path.join(out, outName || (String(f).padStart(4, '0') + '.png'));
      fs.writeFileSync(n + '.tmp', Buffer.from(await pg.evaluate('grab()'), 'base64'));
      fs.renameSync(n + '.tmp', n);
      console.log(f, JSON.stringify(i));
    }
  }
} catch (e) {
  bad = 1;
  console.log('FAILED', e.message.slice(0, 800));
}
await b.close();
srv.close();
process.exit(bad);
