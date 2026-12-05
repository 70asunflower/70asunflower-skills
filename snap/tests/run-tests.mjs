#!/usr/bin/env node
/**
 * Integration tests for scripts/snap.mjs.
 * Run: node tests/run-tests.mjs
 * Test fixtures and outputs land in a temporary OS directory and are removed on exit.
 */
import { execFile } from 'node:child_process';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const testsDir = path.dirname(fileURLToPath(import.meta.url));
const skillRoot = path.resolve(testsDir, '..');
const SNAP = path.join(skillRoot, 'scripts', 'snap.mjs');
const OUT_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'snap-test-'));

const GIF_1PX = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';

function fixtureGood() {
  return `<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;font-family:sans-serif;background:#ffffff}
#target{width:640px;height:360px;background:#33aa77;color:#fff;display:flex;align-items:center;justify-content:center;gap:12px}
#target img{width:96px;height:96px}
.spacer{height:2600px}
</style></head><body>
<div id="target"><img src="${GIF_1PX}" alt="dot"><span>target box</span></div>
<div class="spacer"></div>
</body></html>`;
}

function fixtureVariant() {
  return fixtureGood().replace('background:#ffffff', 'background:#222222');
}

function fixtureBroken() {
  return `<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;font-family:sans-serif}
.box{width:200px;height:40px;overflow:hidden;border:1px solid #999}
.box p{margin:0}
.wide{width:2000px;height:50px;background:#ffcc00}
</style></head><body>
<img src="missing.png" alt="broken">
<div class="box"><p>This paragraph is much longer than the fixed height of its container so the rest of the text is visually clipped by the hidden overflow.</p></div>
<div class="wide"></div>
</body></html>`;
}

function fixtureClamped() {
  return `<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;font-family:sans-serif}
.ellipsis{width:100px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.clamp{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;width:120px}
</style></head><body>
<div class="ellipsis">This is very long text that ends with an ellipsis intentionally</div>
<div class="clamp">This is a two-line clamped paragraph that should not be flagged as defect</div>
</body></html>`;
}

function fixtureScheme() {
  return `<!doctype html><html><head><meta charset="utf-8"><title>init</title></head><body>
<script>document.title = 'scheme=' + (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');</script>
</body></html>`;
}

function fixtureDynamic() {
  return `<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;background:#ffffff;font:16px sans-serif}
#dyn{width:300px;height:40px;background:#eef2ff}
</style></head><body>
<div id="dyn"></div>
<script>document.getElementById('dyn').textContent = Math.random().toString(36).repeat(3);</script>
</body></html>`;
}

function fixtureTwoChanges() {
  return `<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;background:#ffffff;font:16px sans-serif}
.box{width:400px;height:80px;margin:20px;color:#ffffff;font-size:20px}
#a{background:#2266cc}
#b{background:#cc6622}
</style></head><body>
<div class="box" id="a">alpha 111</div>
<div style="height:400px"></div>
<div class="box" id="b">beta 222</div>
</body></html>`;
}

function fixtureTwoChangesVariant() {
  return fixtureTwoChanges().replace('alpha 111', 'alpha 999').replace('beta 222', 'beta 888');
}

function fixtureTallTop() {
  return fixtureGood().replace('<body>', '<body>\n<div style="height:40px;background:#dddddd"></div>');
}

function fixtureA11yBroken() {
  return `<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;background:#ffffff;font:16px sans-serif}
.pale{color:#c8c8c8;font-size:16px}
.tiny{font-size:9px}
a.small{display:inline-block;width:16px;height:16px;background:#dddddd}
</style></head><body>
<img src="${GIF_1PX}">
<p class="pale">low contrast paragraph text</p>
<span class="tiny">tiny</span>
<a class="small" href="#">x</a>
</body></html>`;
}

