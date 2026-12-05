#!/usr/bin/env node
'use strict';
// 把「噜噜陪伴」规则块写进各 Agent 的全局记忆文件。
// 幂等：标记块已存在则整块替换，不会重复追加；文件不存在则跳过该 Agent，不新建。
//
// 用法：
//   node install-rules.js            # 只打印将改动哪些文件（默认 dry-run）
//   node install-rules.js --apply    # 真正写入

const fs = require('fs');
const os = require('os');
const path = require('path');

const BEGIN = '<!-- lulu-companion:begin -->';
const END = '<!-- lulu-companion:end -->';
const RULES_FILE = path.join(__dirname, 'AGENT-RULES.md');

const HOME = os.homedir();

function globUserMemory(baseDir) {
  if (!fs.existsSync(baseDir)) return [];
  const hits = [];
  for (const ent of fs.readdirSync(baseDir, { withFileTypes: true })) {
    if (ent.isDirectory() && /^user-.*-personal$/.test(ent.name)) {
      hits.push(path.join(baseDir, ent.name, 'MEMORY.md'));
    }
  }
  if (hits.length === 0) {
    const legacy = path.join(baseDir, 'MEMORY.md');
    if (fs.existsSync(legacy)) hits.push(legacy);
  }
  return hits;
}

const TARGETS = [
  { name: 'the agent runtime (DSH)', file: path.join(HOME, '.dsh', 'AGENTS.md') },
  { name: 'Codex', file: path.join(HOME, '.codex', 'AGENTS.md') },
  { name: 'Gemini CLI / Antigravity', file: path.join(HOME, '.gemini', 'GEMINI.md') },
  { name: 'ZCode', file: path.join(HOME, '.zcode', 'AGENTS.md') },
  { name: 'Claude Code', file: path.join(HOME, '.claude', 'CLAUDE.md') },
  { name: 'Qoder', file: path.join(HOME, '.qoder-cn', 'AGENTS.md') },
  { name: 'Qoder 国际版', file: path.join(HOME, '.qoder', 'AGENTS.md') },
  ...globUserMemory(path.join(HOME, '.workbuddy')).map((file) => ({ name: 'WorkBuddy', file })),
  ...globUserMemory(path.join(HOME, '.workbuddy-ai')).map((file) => ({ name: 'WorkBuddy 海外版', file })),
];

function readRules() {
  const raw = fs.readFileSync(RULES_FILE, 'utf8').trim();
  const b = raw.indexOf(BEGIN);
  const e = raw.indexOf(END);
  if (b < 0 || e < 0 || e < b) throw new Error('AGENT-RULES.md 缺少标记块');
  return raw.slice(b, e + END.length);
}

// 返回 { action, content }：action 为 create / replace / append / unchanged
function plan(existing, block) {
  if (existing === null) return { action: 'create', content: block + '\n' };
  const b = existing.indexOf(BEGIN);
  const e = existing.indexOf(END);
  if (b >= 0 && e > b) {
    const next = existing.slice(0, b) + block + existing.slice(e + END.length);
    return { action: next === existing ? 'unchanged' : 'replace', content: next };
  }
  const sep = existing.endsWith('\n') ? '\n' : '\n\n';
  return { action: 'append', content: existing + sep + block + '\n' };
}

function main() {
  const apply = process.argv.includes('--apply');
  const block = readRules();
  let changed = 0;

  for (const t of TARGETS) {
    let existing = null;
    try {
      existing = fs.readFileSync(t.file, 'utf8');
    } catch {
      existing = null;
    }
    if (existing === null) {
      console.log('跳过  ' + t.name + '：' + t.file + '（不存在）');
      continue;
    }
    const r = plan(existing, block);
    if (r.action === 'unchanged') {
      console.log('已最新 ' + t.name + '：' + t.file);
      continue;
    }
    changed++;
    console.log((apply ? '写入  ' : '待写  ') + t.name + '：' + t.file + '（' + r.action + '）');
    if (apply) fs.writeFileSync(t.file, r.content, 'utf8');
  }

  console.log('');
  if (!apply) {
    console.log('以上为预演。加 --apply 才真正写入。');
  } else {
    console.log('完成：改动 ' + changed + ' 个文件。');
  }
}

try {
  main();
} catch (e) {
  console.error('失败：' + (e && e.message));
  process.exit(1);
}
