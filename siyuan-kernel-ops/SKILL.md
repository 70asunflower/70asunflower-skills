---
name: siyuan-kernel-ops
description: "Safely search, read, create, edit, move, and batch-process a local SiYuan knowledge base via its Kernel HTTP API. Triggers: 思源 API, 思源笔记, 读笔记库, 批量改笔记, 思源端口, 思源内核, 上传附件到思源. Use whenever querying, organizing, or writing back to SiYuan (notebooks, docs, blocks, backlinks, attributes, SQL/full-text search, daily notes). Prefer block-level, idempotent edits; protect block IDs, references, and assets."
metadata:
  version: "3.6.0"
  target: "Agent runtimes + SiYuan"
---

# Agent runtimes × SiYuan — kernel operations

SiYuan is a **block graph**, not a folder of Markdown files. Block IDs, references, attributes, assets and backlinks are the user's data — protect them. Work through the Kernel HTTP API; never write `.sy`, SQLite, indexes or `conf.json`.

## Operating contract

1. **Resolve first.** Get the exact notebook/document/block ID before writing. Ambiguous match → show candidates and ask.
2. **Respect intent.** Search/read requests stay read-only — never turn a summary, checklist or suggested action into a write unless the user asked to change SiYuan.
3. **Read narrowly, write minimally.** Use the smallest stable block that satisfies the request.
4. **Be idempotent.** Re-running a task must not duplicate documents, headings or appended text.
5. **Verify every mutation.** `code:0` is not proof — read back and assert the postcondition (§5).
6. **Stop on inconsistency.** Never auto-retry an ambiguous write; re-read state, then decide.
7. **Confirm destructive actions immediately before doing them.** Never print, log or store the token.
8. **Edit from the live version.** To update an existing doc, `exportMdContent` its current content FIRST and edit from that export — a local md file is a stale starting point, never the rewrite base. Fold any user additions (images, hand-written blocks) into it before writing back, then write once (Q23 exists because this step was skipped in a live incident).

## 1. Connect

Precedence: `SIYUAN_URL` + `SIYUAN_TOKEN` → `SIYUAN_CONF` → `D:\MyData\Warehouse\siyuan-backup\conf\conf.json` → `%USERPROFILE%\SiYuan\conf\conf.json` → sibling `D:\MyData\*\conf\conf.json`. Several workspaces can coexist on one machine; `sy.py` tries every token it finds and keeps the first base a data endpoint accepts.

The Kernel API is plain HTTP `POST` + JSON. Use Python with `ensure_ascii=False` — Git Bash mangles Chinese inside inline `curl -d '{"data":"中文"}'`.

**Use the tested helpers shipped with this skill: `scripts/sy.py`** — `connect()` returns `(base, token)` after authenticating against a live kernel; `call(base, token, path, payload)` posts JSON and raises on `code != 0`. Both are already correct about port discovery, token rotation and encoding — do not re-implement them. **For whole-document surgery use `scripts/siyuan_surgery.py`** (baseline export → ZWSP-tolerant replacement → drain-aware Fix A → dual-marker verification; see Q1/Q13/Q20) — it encodes the traps below as code, so don't re-derive them per session.

```python
import sys; sys.path.insert(0, r"<skill dir>/scripts")
from sy import connect, call
base, token = connect()
notebooks = call(base, token, "/api/notebook/lsNotebooks")["notebooks"]
```

Replace `<skill dir>` with the skill's base directory. Smoke test: `python scripts/sy.py` (prints kernel URL, version, notebooks).

**Connection rules — every one of these has silently eaten writes:**