function fixtureA11yGood() {
  return `<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;background:#ffffff;color:#111111;font:16px sans-serif}
a{display:inline-block;width:64px;height:32px}
</style></head><body>
<img src="${GIF_1PX}" alt="dot" width="32" height="32">
<p>readable paragraph text</p>
<a href="#">link</a>
</body></html>`;
}

function fixtureManyOverflow() {
  const rows = Array.from({ length: 12 }, () => '<div style="width:3000px;height:10px;background:#eeeeee"></div>').join('\n');
  return `<!doctype html><html><head><meta charset="utf-8"><style>body{margin:0;font:16px sans-serif}</style></head><body>
${rows}
</body></html>`;
}

function fixtureDelayed() {
  return `<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;background:#ffffff;font:16px sans-serif}
#ready{width:320px;height:120px;background:#2255aa;color:#ffffff}
</style></head><body>
<div id="mount"></div>
<script>setTimeout(() => {
  const el = document.createElement('div');
  el.id = 'ready';
  el.textContent = 'async ready';
  document.getElementById('mount').appendChild(el);
}, 350);</script>
</body></html>`;
}

for (const [name, html] of [
  ['good.html', fixtureGood()],
  ['variant.html', fixtureVariant()],
  ['broken.html', fixtureBroken()],
  ['clamped.html', fixtureClamped()],
  ['scheme.html', fixtureScheme()],
  ['dynamic.html', fixtureDynamic()],
  ['two-a.html', fixtureTwoChanges()],
  ['two-b.html', fixtureTwoChangesVariant()],
  ['tall-top.html', fixtureTallTop()],
  ['a11y-broken.html', fixtureA11yBroken()],
  ['a11y-good.html', fixtureA11yGood()],
  ['overflow.html', fixtureManyOverflow()],
  ['delayed.html', fixtureDelayed()],
]) {
  fs.writeFileSync(path.join(OUT_DIR, name), html);
}

function runCli(args) {
  return new Promise((resolve) => {
    execFile(process.execPath, [SNAP, ...args], {
      cwd: OUT_DIR,
      timeout: 180000,
      maxBuffer: 32 * 1024 * 1024,
    }, (err, stdout, stderr) => {
      resolve({ code: err ? (typeof err.code === 'number' ? err.code : 1) : 0, stdout, stderr });
    });
  });
}

const pngDim = (name) => {
  const buf = fs.readFileSync(path.join(OUT_DIR, name));
  return { w: buf.readUInt32BE(16), h: buf.readUInt32BE(20) };
};

const tests = [];
const test = (name, fn) => tests.push({ name, fn });

test('default viewport screenshot is 1280x800', async () => {
  const r = await runCli(['good.html', '-o', 'shot-default.png']);
  assert.equal(r.code, 0, r.stderr);
  assert.deepEqual(pngDim('shot-default.png'), { w: 1280, h: 800 });
});

test('custom viewport is honored', async () => {
  const r = await runCli(['good.html', '--vw', '900', '--vh', '600', '-o', 'shot-viewport.png']);
  assert.equal(r.code, 0, r.stderr);
  assert.deepEqual(pngDim('shot-viewport.png'), { w: 900, h: 600 });
});

test('scale factor doubles the pixel size', async () => {
  const r = await runCli(['good.html', '--vw', '400', '--vh', '300', '--scale', '2', '-o', 'shot-scale.png']);
  assert.equal(r.code, 0, r.stderr);
  assert.deepEqual(pngDim('shot-scale.png'), { w: 800, h: 600 });
});

test('full page captures content beyond the viewport', async () => {
  const r = await runCli(['good.html', '--full', '-o', 'shot-full.png']);
  assert.equal(r.code, 0, r.stderr);
  const dim = pngDim('shot-full.png');
  assert.equal(dim.w, 1280);
  assert.ok(dim.h >= 2600, `expected height >= 2600, got ${dim.h}`);
});

test('selector crops to the element box', async () => {
  const r = await runCli(['good.html', '--selector', '#target', '-o', 'shot-selector.png']);
  assert.equal(r.code, 0, r.stderr);
  assert.deepEqual(pngDim('shot-selector.png'), { w: 640, h: 360 });
});

