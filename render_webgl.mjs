#!/usr/bin/env node
/**
 * Zero-dependency Node 22 Hardware-GPU WebGL2 deterministic video renderer.
 * Uses built-in http, fs, path, child_process, fetch, and global WebSocket (CDP).
 *
 * Usage:
 *   node render_webgl.mjs --html /path/to/scene.html --root /path/to/serve_root \
 *     --duration 38.5 --fps 30 --probe --qa /path/to/qa_strip.jpg
 *   node render_webgl.mjs --html /path/to/scene.html --root /path/to/serve_root \
 *     --duration 38.5 --fps 30 --audio /path/to/mix.wav \
 *     --out /path/to/final_reel.mp4 --qa /path/to/qa_strip.jpg
 */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { spawn } from 'node:child_process';

function parseArgs(argv) {
  const out = { width: 1080, height: 1920, fps: 30, probe: false, probeFrames: 8, quality: 92, angle: 'auto', crf: 23, maxrate: '6M' };
  for (let i = 2; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--probe') out.probe = true;
    else if (a === '--html') out.html = path.resolve(argv[++i]);
    else if (a === '--root') out.root = path.resolve(argv[++i]);
    else if (a === '--out') out.out = path.resolve(argv[++i]);
    else if (a === '--qa') out.qa = path.resolve(argv[++i]);
    else if (a === '--audio') out.audio = path.resolve(argv[++i]);
    else if (a === '--duration') out.duration = parseFloat(argv[++i]);
    else if (a === '--fps') out.fps = parseInt(argv[++i], 10);
    else if (a === '--width') out.width = parseInt(argv[++i], 10);
    else if (a === '--height') out.height = parseInt(argv[++i], 10);
    else if (a === '--probe-frames') out.probeFrames = parseInt(argv[++i], 10);
    else if (a === '--quality') out.quality = parseInt(argv[++i], 10);
    else if (a === '--crf') out.crf = parseInt(argv[++i], 10);
    else if (a === '--angle') out.angle = argv[++i];
    else if (a === '--times') out.times = argv[++i].split(',').map(Number);
  }
  if (!out.html) throw new Error('--html is required');
  if (!out.root) out.root = path.dirname(out.html);
  if (!out.duration) out.duration = 5.0;
  return out;
}

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.svg': 'image/svg+xml',
  '.ttf': 'font/ttf',
  '.woff2': 'font/woff2',
  '.glb': 'model/gltf-binary',
  '.gltf': 'model/gltf+json',
  '.hdr': 'application/octet-stream',
  '.bin': 'application/octet-stream',
  '.wav': 'audio/wav',
  '.mp3': 'audio/mpeg',
};

function startServer(rootDir) {
  return new Promise((resolve) => {
    const srv = http.createServer((req, res) => {
      const urlPath = decodeURIComponent((req.url || '/').split('?')[0]);
      if (urlPath === '/favicon.ico') { res.writeHead(204); res.end(); return; }
      const full = path.join(rootDir, urlPath);
      if (!full.startsWith(rootDir)) { res.writeHead(403); res.end(); return; }
      fs.stat(full, (err, st) => {
        if (err || !st.isFile()) { res.writeHead(404); res.end('Not found: ' + urlPath); return; }
        const ext = path.extname(full).toLowerCase();
        res.writeHead(200, {
          'Content-Type': MIME[ext] || 'application/octet-stream',
          'Content-Length': st.size,
          'Access-Control-Allow-Origin': '*',
          'Cache-Control': 'no-cache',
        });
        fs.createReadStream(full).pipe(res);
      });
    });
    srv.listen(0, '127.0.0.1', () => {
      resolve({ srv, port: srv.address().port });
    });
  });
}