| Rule | Why |
|---|---|
| Treat `serverAddrs` as a hint: try each candidate URL **plus** `127.0.0.1:6806`, and accept only a base where the token passes `lsNotebooks` | A stale conf can list a dead port while the live kernel listens on 6806 under a different conf. A stale port may answer `200`/`code:0` for **everything** — including writes that are then dropped. |
| With several `conf.json` (profile-level vs workspace-level), choose by token, never by file mtime or declared port | An old workspace's token returns 401 on the live kernel; the config that looks newest can still be dead. |
| Validate with a data endpoint (`lsNotebooks` → `data.notebooks`), not `/api/system/version` | `version` answers on a dead/stale kernel. |
| Write only through `127.0.0.1` | A LAN entry in `serverAddrs` reads fine but silently discards writes. |
| Read `api.token` in full each time | The token rotates on reset; a truncated value yields misleading 401/404. |
| **`accessAuthCode` is not the API token** | Sending it yields `Lock screen password authentication failed` or `Auth failed [header: Authorization]` — both read as "locked screen / wrong token" and send you chasing the wrong fix. The API token is `api.token`; `accessAuthCode` only gates the web UI. |
| Confirm the live workspace from the kernel process, not the profile path | `Win32_Process CommandLine` carries `--workspace <dir>`; `system.workspaceDir` confirms it. `%USERPROFILE%\SiYuan` is often a leftover shell with no notebooks while the live workspace sits on another drive. |
| Pass `dangerouslyDisableSandbox: true` on kernel calls | The Bash sandbox blocks localhost and fails **silently**. |
| Never try to launch SiYuan | The sandbox cannot headless-start it; API access needs the desktop client already running. |
| Never restart/reset SiYuan, and close it before any git op on the workspace | SQLite write conflicts; the user closes it, not you. |

If no URL authenticates, report one diagnosis (not running / bad token / unreachable / malformed response). Reads may be retried after reconnecting; writes may not.

**Runtime note:** the "disable the sandbox" rule is about Bash sandboxes. On a Windows/PowerShell host there is usually no Bash tool at all — reach `127.0.0.1` directly from the PowerShell tool (or `python` invoked from it) and do not go hunting for a sandbox flag, and never switch shells just to satisfy a snippet written for Git Bash.

## 2. Resolve targets

Accept `siyuan://blocks/<id>` links and extract the ID.

| Need | Endpoint |
|---|---|
| Notebook list | `/api/notebook/lsNotebooks` |
| Notebook + human path → doc ID | `/api/filetree/getIDsByHPath` `{notebook, path}` |
| ID → human path (display/verify) | `/api/filetree/getHPathByID` |
| Keyword / natural language | `/api/search/fullTextSearchBlock` — `method` is a **number** (0 keyword / 1 query syntax / 2 SQL / 3 regex); a string fails with an unmarshal error. Whole-KB search runs in ms, so search first |
| Metadata, attributes, dates, bulk candidates | read-only `/api/query/sql` |

Zero results → search. One → use it. Several → disambiguate; never silently pick the first. Don't recursively walk the whole KB unless path lookup and search both fail.

**Title resolution (3.8.10+):** titles may contain `/` and rich text. Resolve by ID; never split an hpath on `/` or use title text as a unique key; treat `getHPathByID` as display metadata and verify any path built for `createDocWithMd` against the returned ID (Q9, `references/authoring-workflow.md`).

SQL: one `SELECT`/`WITH … SELECT` only, always `LIMIT` (default 50, max 500), escape user text, never `INSERT`/`UPDATE`/`DELETE`/`DROP`/`ALTER`/`PRAGMA`/`ATTACH`, and fetch full content only for selected candidates. Return compact results: title/context, notebook, hpath, block type, updated time, ID.

**Schema traps (Q27):** `blocks` has no `title` / `parentID` (use `content` / `parent_id`; `no such column: title` is the tell). `SUM(LENGTH(content))` double-counts `l`/`i`/`b` containers, so it can't be compared against a source file — count a `type` histogram instead. The index trails writes by seconds: verify on the live layer, not by an immediate SQL read-back.

## 3. Read

| Need | Endpoint |
|---|---|
| Whole doc as Markdown | `/api/export/exportMdContent` |
| One block's source | `/api/block/getBlockKramdown` (stale — see Q2) |
| Direct children | `/api/block/getChildBlocks` (live) |
| Human path | `/api/filetree/getHPathByID` |
| Type / parent | `/api/block/getBlockInfo` |
| Attributes | `/api/attr/getBlockAttrs` |
| On-screen block order | `/api/block/getDocBlocksOrders` |