test('selector with --pad expands dimensions', async () => {
  const r = await runCli(['good.html', '--selector', '#target', '--pad', '10', '-o', 'shot-pad.png']);
  assert.equal(r.code, 0, r.stderr);
  assert.deepEqual(pngDim('shot-pad.png'), { w: 660, h: 380 });
});

test('clip crops to the given region', async () => {
  const r = await runCli(['good.html', '--clip', '10,20,300,200', '-o', 'shot-clip.png']);
  assert.equal(r.code, 0, r.stderr);
  assert.deepEqual(pngDim('shot-clip.png'), { w: 300, h: 200 });
});

test('unknown selector exits with code 5', async () => {
  const r = await runCli(['good.html', '--selector', '#nope']);
  assert.equal(r.code, 5);
});

test('missing arguments exits with code 2', async () => {
  const r = await runCli([]);
  assert.equal(r.code, 2);
});

test('audit of a clean page reports no defects', async () => {
  const r = await runCli(['good.html', '--audit', '-o', 'audit-good.json']);
  assert.equal(r.code, 0, r.stderr);
  const report = JSON.parse(r.stdout);
  assert.deepEqual(report.brokenImages, []);
  assert.deepEqual(report.clippedText, []);
  assert.equal(report.fontsReady, true);
  assert.ok(Number.isFinite(report.loadMs));
  const saved = JSON.parse(fs.readFileSync(path.join(OUT_DIR, 'audit-good.json'), 'utf8'));
  assert.equal(saved.scroll.clientWidth, 1280);
});

test('audit ignores intentional ellipsis and line clamp', async () => {
  const r = await runCli(['clamped.html', '--audit']);
  assert.equal(r.code, 0, r.stderr);
  const report = JSON.parse(r.stdout);
  assert.deepEqual(report.clippedText, []);
});

test('audit of a broken page detects the defects', async () => {
  const r = await runCli(['broken.html', '--audit']);
  assert.equal(r.code, 0, r.stderr);
  const report = JSON.parse(r.stdout);
  assert.ok(report.brokenImages.length >= 1, 'broken image not detected');
  assert.ok(report.brokenImages[0].src.includes('missing.png'));
  assert.ok(report.clippedText.length >= 1, 'clipped text not detected');
  assert.ok(report.scroll.scrollWidth > report.scroll.clientWidth, 'horizontal overflow not detected');
  assert.ok(report.overflow.length >= 1, 'overflow element not listed');
});

test('diff of identical screenshots reports zero differences', async () => {
  const a = await runCli(['good.html', '-o', 'diff-a.png']);
  const b = await runCli(['good.html', '-o', 'diff-b.png']);
  assert.equal(a.code, 0, a.stderr);
  assert.equal(b.code, 0, b.stderr);
  const r = await runCli(['--diff', 'diff-a.png', 'diff-b.png', '-o', 'diff-none.png']);
  assert.equal(r.code, 0, r.stderr);
  const summary = JSON.parse(r.stdout);
  assert.equal(summary.diffPixels, 0);
  assert.equal(summary.ratio, 0);
  assert.deepEqual(summary.regions, []);
  assert.equal(summary.regionCount, 0);
  assert.ok(fs.existsSync(path.join(OUT_DIR, 'diff-none.png')));
});

test('diff of different screenshots reports the changes', async () => {
  const a = await runCli(['good.html', '-o', 'diff-x.png']);
  const b = await runCli(['variant.html', '-o', 'diff-y.png']);
  assert.equal(a.code, 0, a.stderr);
  assert.equal(b.code, 0, b.stderr);
  const r = await runCli(['--diff', 'diff-x.png', 'diff-y.png', '-o', 'diff-real.png']);
  assert.equal(r.code, 0, r.stderr);
  const summary = JSON.parse(r.stdout);
  assert.ok(summary.ratio > 0.5, `expected ratio > 0.5, got ${summary.ratio}`);
  assert.ok(summary.bbox && summary.bbox.y1 >= summary.bbox.y0);
  assert.ok(fs.existsSync(path.join(OUT_DIR, 'diff-real.png')));
});

