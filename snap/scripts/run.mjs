#!/usr/bin/env node
import { spawn } from 'node:child_process';
import path from 'node:path';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const candidates = [
  path.resolve(__dirname, '../../../../Zcode/snap/code/snap.mjs'),
  'D:/Projects/agent/Zcode/snap/code/snap.mjs',
  'D:/Project/Zcode/snap/code/snap.mjs'
];

const target = candidates.find(p => fs.existsSync(p));
if (!target) {
  console.error('[snap launcher] Error: snap.mjs not found in expected paths.');
  process.exit(1);
}

const child = spawn(process.execPath, [target, ...process.argv.slice(2)], { stdio: 'inherit' });
child.on('exit', code => process.exit(code ?? 0));