For a large doc, read the outline/children first, then only the relevant blocks. Preserve `assets/...` links, block refs, query embeds, IAL attributes and code fences. An exported title that repeats the doc title is not a duplicate body heading — never delete it for that reason.

## 4. Write

| Intent | Operation |
|---|---|
| Edit one paragraph/heading/list/code block | `/api/block/updateBlock` with `id` |
| Append to a document/container | `/api/block/appendBlock` with **`parentID`** (not `id`, Q18) |
| Prepend | `/api/block/prependBlock` with **`parentID`** |
| Insert near a known block | `/api/block/insertBlock` with `previousID`/`nextID`/`parentID` |
| Create document | `/api/filetree/createDocWithMd` (returns the new doc id as a **plain string**). A `/` **anywhere** in the target path splits a level (Q9) — sanitize titles derived from filenames first (`I/O → IO`, `CPU/GPU → CPU 与 GPU`) |
| Rename / move document | `/api/filetree/renameDocByID` / `moveDocsByID` (confirm first). `updateBlock` **cannot** change a doc title — editing the H1 only rewrites the body heading; use `renameDocByID` |
| Set custom attributes | `/api/attr/setBlockAttrs` |
| Delete | only after explicit confirmation |

Use `dataType: "markdown"` unless you need exact DOM. Let the kernel mint IDs for genuinely new blocks.

**AV cells (3.8.12+):** primary-key cells may carry rich text or multiple blocks. Read them as rich text, not scalar strings; update attribute views through `/api/av/*`, never `updateBlock` an AV root (Q1).

**Whole-document replacement is exceptional** — it can rebuild descendants, change block IDs, break refs and detach attributes. Only when the user explicitly asks for a full rewrite: export + timestamped backup outside `data/`, hash it, inspect refs/assets, re-export and abort if the hash moved, get explicit confirmation, write once, verify. Never use "insert all new, then delete all old" as a safety pattern.

## 5. Verify

1. Resolve the exact ID and hpath.
2. Read the before-state.
3. Preflight: skip if already correct; detect duplicates by normalized content or an idempotency attribute (`custom-agent-op=<id>`; older docs may carry `custom-workbuddy-op`).
4. Write **exactly once**, require `code == 0`.
5. Read the after-state from `getChildBlocks` (live) and assert the postcondition — correct block/path, exact content, neighbours intact, no duplicate.

**Additive patches (insert-only work) verify by metrics, not by eyeballing.** Export the doc before and after (`/api/export/exportMdContent`) and assert all three: (1) heading count is **non-decreasing** — exactly equal when you added only paragraphs; (2) the character delta is close to what you inserted; (3) both your new marker string and an existing neighbour marker are present, and `getChildBlocks` shows them adjacent in the intended order. One comparison catches "landed in the wrong section" and "silently replaced something" without a full diff. Live reference: a paragraph-only patch moved 17055→17673 chars while headings stayed 49→49; two new `###` sections moved 75→78.

On failure: reconnect, re-read, decide whether it applied. Partially or ambiguously applied → stop and report; never issue a second write. Provably not applied → explain, retry only with approval.

**Reference links (`((<id> "<text>"))`) become inline text-marks, not `NodeBlockRef` nodes.** Verifying with `grep NodeBlockRef` reports zero even when every link works; count `"TextMarkType":"block-ref"` in the stored `.sy`, or read the block markdown back. A doc-link written into a parent page also expands into footnotes on export (Q22), so judge success from the stored layer, never from `exportMdContent`.

## 6. Batch

1. Build a read-only candidate list from `getChildBlocks`; filter by type/parent/content. **Never** select by timestamp prefix (Q6).
2. Show scope when impact is non-trivial; get confirmation for destructive or structural batches.
3. Chunk deterministically (default 20), sequential only — never parallel writes to one document.
4. Journal outside `data/`: IDs, before-hashes, intent, status, errors. No token, no note bodies.
5. Verify each item; stop on the first integrity failure; re-runs skip completed items.