test('diff refuses images of different sizes', async () => {
  const small = await runCli(['good.html', '--vw', '400', '--vh', '300', '-o', 'diff-small.png']);
  const big = await runCli(['good.html', '-o', 'diff-big.png']);
  assert.equal(small.code, 0, small.stderr);
  assert.equal(big.code, 0, big.stderr);
  const r = await runCli(['--diff', 'diff-small.png', 'diff-big.png']);
  assert.equal(r.code, 6);
});

test('audit --strict gates a page with defects', async () => {
  const r = await runCli(['broken.html', '--audit', '--strict']);
  assert.equal(r.code, 7, r.stderr);
  const report = JSON.parse(r.stdout);
  assert.equal(report.verdict.status, 'fail');
  assert.equal(report.verdict.gated, true);
  assert.ok(report.verdict.gateFailed.includes('broken'), 'broken image did not trip the gate');
});

test('audit --fail-on passes a clean page', async () => {
  const r = await runCli(['good.html', '--audit', '--fail-on', 'broken,console']);
  assert.equal(r.code, 0, r.stderr);
  const report = JSON.parse(r.stdout);
  assert.equal(report.verdict.status, 'pass');
  assert.deepEqual(report.verdict.gateFailed, []);
});

test('audit rejects an unknown defect kind', async () => {
  const r = await runCli(['good.html', '--audit', '--fail-on', 'nope']);
  assert.equal(r.code, 2);
});

test('audit counts every defect beyond the list cap', async () => {
  const r = await runCli(['overflow.html', '--audit']);
  assert.equal(r.code, 0, r.stderr);
  const report = JSON.parse(r.stdout);
  assert.equal(report.counts.overflow, 12);
  assert.equal(report.overflow.length, 8);
  assert.equal(report.truncated.overflow, true);
});

test('audit reports broken images with an explicit status', async () => {
  const r = await runCli(['broken.html', '--audit']);
  const report = JSON.parse(r.stdout);
  assert.equal(report.brokenImages[0].status, 'failed');
  assert.equal(report.brokenImages[0].naturalWidth, 0);
});

test('--color-scheme light forces the light scheme', async () => {
  const r = await runCli(['scheme.html', '--audit', '--color-scheme', 'light']);
  assert.equal(r.code, 0, r.stderr);
  assert.match(JSON.parse(r.stdout).title, /scheme=light/);
});

test('--color-scheme dark forces the dark scheme', async () => {
  const r = await runCli(['scheme.html', '--audit', '--color-scheme', 'dark']);
  assert.equal(r.code, 0, r.stderr);
  assert.match(JSON.parse(r.stdout).title, /scheme=dark/);
});

test('--dark stays an alias of --color-scheme dark', async () => {
  const r = await runCli(['scheme.html', '--audit', '--dark']);
  assert.equal(r.code, 0, r.stderr);
  assert.match(JSON.parse(r.stdout).title, /scheme=dark/);
});

test('diff splits scattered changes into separate regions', async () => {
  const a = await runCli(['two-a.html', '-o', 'two-a.png']);
  const b = await runCli(['two-b.html', '-o', 'two-b.png']);
  assert.equal(a.code, 0, a.stderr);
  assert.equal(b.code, 0, b.stderr);
  const r = await runCli(['--diff', 'two-a.png', 'two-b.png', '-o', 'two-diff.png']);
  assert.equal(r.code, 0, r.stderr);
  const summary = JSON.parse(r.stdout);
  assert.ok(summary.regionCount >= 2, `expected at least 2 regions, got ${summary.regionCount}`);
  for (const region of summary.regions) {
    assert.ok(region.width < summary.width, 'a region spans the whole width, clustering failed');
    assert.ok(region.diffPixels > 0);
  }
});

