#!/usr/bin/env node
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const candidates = [
  process.env.SNAP_SCRIPT,
  path.join(__dirname, 'snap.mjs'),
].filter(Boolean);

const target = candidates.find((p) => fs.existsSync(p));
if (!target) {
  console.error('[snap launcher] Error: snap.mjs not found. Reinstall the snap skill or set SNAP_SCRIPT.');
  process.exit(1);
}

const child = spawn(process.execPath, [target, ...process.argv.slice(2)], { stdio: 'inherit' });
child.on('exit', (code, signal) => {
  if (signal) process.kill(process.pid, signal);
  process.exit(code ?? 0);
});