## 7. Filesystem & sync safety

- `.sy` access is read-only diagnostics of last resort. Never modify `data/`, `storage/`, SQLite, indexes, history or sync metadata behind a running kernel.
- Never put the workspace inside a third-party sync drive. Backups: SiYuan snapshot/history/export, not ad-hoc file copies; a Git commit is not a consistent backup.
- Preserve `assets/` references; upload new files via `/api/asset/upload`.
- Don't start git commit/push, repo reset or data-repo maintenance unless asked.
- **Disaster recovery (read-only):** `<workspace>/history/<ts>-update|delete/<nb>/…/<doc>.sy` (~10 min cadence). Re-inserting a snapshot's kramdown **with its original `{: id=…}` lines restores block IDs**; v3 `.sy` nodes are `{ID, Type, Properties, Children}`.
- **Companion skills — don't duplicate them here:** the git backup/sync routine lives in `siyuan-backup-sync`; LaTeX/KaTeX cleanup and 公式入库 in `siyuan-markdown-formula-formatter`.

## 8. Quirks — symptom index (Q1–Q28, full details in `references/quirks.md`)

Every entry below cost real debugging or real data loss. Before writing, whole-doc surgery, or debugging a silent no-op, look up the matching Q-entry in `references/quirks.md`.

| Symptom | Entry |
|---|---|
| `code:0` but nothing changed | Q1, Q3, Q12, Q13 |
| Multi-paragraph markdown → only first paragraph landed | Q12 |
| Added table rows / edited list item → rest vanished | Q3 |
| Deleted a heading, orphan children remain | Q3 |
| Formula renders blank or shows raw LaTeX | Q4 |
| "看不到" but data is on disk | Q7 |
| Blocks landed at doc top or wrong order | Q5, Q11 |
| Bulk delete wiped real body blocks | Q6 |
| Child doc created one level too deep | Q9 |
| Whole callout / pasted article vanished | Q10 |
| Hand-built table has extra empty columns | Q14 |
| Verification count is double the truth | Q16 |
| Request times out right after a reload | Q17 |
| `Field [parentID] is required` | Q18 |
| Fresh doc still starts with a blank line | Q19 |
| `removeDoc` / `moveDocs` reports `block not found` | Q10, Q11 |
| Asset link points at a file that isn't there | Q10 |
| Doc won't drain to zero children while rebuilding | Q13 |
| Your edits and the user's newer manual edits race | Q20 |
| Freshly created doc "not found" by title search | Q21 |
| Parent page "gains" linked docs' content after a whole-doc rewrite | Q22 |
| User-inserted images vanish after a whole-doc rewrite from local md | Q23 |
| TOC lists only some children / dedupe misses an existing child doc | Q24 |
| Agent context flooded right after a write | Q25 |
| `TypeError: string indices must be integers` when reading a response | Q25 |
| `Lock screen password authentication failed` / `Auth failed [header: Authorization]` despite a correct-looking conf | Q26 |
| SQL: `no such column: title` / `parentID`; content totals far exceed the source file | Q27 |
| New child docs list in reverse order; `changeSort` returns `code:0` and changes nothing | Q28 |

## 9. Authoring workflow (primary use case)

1. **Dedup first** — search before creating; prefer append or a block reference over a duplicate doc. For child documents under an existing parent, `getChildBlocks(parent)` cannot see them (Q24) — resolve by hpath/SQL instead.
2. **Create or update** — `createDocWithMd` for a new doc (its `data` is the doc id as a plain string, not a dict); `updateBlock` on the smallest block, or `appendBlock` for a new section.
3. **Assets** — upload local images and rewrite links to `assets/<name>`; never leave `file://` or absolute paths.
4. **Verify** — re-export and assert headings/links/content.
5. **Publish** — `exportMd`/`exportHTML` for 公众号/知乎/CSDN/个人站, `exportDocx` for Word/报告, `exportEPUB` for long-form.

**Before creating docs, read `references/authoring-workflow.md`** — title-`/` splitting and its in-place repair, the section-anchor rule, and the chapter-by-chapter import playbook.