test('diff --align top compares pages of different heights', async () => {
  const a = await runCli(['good.html', '--full', '-o', 'align-a.png']);
  const b = await runCli(['tall-top.html', '--full', '-o', 'align-b.png']);
  assert.equal(a.code, 0, a.stderr);
  assert.equal(b.code, 0, b.stderr);
  const r = await runCli(['--diff', 'align-a.png', 'align-b.png', '--align', 'top', '-o', 'align-top.png']);
  assert.equal(r.code, 0, r.stderr);
  const summary = JSON.parse(r.stdout);
  assert.equal(summary.aligned.mode, 'top');
  assert.equal(summary.aligned.cropped, true);
  assert.ok(summary.diffPixels > 0, 'top alignment should expose the vertical shift');
});

test('diff --align bottom absorbs a shift at the top', async () => {
  const top = await runCli(['--diff', 'align-a.png', 'align-b.png', '--align', 'top', '-o', 'align-top2.png']);
  const bottom = await runCli(['--diff', 'align-a.png', 'align-b.png', '--align', 'bottom', '-o', 'align-bottom.png']);
  assert.equal(bottom.code, 0, bottom.stderr);
  const topSummary = JSON.parse(top.stdout);
  const bottomSummary = JSON.parse(bottom.stdout);
  assert.equal(bottomSummary.aligned.mode, 'bottom');
  assert.ok(
    bottomSummary.diffPixels < topSummary.diffPixels,
    `bottom alignment (${bottomSummary.diffPixels}) should differ less than top (${topSummary.diffPixels})`,
  );
});

test('--ignore makes dynamic content deterministic', async () => {
  const a = await runCli(['dynamic.html', '--ignore', '#dyn', '-o', 'dyn-a.png']);
  const b = await runCli(['dynamic.html', '--ignore', '#dyn', '-o', 'dyn-b.png']);
  assert.equal(a.code, 0, a.stderr);
  assert.equal(b.code, 0, b.stderr);
  const r = await runCli(['--diff', 'dyn-a.png', 'dyn-b.png', '-o', 'dyn-diff.png']);
  assert.equal(r.code, 0, r.stderr);
  assert.equal(JSON.parse(r.stdout).diffPixels, 0);
});

test('--ignore with an unmatched selector does not fail', async () => {
  const r = await runCli(['good.html', '--ignore', '#nope', '-o', 'ignore-none.png']);
  assert.equal(r.code, 0, r.stderr);
  assert.match(r.stderr, /matched no element/);
});

test('--a11y detects contrast, size, alt and tap target issues', async () => {
  const r = await runCli(['a11y-broken.html', '--audit', '--a11y']);
  assert.equal(r.code, 0, r.stderr);
  const report = JSON.parse(r.stdout);
  for (const key of ['lowContrast', 'tinyText', 'missingAlt', 'smallTapTarget']) {
    assert.ok(report.counts[key] >= 1, `${key} not detected`);
  }
});

test('--a11y reports nothing on a readable page', async () => {
  const r = await runCli(['a11y-good.html', '--audit', '--a11y']);
  assert.equal(r.code, 0, r.stderr);
  const report = JSON.parse(r.stdout);
  for (const key of ['lowContrast', 'tinyText', 'missingAlt', 'smallTapTarget']) {
    assert.equal(report.counts[key], 0, `${key} false positive: ${JSON.stringify(report[key])}`);
  }
});

test('baseline check creates a baseline on the first run', async () => {
  const dir = 'baseline-create';
  fs.rmSync(path.join(OUT_DIR, dir), { recursive: true, force: true });
  fs.copyFileSync(path.join(OUT_DIR, 'good.html'), path.join(OUT_DIR, 'check-a.html'));
  const r = await runCli(['check-a.html', '--check', '--baseline-dir', dir, '--full']);
  assert.equal(r.code, 0, r.stderr);
  const out = JSON.parse(r.stdout);
  assert.equal(out.status, 'baseline-created');
  assert.ok(fs.existsSync(path.join(OUT_DIR, dir, `${out.key}.png`)));
});