function findChrome() {
  const envBin = process.env.CHROME_BIN;
  if (envBin && fs.existsSync(envBin)) return envBin;
  const cands = ['/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/snap/bin/chromium'];
  for (const c of cands) if (fs.existsSync(c)) return c;
  // Fallback to HyperFrames / Playwright cached headless Chrome binaries (e.g. VPS SwiftShader)
  const cacheRoots = [
    path.join(os.homedir(), '.cache', 'hyperframes', 'chrome'),
    path.join(os.homedir(), '.cache', 'ms-playwright'),
  ];
  for (const root of cacheRoots) {
    if (!fs.existsSync(root)) continue;
    const stack = [root];
    while (stack.length) {
      const dir = stack.pop();
      let entries = [];
      try { entries = fs.readdirSync(dir, { withFileTypes: true }); } catch { continue; }
      for (const e of entries) {
        const full = path.join(dir, e.name);
        if (e.isDirectory()) stack.push(full);
        else if (e.isFile() && (e.name === 'chrome-headless-shell' || e.name === 'chrome')) {
          try { fs.accessSync(full, fs.constants.X_OK); return full; } catch {}
        }
      }
    }
  }
  throw new Error('No Chrome/Chromium binary found (set CHROME_BIN or install Chromium)');
}

function launchChrome(chromePath, width, height, angleMode) {
  const profileDir = fs.mkdtempSync(path.join(os.tmpdir(), 'wgl-chrome-'));
  const args = [
    '--headless=new',
    `--window-size=${width},${height}`,
    '--remote-debugging-port=0',
    `--user-data-dir=${profileDir}`,
    '--no-sandbox',
    '--disable-setuid-sandbox',
    '--disable-dev-shm-usage',
    '--disable-gpu-sandbox',
    '--ignore-gpu-blocklist',
    '--enable-webgl',
    '--enable-unsafe-swiftshader',
    '--hide-scrollbars',
    '--mute-audio',
    '--disable-background-timer-throttling',
    '--disable-renderer-backgrounding',
    '--no-first-run',
    '--no-default-browser-check',
  ];
  if (angleMode === 'gl') {
    args.push('--use-gl=angle', '--use-angle=gl', '--enable-gpu-rasterization');
  } else if (angleMode === 'egl') {
    args.push('--use-gl=angle', '--use-angle=gl-egl', '--enable-gpu-rasterization');
  } else if (angleMode === 'swiftshader') {
    args.push('--use-gl=angle', '--use-angle=swiftshader');
  }
  args.push('about:blank');

  const env = { ...process.env };
  if ((angleMode === 'gl' || angleMode === 'egl') && !env.DISPLAY) env.DISPLAY = ':1';
  const proc = spawn(chromePath, args, { env, stdio: ['ignore', 'ignore', 'pipe'] });
  return new Promise((resolve, reject) => {
    let buf = '';
    const timer = setTimeout(() => reject(new Error('Chrome startup timeout: ' + buf.slice(-400))), 25000);
    proc.stderr.on('data', (chunk) => {
      buf += chunk.toString();
      const m = buf.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (m) {
        clearTimeout(timer);
        resolve({ proc, wsUrl: m[1], profileDir });
      }
    });
    proc.once('exit', (code) => {
      clearTimeout(timer);
      reject(new Error(`Chrome exited early (${code}): ${buf.slice(-500)}`));
    });
  });
}