The Markdown write → verify → export pipeline is the default path. Don't over-index on block-graph theory. When an endpoint is missing in the installed version, check that version's API help — never guess fields or fall back to mutating data files.

## 10. Response style

Read-only work: concise findings with `siyuan://blocks/<id>` deep links.
Writes: `Changed` (paths + IDs) / `Skipped` (already correct) / `Verified` (postcondition) / `Warning` (only if genuinely uncertain). Don't narrate raw API traffic unless debugging was asked.

`siyuan://` links are desktop-client only and cannot be delivered through a runtime's file surface — `present_files` rejects them (`invalid-link`). Hand over text instead: the deep link **plus** the `getHPathByID` human path, so the doc stays findable even if the protocol handler is unregistered.

## Appendix · Endpoints

| Purpose | Endpoint | Note |
|---|---|---|
| Notebooks | `/api/notebook/lsNotebooks` | connection probe |
| Open/close notebook | `/api/notebook/openNotebook` · `closeNotebook` | tree refresh |
| Path ↔ ID | `/api/filetree/getIDsByHPath` · `getHPathByID` | `{notebook, path}` |
| List docs | `/api/filetree/listDocsByPath` | requires `notebook` |
| Create / rename / move / remove doc | `/api/filetree/createDocWithMd` · `renameDocByID` · `moveDocsByID` · `removeDocByID` | |
| Daily note | `/api/filetree/createDailyNote` | |
| Search | `/api/search/fullTextSearchBlock` · `/api/query/sql` · `/api/search/searchAsset` | read-only SQL; searchAsset = asset-content search, needs `{k}` |
| Read block | `/api/block/getBlockKramdown` · `getChildBlocks` · `getBlockInfo` · `getDocBlocksOrders` | |
| Write block | `/api/block/updateBlock` · `appendBlock` · `prependBlock` · `insertBlock` · `moveBlock` · `deleteBlock` | see Q18 for parent fields |
| Attributes | `/api/attr/getBlockAttrs` · `setBlockAttrs` | |
| Assets | `/api/asset/upload` | multipart field `file[]` |
| Web clip | `/api/network/forwardProxy` | |
| Export | `/api/export/exportMdContent` · `exportMd` · `exportHTML` · `exportDocx` · `exportEPUB` · `exportAttributeView` · `exportSY` · `exportData` | |
| Convert | `/api/convert/pandoc` | |
| Templates | `/api/template/render` · `renderSprig` | |
| Databases (AV) | `/api/av/getAttributeView` · `searchAttributeView` · `getAttributeViewKeys` | read rows by key; never `updateBlock` a DB root (Q1) |
| Import | `/api/import/importStdMd` · `importSY` · `importData` | uploads are multipart, field `file`; there is no `importObsidian` endpoint |
| Bookmarks | `/api/bookmark/getBookmark` · `removeBookmark` | `removeBookmark` needs `bookmark` |
| File-tree sort | `/api/filetree/setSort` | `notebookSorts` / `docSorts`, not both empty |
| UI | `/api/ui/reloadUI` | then expect Q17 |
| System | `/api/system/version` | not a valid liveness probe |

**No AI/MCP/OIDC endpoints exist** (all 404, re-verified v3.8.12): no `/api/ai/*`, `/api/mcp/*`, `/api/auth/*`, no embedding or vector surface — the kernel does no vectorization, its full-text search is a SQLite inverted index. RAG over a KB means an external pipeline on export/query APIs; don't wait for kernel-side embeddings, and never read the SQLite or edit `conf.json` while the kernel runs.

**Inline formatting traps:** `~text~` is SiYuan's subscript syntax — paired `~` in a page range (`112~216`) silently subscripts everything between them; use `-` instead, and don't try to "fix" it back to `~` (it re-parses). The double space after `**bold**` is normal serialization, not garbage. Rapid block-by-block `updateBlock` bursts lose or cross-contaminate writes — prefer one whole-document write for a full rewrite, and `exportMdContent` to a local file before touching an article.