test('baseline check passes an unchanged page', async () => {
  const dir = 'baseline-pass';
  fs.rmSync(path.join(OUT_DIR, dir), { recursive: true, force: true });
  fs.copyFileSync(path.join(OUT_DIR, 'good.html'), path.join(OUT_DIR, 'check-b.html'));
  await runCli(['check-b.html', '--check', '--baseline-dir', dir, '--full']);
  const r = await runCli(['check-b.html', '--check', '--baseline-dir', dir, '--full']);
  assert.equal(r.code, 0, r.stderr);
  const out = JSON.parse(r.stdout);
  assert.equal(out.status, 'pass');
  assert.equal(out.diffPixels, 0);
});

test('baseline check flags a changed page with exit code 8', async () => {
  const dir = 'baseline-change';
  fs.rmSync(path.join(OUT_DIR, dir), { recursive: true, force: true });
  const file = path.join(OUT_DIR, 'check-c.html');
  fs.copyFileSync(path.join(OUT_DIR, 'two-a.html'), file);
  await runCli(['check-c.html', '--check', '--baseline-dir', dir]);
  fs.writeFileSync(file, fixtureTwoChangesVariant());
  const r = await runCli(['check-c.html', '--check', '--baseline-dir', dir]);
  assert.equal(r.code, 8, r.stderr);
  const out = JSON.parse(r.stdout);
  assert.equal(out.status, 'changed');
  assert.ok(out.diffPixels > 0);
  assert.ok(fs.existsSync(out.current));
  assert.ok(fs.existsSync(out.diffImage));
});

test('baseline check updates the baseline on demand', async () => {
  const dir = 'baseline-update';
  fs.rmSync(path.join(OUT_DIR, dir), { recursive: true, force: true });
  const file = path.join(OUT_DIR, 'check-d.html');
  fs.copyFileSync(path.join(OUT_DIR, 'two-a.html'), file);
  await runCli(['check-d.html', '--check', '--baseline-dir', dir]);
  fs.writeFileSync(file, fixtureTwoChangesVariant());
  const update = await runCli(['check-d.html', '--check', '--baseline-dir', dir, '--update-baseline']);
  assert.equal(update.code, 0, update.stderr);
  assert.equal(JSON.parse(update.stdout).status, 'baseline-updated');
  const again = await runCli(['check-d.html', '--check', '--baseline-dir', dir]);
  assert.equal(again.code, 0, again.stderr);
  assert.equal(JSON.parse(again.stdout).status, 'pass');
});

test('--version prints the CLI version and exits 0', async () => {
  const r = await runCli(['--version']);
  assert.equal(r.code, 0, r.stderr);
  assert.match(r.stdout.trim(), /^snap \d+\.\d+\.\d+$/);
});

test('--json emits structured screenshot metadata on stdout', async () => {
  const r = await runCli(['good.html', '--selector', '#target', '--json', '-o', 'shot-json.png']);
  assert.equal(r.code, 0, r.stderr);
  const meta = JSON.parse(r.stdout);
  assert.equal(meta.path, 'shot-json.png');
  assert.equal(meta.width, 640);
  assert.equal(meta.height, 360);
  assert.ok(meta.bytes > 0);
  assert.ok(Number.isFinite(meta.loadMs));
  assert.deepEqual(pngDim('shot-json.png'), { w: 640, h: 360 });
});

test('--wait-for waits for asynchronously mounted elements', async () => {
  const r = await runCli(['delayed.html', '--wait-for', '#ready', '--selector', '#ready', '-o', 'shot-delayed.png']);
  assert.equal(r.code, 0, r.stderr);
  assert.deepEqual(pngDim('shot-delayed.png'), { w: 320, h: 120 });
});