class CDPClient {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.seq = 1;
    this.pending = new Map();
    this.consoleErrors = [];
  }
  connect() {
    return new Promise((resolve, reject) => {
      const ws = new WebSocket(this.wsUrl);
      this.ws = ws;
      ws.addEventListener('open', () => resolve());
      ws.addEventListener('error', (e) => reject(e));
      ws.addEventListener('message', (ev) => {
        const msg = JSON.parse(String(ev.data));
        if (msg.id && this.pending.has(msg.id)) {
          const { res, rej } = this.pending.get(msg.id);
          this.pending.delete(msg.id);
          if (msg.error) rej(new Error(msg.error.message || JSON.stringify(msg.error)));
          else res(msg.result);
        } else if (msg.method === 'Runtime.exceptionThrown') {
          this.consoleErrors.push(msg.params.exceptionDetails?.text || 'exception');
        } else if (msg.method === 'Runtime.consoleAPICalled' && msg.params.type === 'error') {
          const t = (msg.params.args || []).map(a => a.value ?? a.description ?? '').join(' ');
          this.consoleErrors.push(t);
        }
      });
    });
  }
  send(method, params = {}) {
    const id = this.seq++;
    return new Promise((res, rej) => {
      this.pending.set(id, { res, rej });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  close() {
    try { this.ws.close(); } catch {}
  }
}

async function runWithAngle(opts, angleMode) {
  const { srv, port } = await startServer(opts.root);
  const chromePath = findChrome();
  const relHtml = path.relative(opts.root, opts.html).split(path.sep).map(encodeURIComponent).join('/');
  const pageUrl = `http://127.0.0.1:${port}/${relHtml}`;
  let chrome = null;
  let cdp = null;
  let ff = null;
  try {
    chrome = await launchChrome(chromePath, opts.width, opts.height, angleMode);
    const listRes = await fetch(`http://127.0.0.1:${new URL(chrome.wsUrl).port}/json/list`);
    const pages = await listRes.json();
    const target = pages.find(p => p.type === 'page') || pages[0];
    cdp = new CDPClient(target.webSocketDebuggerUrl);
    await cdp.connect();

    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: opts.width, height: opts.height, deviceScaleFactor: 1, mobile: false,
    });
    await cdp.send('Page.navigate', { url: pageUrl });

    // Wait for window.__ready === true (max 120s for GLB/HDRI load)
    const tReady0 = Date.now();
    let ready = false;
    while (Date.now() - tReady0 < 120000) {
      const r = await cdp.send('Runtime.evaluate', {
        expression: 'JSON.stringify({ ready: !!window.__ready, err: window.__error || null, gl: window.__glRenderer || "" })',
        returnByValue: true,
      });
      const st = JSON.parse(r.result.value || '{}');
      if (st.err) throw new Error('Scene error: ' + st.err);
      if (st.ready) {
        ready = true;
        console.log(`[WEBGL:${angleMode}] Ready in ${((Date.now() - tReady0)/1000).toFixed(2)}s | Renderer: ${st.gl}`);
        break;
      }
      await new Promise(r2 => setTimeout(r2, 200));
    }
    if (!ready) throw new Error('Timeout waiting for window.__ready. Errors: ' + cdp.consoleErrors.slice(-5).join(' | '));

    if (opts.probe) {
      const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'wgl-probe-'));
      const times = opts.times || Array.from({ length: opts.probeFrames }, (_, i) => {
        const frac = (i + 0.35) / opts.probeFrames;
        return Number(Math.min(opts.duration - 0.05, Math.max(0.05, opts.duration * frac)).toFixed(3));
      });
      const t0 = Date.now();
      for (let i = 0; i < times.length; i++) {
        const t = times[i];
        await cdp.send('Runtime.evaluate', {
          expression: `(async () => { await window.__seek(${t}); await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); return true; })()`,
          awaitPromise: true,
          returnByValue: true,
        });
        const shot = await cdp.send('Page.captureScreenshot', { format: 'jpeg', quality: opts.quality });
        fs.writeFileSync(path.join(tmpDir, `f_${String(i).padStart(2, '0')}.jpg`), Buffer.from(shot.data, 'base64'));
      }
      const wall = (Date.now() - t0) / 1000;
      console.log(`[WEBGL:${angleMode}] Captured ${times.length} probe frames in ${wall.toFixed(2)}s (${(wall/times.length*1000).toFixed(0)} ms/frame)`);
      const cols = times.length >= 6 ? 4 : Math.min(times.length, 4);
      const rows = Math.ceil(times.length / cols);
      const qaOut = opts.qa || opts.out || path.join(path.dirname(opts.html), 'qa_strip.jpg');
      fs.mkdirSync(path.dirname(qaOut), { recursive: true });
      await runProc('ffmpeg', [
        '-y', '-v', 'error',
        '-i', path.join(tmpDir, 'f_%02d.jpg'),
        '-vf', `scale=360:-1,tile=${cols}x${rows}:padding=4:margin=4:color=0x111118`,
        '-frames:v', '1', '-q:v', '3',
        qaOut,
      ]);
      fs.rmSync(tmpDir, { recursive: true, force: true });
      console.log(`[WEBGL:${angleMode}] Probe sheet -> ${qaOut}`);
      if (cdp.consoleErrors.length) console.log('[WEBGL] Console errors:', cdp.consoleErrors.slice(0, 8));
      return;
    }

    // Full streaming render straight into ffmpeg stdin (zero disk bloat!)
    if (!opts.out) throw new Error('--out is required for full render');
    fs.mkdirSync(path.dirname(opts.out), { recursive: true });
    const totalFrames = Math.max(1, Math.round(opts.duration * opts.fps));
    const ffArgs = [
      '-y', '-v', 'error',
      '-f', 'image2pipe', '-vcodec', 'mjpeg', '-framerate', String(opts.fps), '-i', '-',
    ];
    if (opts.audio && fs.existsSync(opts.audio)) {
      ffArgs.push('-i', opts.audio, '-map', '0:v:0', '-map', '1:a:0');
    } else {
      ffArgs.push('-map', '0:v:0');
    }
    ffArgs.push(
      '-c:v', 'libx264', '-preset', 'medium', '-crf', String(opts.crf),
      '-maxrate', opts.maxrate, '-bufsize', '12M',
      '-pix_fmt', 'yuv420p',
    );
    if (opts.audio && fs.existsSync(opts.audio)) {
      ffArgs.push('-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2', '-shortest');
    }
    ffArgs.push('-movflags', '+faststart', opts.out);

    ff = spawn('ffmpeg', ffArgs, { stdio: ['pipe', 'ignore', 'pipe'] });
    let ffErr = '';
    ff.stderr.on('data', d => { ffErr += d.toString(); });
    const ffDone = new Promise((res, rej) => {
      ff.once('close', code => code === 0 ? res() : rej(new Error(`ffmpeg exit ${code}: ${ffErr.slice(-500)}`)));
    });

    const t0 = Date.now();
    for (let f = 0; f < totalFrames; f++) {
      const t = Math.min(opts.duration, f / opts.fps);
      await cdp.send('Runtime.evaluate', {
        expression: `(async () => { await window.__seek(${t.toFixed(4)}); await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); return true; })()`,
        awaitPromise: true,
        returnByValue: true,
      });
      const shot = await cdp.send('Page.captureScreenshot', { format: 'jpeg', quality: opts.quality });
      const buf = Buffer.from(shot.data, 'base64');
      if (!ff.stdin.write(buf)) {
        await new Promise(res => ff.stdin.once('drain', res));
      }
      if ((f + 1) % 60 === 0 || f === totalFrames - 1) {
        const el = (Date.now() - t0) / 1000;
        console.log(`[WEBGL:${angleMode}] Frame ${f + 1}/${totalFrames} (${((f + 1) / el).toFixed(1)} fps, elapsed ${el.toFixed(1)}s)`);
      }
    }
    ff.stdin.end();
    await ffDone;
    console.log(`[WEBGL:${angleMode}] Video complete -> ${opts.out}`);

    if (opts.qa) {
      const fpsQa = 8.0 / Math.max(opts.duration, 1.0);
      await runProc('ffmpeg', [
        '-y', '-v', 'error', '-i', opts.out,
        '-vf', `fps=${fpsQa.toFixed(5)},scale=360:-1,tile=4x2:padding=4:margin=4:color=0x111118`,
        '-frames:v', '1', '-q:v', '3',
        opts.qa,
      ]);
      console.log(`[WEBGL:${angleMode}] QA strip -> ${opts.qa}`);
    }
  } finally {
    try { if (cdp) cdp.close(); } catch {}
    try { if (chrome?.proc) chrome.proc.kill('SIGKILL'); } catch {}
    try { if (chrome?.profileDir) fs.rmSync(chrome.profileDir, { recursive: true, force: true }); } catch {}
    try { srv.close(); } catch {}
  }
}

function runProc(cmd, args) {
  return new Promise((res, rej) => {
    const p = spawn(cmd, args, { stdio: ['ignore', 'ignore', 'pipe'] });
    let err = '';
    p.stderr.on('data', d => { err += d.toString(); });
    p.once('close', c => c === 0 ? res() : rej(new Error(`${cmd} exit ${c}: ${err.slice(-400)}`)));
  });
}

async function main() {
  const opts = parseArgs(process.argv);
  const modes = opts.angle === 'auto'
    ? (process.env.DISPLAY || fs.existsSync('/tmp/.X11-unix/X1') ? ['gl', 'swiftshader'] : ['swiftshader'])
    : [opts.angle];
  let lastErr = null;
  for (const m of modes) {
    try {
      await runWithAngle(opts, m);
      return;
    } catch (e) {
      lastErr = e;
      console.error(`[WEBGL:${m}] Failed: ${e.message}`);
    }
  }
  throw lastErr;
}

main().catch((e) => { console.error(e); process.exit(1); });