test('--wait-for times out with exit code 5 when selector never appears', async () => {
  const r = await runCli(['good.html', '--wait-for', '#never-appears', '--wait-timeout', '350', '-o', 'shot-timeout.png']);
  assert.equal(r.code, 5, r.stderr);
});

test('--wait-for rejects an invalid CSS selector with exit code 2', async () => {
  const r = await runCli(['good.html', '--wait-for', 'div[', '--wait-timeout', '500', '-o', 'shot-bad-sel.png']);
  assert.equal(r.code, 2, r.stderr);
});

test('unreachable URL fails with exit code 4 instead of capturing an error page', async () => {
  const port = await new Promise((resolve, reject) => {
    const srv = net.createServer();
    srv.listen(0, '127.0.0.1', () => {
      const addr = srv.address();
      srv.close(() => resolve(addr.port));
    });
    srv.on('error', reject);
  });
  const r = await runCli([`http://127.0.0.1:${port}/`, '-o', 'shot-unreachable.png']);
  assert.equal(r.code, 4, r.stderr);
  assert.equal(fs.existsSync(path.join(OUT_DIR, 'shot-unreachable.png')), false);
});

test('audit resolves failed network resource URLs instead of opaque requestIds', async () => {
  const r = await runCli(['broken.html', '--audit']);
  assert.equal(r.code, 0, r.stderr);
  const report = JSON.parse(r.stdout);
  const netFail = report.consoleErrors.find((e) => e.type === 'network.failed');
  assert.ok(netFail, `expected a network.failed entry, got ${JSON.stringify(report.consoleErrors)}`);
  assert.ok(netFail.url.includes('missing.png'), `expected real resource URL, got ${netFail.url}`);
});

test('baseline check honors --align bottom when page height grows at the top', async () => {
  const dir = 'baseline-align';
  fs.rmSync(path.join(OUT_DIR, dir), { recursive: true, force: true });
  const file = path.join(OUT_DIR, 'check-align.html');
  fs.copyFileSync(path.join(OUT_DIR, 'good.html'), file);
  const init = await runCli(['check-align.html', '--check', '--full', '--baseline-dir', dir]);
  assert.equal(init.code, 0, init.stderr);
  fs.writeFileSync(file, fixtureTallTop());
  const strictRes = await runCli(['check-align.html', '--check', '--full', '--baseline-dir', dir]);
  assert.equal(strictRes.code, 8, strictRes.stderr);
  assert.equal(JSON.parse(strictRes.stdout).sizeMismatch, true);
  const alignedRes = await runCli(['check-align.html', '--check', '--full', '--align', 'bottom', '--baseline-dir', dir]);
  assert.equal(alignedRes.code, 0, alignedRes.stderr);
  const out = JSON.parse(alignedRes.stdout);
  assert.equal(out.status, 'pass');
  assert.equal(out.diffPixels, 0);
  assert.equal(out.aligned.mode, 'bottom');
  assert.equal(out.aligned.cropped, true);
});

test('--batch runs mixed screenshot, audit and check jobs in one browser session', async () => {
  const baseDir = 'batch-baseline';
  fs.rmSync(path.join(OUT_DIR, baseDir), { recursive: true, force: true });
  const cfgPath = path.join(OUT_DIR, 'batch-mix.json');
  fs.writeFileSync(cfgPath, JSON.stringify({
    defaults: { vw: 800, vh: 600 },
    jobs: [
      { id: 'shot-light', input: 'good.html', selector: '#target', output: 'batch-target.png' },
      { id: 'audit-dark', mode: 'audit', input: 'scheme.html', 'color-scheme': 'dark' },
      { id: 'audit-light', mode: 'audit', input: 'scheme.html', 'color-scheme': 'light' },
      { id: 'check-init', mode: 'check', input: 'good.html', baselineDir: baseDir },
    ],
  }, null, 2));
  const r = await runCli(['--batch', 'batch-mix.json', '-o', 'batch-summary.json']);
  assert.equal(r.code, 0, r.stderr);
  const summary = JSON.parse(r.stdout);
  assert.equal(summary.total, 4);
  assert.equal(summary.completed, 4);
  assert.equal(summary.passed, 4);
  assert.equal(summary.failed, 0);
  assert.deepEqual(pngDim('batch-target.png'), { w: 640, h: 360 });
  assert.match(summary.results[1].report.title, /scheme=dark/);
  assert.match(summary.results[2].report.title, /scheme=light/);
  assert.equal(summary.results[3].status, 'baseline-created');
  assert.ok(fs.existsSync(path.join(OUT_DIR, 'batch-summary.json')));
});

test('--batch isolates errors across jobs and returns the first failing exit code', async () => {
  const cfgPath = path.join(OUT_DIR, 'batch-isolate.json');
  fs.writeFileSync(cfgPath, JSON.stringify([
    { id: 'broken-audit', mode: 'audit', input: 'broken.html', strict: true },
    { id: 'clean-audit', mode: 'audit', input: 'good.html', strict: true },
    { id: 'clean-shot', input: 'good.html', vw: 400, vh: 300, output: 'batch-after-fail.png' },
  ], null, 2));
  const r = await runCli(['--batch', 'batch-isolate.json']);
  assert.equal(r.code, 7, r.stderr);
  const summary = JSON.parse(r.stdout);
  assert.equal(summary.total, 3);
  assert.equal(summary.completed, 3);
  assert.equal(summary.passed, 2);
  assert.equal(summary.failed, 1);
  assert.equal(summary.results[0].ok, false);
  assert.equal(summary.results[0].exitCode, 7);
  assert.equal(summary.results[1].ok, true);
  assert.deepEqual(summary.results[1].report.consoleErrors, []);
  assert.equal(summary.results[2].ok, true);
  assert.deepEqual(pngDim('batch-after-fail.png'), { w: 400, h: 300 });
});

test('--batch --fail-fast stops after the first failing job', async () => {
  const cfgPath = path.join(OUT_DIR, 'batch-fast.json');
  fs.writeFileSync(cfgPath, JSON.stringify([
    { id: 'missing-sel', input: 'good.html', selector: '#nope', output: 'batch-fast-1.png' },
    { id: 'skipped-shot', input: 'good.html', output: 'batch-fast-2.png' },
  ], null, 2));
  const r = await runCli(['--batch', 'batch-fast.json', '--fail-fast']);
  assert.equal(r.code, 5, r.stderr);
  const summary = JSON.parse(r.stdout);
  assert.equal(summary.total, 2);
  assert.equal(summary.completed, 1);
  assert.equal(summary.failed, 1);
  assert.equal(fs.existsSync(path.join(OUT_DIR, 'batch-fast-2.png')), false);
});

test('--batch rejects empty or invalid config files with exit code 2', async () => {
  fs.writeFileSync(path.join(OUT_DIR, 'batch-empty.json'), '[]');
  const r1 = await runCli(['--batch', 'batch-empty.json']);
  assert.equal(r1.code, 2);
  fs.writeFileSync(path.join(OUT_DIR, 'batch-bad.json'), '{not-json');
  const r2 = await runCli(['--batch', 'batch-bad.json']);
  assert.equal(r2.code, 2);
});

let passed = 0;
const failures = [];
try {
  for (const { name, fn } of tests) {
    try {
      await fn();
      passed++;
      process.stdout.write(`[PASS] ${name}\n`);
    } catch (err) {
      failures.push(name);
      process.stdout.write(`[FAIL] ${name}\n       ${String(err && err.message).split('\n').join('\n       ')}\n`);
    }
  }
} finally {
  fs.rmSync(OUT_DIR, { recursive: true, force: true });
}
process.stdout.write(`\n${passed} passed, ${failures.length} failed (${tests.length} total)\n`);
process.exitCode = failures.length ? 1 : 0;
