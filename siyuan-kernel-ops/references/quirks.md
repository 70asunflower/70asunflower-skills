# SiYuan Kernel API Quirks (Q1–Q30)

Every entry below cost real debugging or real data loss. Each is a **still-current behaviour**, not a changelog. Load this file whenever hitting an API failure, silent no-op, or whole-document surgery edge case.

## Contents

- Q1–Q5: Whole-doc merge, stale caches, partial-write traps, formulas, `insertBlock` ordering
- Q6–Q10: Timestamp bulk-delete, UI refresh, `prependBlock`, `/` in title, endpoint names & container-delete
- Q11–Q15: Moving docs/blocks, multi-block `updateBlock`, rebuild draining, tables, kramdown attributes
- Q16–Q20: Container vs leaf reads, post-reload timeout, write parameters, leading empty `p`, concurrent user edits
- Q21–Q25: Post-create SQL index lag, export footnote expansion, local md vs live images, child docs vs blocks, transaction payloads
- Q26–Q29: `accessAuthCode` vs `api.token` & workspace discovery, SQL schema/aggregate traps, dead `changeSort`, stale base rolls the doc back
- Q30: Batch in-place text expansion (缩写首现补全称) — SQL row cap, kramdown attribute line, ambiguous gloss, dual-sense acronyms

---

## Q1–Q5

**Q1 · `updateBlock(rootId, markdown)` MERGES, it does not replace.** Old children survive alongside the new ones — re-export looks unchanged, `getChildBlocks` shows both. Fix A: delete every child ID first, then `updateBlock(rootId, markdown)`. Fix B (nuclear, changes the doc ID): `removeDocByID` + `createDocWithMd`. Stale blocks are the ones whose `updated="<ts>"` equals the doc's original creation timestamp.

**Q2 · `getBlockKramdown` and `.sy` are stale caches; `getChildBlocks` is live.** Kramdown can lag a write by 13 s+ and makes verification lie. Always assert against `getChildBlocks` children `markdown`. Direct `.sy` reads are a read-only last resort. Zero-width set to strip: `\u200b \u200c \u200d \u200e \u200f \u202a-\u202e \u2060-\u2064 \ufeff \u061c \u034f` — build the regex from a **normal** string, not a raw string, or `\u200b` never matches.

**Q3 · Three partial-write traps, all `code:0`.**
- `updateBlock` on a `table` with added rows silently keeps the old table → rebuild instead: `insertBlock{previousID: <old table id>, dataType:"markdown", data: <full new table>}` → verify (type is `t`, **non-empty** lines == data rows + 2, every cell's `[…](siyuan://blocks/…)` intact) → **then** `deleteBlock` the old table. Insert-first/delete-after guarantees a failed insert never leaves a hole in a live page.
- `deleteBlock` on a heading does **not** cascade — children orphan and still match searches → collect and delete each child ID too.
- `updateBlock` on an `l` list container **replaces the whole list**; pass the complete item set or lose the rest.

**Q4 · Formulas render only as `$$…$$` / `$…$`.** `\[…\]` and `\(…\)` show up as literal text. Spacing macros (`\;` `\:` `\,` `\quad` `\qquad`) and two equations crammed into one block render blank — **one equation per `$$`**, mirroring an existing `m` block's style. Detection, conversion and batch repair live in `siyuan-markdown-formula-formatter`; don't re-derive them here. Two neighbouring inline-formatting traps: `~text~` is SiYuan's **subscript** syntax, so paired `~` in a page range (`112~216`) silently subscripts everything between them — use `-`, and don't try to "fix" it back to `~` (it re-parses); and the double space after `**bold**` is normal serialization, not garbage.

**Q5 · `insertBlock` with `nextID` can be ignored** when the neighbouring blocks lack a `---` separator — the block lands after the anchor instead of between. Verify order immediately; on misplacement delete and re-insert, don't try to move it.

---

## Q6–Q10

**Q6 · Never bulk-delete by timestamp prefix.** A doc's body and an appended section can share a minute-prefix, so `2026…-*` deletes legitimate blocks. Enumerate exact IDs from `getChildBlocks`, filter by type + content + parent containment, print the list and count, delete one ID at a time, then assert the deleted count matches exactly and no lead-in lost its body block.

**Q7 · A kernel write does not refresh the desktop UI.** An open tab keeps its in-memory render; the tree may miss a new doc. This is display, never a reason to re-write. `POST /api/ui/reloadUI` fixes a stale tab; `closeNotebook` + `openNotebook` refreshes the tree. Verify with `getChildBlocks` first, then reload.

**Q8 · `prependBlock` on a document root can eat the title block** and drop the content while returning `code:0`. Don't use it to "add a note at the top" — edit the source and rebuild (Q1 Fix A), then assert exactly one H1.

**Q9 · A `/` inside a title creates nested empty docs.** `createDocWithMd` treats the final path segment's `/` as a separator, producing an empty parent plus a child. Strip `/` from titles (use `与`, `&`, `／`); if it already happened, `removeDocByID` both and recreate.

- **Most common trigger: a title derived from a filename.** `Chapter6_精读版_6.4-6.5.md` → doc title `6.4-6.5 … 高性能 I/O` silently becomes parent `… 高性能 I` + child `O`.
- **The failure is quieter than it looks.** The parent's title is truncated, the real body sits in the `O` child, yet the parent's hpath still reads `…/高性能 I/O` — so an hpath lookup looks correct and the split goes unnoticed. Test: a doc whose title count of `/` differs from its hpath's, or a child doc named after a single trailing character.
- **Repair without re-importing** (keeps the body, avoids a second `createDocWithMd`): (1) `updateBlock` the **parent** with the full body (a fresh parent is an empty shell, so this costs nothing); (2) `renameDocByID` the parent to a slash-free title; (3) `removeDocByID` the fragment child; (4) re-point every `((oldChildId "…"))` reference to the parent id — the index page and the chapter container both carry one.
- **Verify:** the parent's `getHPathByID` last segment equals its title, it has no child docs, and its `type` histogram matches the source file.

**Q10 · Endpoint names and the container-delete trap.**
- Children are `/api/block/getChildBlocks`, **not** `/api/filetree/getChildBlocks` (404).
- `/api/filetree/getDocInfo` is 404 — use `getHPathByID` + `getBlockInfo`.
- `/api/filetree/listDocsByPath` requires `{notebook, path}`, where `path` is the **internal `.sy` path** (from `getBlockInfo.path`, e.g. `/2026….sy`, or the parent doc's ID directory — never a human hpath like `/技术杂项`, which fails with `file not found`). To list child docs from a human path, resolve via `getIDsByHPath` + `getBlockInfo`, or use read-only SQL on `blocks` filtering `hpath LIKE '/parent%'`.
- `asset/upload` is multipart with field **`file[]`**.
- Use `/api/filetree/removeDocByID` `{id}` for deletion — path-based `/api/filetree/removeDoc` reports `block not found` regardless of path format.
- `asset/upload` on a filename that already exists in `assets/` does **not** upload a copy — `succMap` returns the existing asset's real path (timestamp suffix included). Rewrite links to that returned name, never the original. (An identical-content re-upload has also returned an empty `succMap` — gate success on `succMap` contents, never on `code:0`.)
- **`getChildBlocks` returns a container's `markdown` including all nested children**, so a content/asset substring can match the *container* — and deleting it wipes the whole pasted article. Before any `deleteBlock`, assert `type` is a leaf (`p`/`t`/`l`/`h`/`c`/`m`).

---

## Q11–Q15

**Q11 · Moving and ordering.** `moveBlock` (camelCase — `move_block` is 404) takes `{id, parentID, previousID}` and places the block after `previousID`; move a run block-by-block, feeding each previous ID forward.
- **Moving documents into a parent doc**: path-based `/api/filetree/moveDocs` fails with `block not found` regardless of path spelling (same failure mode as path-based `removeDoc` in Q10). Prefer ID-based `/api/filetree/moveDocsByID` `{fromIDs: [...], toID}`; if creating new child docs from scratch, pass the nested hpath `/ParentTitle/ChildTitle` directly to `createDocWithMd` (or recreate after `removeDocByID` if `moveDocsByID` is unavailable on the target build).
- `exportMdContent` can briefly return `data: None` after a move burst — transient index rebuild, retry (4 × 3 s) instead of reporting failure. A U+200B in exported Markdown is usually Lute's inline-node guard, not dirty data: if the stored markdown has none, don't "clean" it.

**Q12 · `updateBlock` keeps only the FIRST block** of multi-block markdown, silently. One block per call; anything larger goes through `insertBlock` (which splits headings/code/tables/lists) or `appendBlock`, or goes through the whole-doc Fix A pipeline (`scripts/siyuan_surgery.py`). Editing an `h` needs the `#`-prefix and an `m` needs `$$` wrapping. Every heading level reports `type == "h"` — the level lives only in the `#` count — and headings are siblings under the root, so level shifts mean rewriting each one. Callout annotations round-trip losslessly: a `> [!NOTE]` blockquote parsed by `createDocWithMd`/`updateBlock` lands as a callout block (SiYuan's `/note`). For a whole pasted article prefer one `createDocWithMd` over a chain of `appendBlock` (verify block counts afterwards).

**Q13 · Rebuild drains to a placeholder, and large deletes can silently half-fail.** After deleting all children SiYuan regenerates exactly one zero-length `p` — that placeholder (or truly empty) is the drained state to wait for; a strict "must be zero children" loop never terminates. Large delete loops can partially fail even when every call returns `code:0` (56–85% surviving), so always re-read after deleting and delete survivors before `updateBlock`; `scripts/siyuan_surgery.py` implements this loop. Never write `while getChildBlocks(): delete…` blindly. When preserving the doc ID matters less than correctness, skip Fix A for Fix B (`removeDocByID` + `createDocWithMd`) and persist the new doc ID.

**Q14 · Hand-built tables: the pipe is both separator and attribute prefix.** Cells carry `|{: style="…"}cell`; naive concatenation yields `||`, parsed as an extra empty column. Build as `"|" + "|".join(S + c for c in cells) + "|"`, separator row `"|" + "|".join(" :---: " for _ in cells) + "|"`. Blank lines between rows make each row a separate paragraph — the doc then reports zero table blocks. Plain Markdown needs none of that syntax (`|a|b|c|` + `| --- | --- | --- |`). When validating, expected **non-empty** lines = data rows + 2 (header and separator included).

**Q15 · Round-tripping kramdown carries block attributes back.** `getBlockKramdown` returns `{: id="…" updated="…"}` with the source; feeding it to `updateBlock` risks writing attributes into the body. Read content from `getChildBlocks(...)[i]["markdown"]`, or strip a leading `{: … }`. Those `updated` values are how you tell stale blocks from fresh ones (Q1).

---

## Q16–Q20

**Q16 · Container vs leaf reads.** `getChildBlocks(leafId)` returns the leaf's *children*, never the leaf itself — read a block from its parent's list or build an `id → markdown` index from the doc root. Containers (callout, `b` quote, superblock) return nested content too, so counting occurrences over-counts; count only leaves whose markdown `fullmatch`es. The walk can also visit the same list item twice — never treat traversal count as block count.

**Q17 · The kernel goes unresponsive for a few seconds after `reloadUI`** (`WinError 10060`). Retry (3 × 2 s) around anything that follows a reload instead of reporting a write failure.

**Q18 · Write-endpoint parameters are not uniform.** `appendBlock`/`prependBlock` require **`parentID`**; `id` is not an alias (`Field [parentID] is required`). `insertBlock` needs one of `parentID`/`previousID`/`nextID`. `updateBlock`/`moveBlock` take `id`. **Probe instead of guessing** — POST `{}` and read the `Field [...] is required` message; validation runs before the write, so the probe is free and survives version upgrades. `appendBlock` does split multi-block markdown correctly.

**Q19 · A new document holds a zero-length `p` that regenerates if you delete it early.** Order: `appendBlock` → `getChildBlocks` → if `children[0]` is an empty `p`, delete that one ID → re-read to confirm the real first block leads. Same for `createDocWithMd` output (on newer builds an absent placeholder is normal). A body H1 that repeats the tree title is the imported-doc shape, not duplication: never delete it "as a duplicate".

**Q20 · The user may be editing the same doc while you operate on it — and their edits include deletions.** A manual edit landing between your baseline and delete+rebuild gets overwritten. Export the baseline immediately before surgery (Q29), then verify a **fresh** export for both your markers and the user's markers (`verify_markers`). Content present locally but absent in SiYuan may be a deliberate deletion — never "restore" it without asking (Q29.4). The same race bites your own writes: rapid block-by-block `updateBlock` bursts lose or cross-contaminate each other, so for a full rewrite do one whole-document write instead of a burst.

---

## Q21–Q25

**Q21 · After `createDocWithMd` the SQL index lags — anchor verification on the returned doc id.** Right after creating, a `/api/query/sql` lookup by hpath/content can return 0 rows during index rebuild, which tempts a duplicate re-create. The returned doc id is immediately usable by `getHPathByID` and `exportMdContent`. Keep delivery scripts stepwise — a verify step that exits non-zero silently skips a `reloadUI` bundled later in the same run; call reload as its own step.

- **The same lag applies to `updateBlock` and to block counts.** A `SELECT type, COUNT(*) … GROUP BY type` run immediately after a whole-doc replacement still returns the pre-write histogram — identical to the "nothing happened" signature, which invites a second write of the same content. Read `getBlockKramdown` / `getChildBlocks` (live) first, or sleep 2–4 s and re-query; treat SQL as eventually consistent everywhere, not just after creation.
- **Corollary for scripts:** never gate a retry on a SQL read. Gate on a live-layer read or on elapsed time.

**Q22 · `exportMdContent` expands doc-links into footnotes — Fix A on such an export flattens linked child docs INTO the parent.** A parent page linking to child docs exports with every linked child's full content appended as `[^N]: ` defs. Running Fix A on that export flattens all children inline into the parent. Rules:
1. Judge what belongs to a page by `getChildBlocks` (stored layer), never by the export.
2. Before rewriting a doc whose export carries footnote defs, strip everything from the first `[^N]: ` def line.
3. After any whole-doc write, run `structure_report()` (`scripts/siyuan_surgery.py`): block-histogram and leak checks catch unparsed dumps that content-marker assertions miss.
4. Assert `siyuan://blocks/<id>` link integrity against stored markdown (`getChildBlocks`), never against the export string (which rewrites links to footnote refs).

**Q23 · Whole-doc Fix A from a local md wipes user additions made in SiYuan (images, hand-written blocks).** The concrete instance of Q29: the local md stopped being the truth source the moment the user edited SiYuan. Rules:
1. Diff the live export against the local file and merge every user-added block (especially `![…](assets/…)`) into the payload before writing — `preflight_guard` treats a missing asset link as a hard failure.
2. After the rewrite assert asset/heading counts ≥ the pre-rewrite counts (Q29.5).
3. Recovery if already wiped: extract missing blocks with original asset links from `<workspace>/history/<ts>-update/<nb>/…/<doc>.sy` and re-insert (do NOT re-upload assets).

**Q24 · Child documents are not blocks — a parent page's `getChildBlocks` never lists them.** Child docs live in the doc tree, not the block tree:
1. Dedupe guards built on `getChildBlocks(parent)` cannot see existing child docs — resolve children via `/api/filetree/getIDsByHPath` or read-only SQL `WHERE hpath LIKE '/parent%'`.
2. Verify TOC completeness by comparing `siyuan://blocks/<id>` links against resolved child doc IDs.
3. Rewriting the parent never rewrites its child docs, even though its export expands them (Q22).

**Q25 · Write responses are transaction payloads, not status — printing one floods context.** `call()` returns endpoint-specific `data`: `insertBlock` returns a list of tx objects with full serialized HTML; `getHPathByID` and `createDocWithMd` return **plain strings** (subscripting raises `TypeError: string indices must be integers`); `getChildBlocks` returns a list of block dicts; `exportMdContent` returns a dict with `content`. Never `print(res)` on a write, and never parse the tx payload for new block IDs — re-read `getChildBlocks` around the anchor instead.

---

## Q26–Q29

**Q26 · `accessAuthCode` is not the API token — and the error messages point at the wrong cause.** A workspace `conf.json` carries two unrelated secrets: `accessAuthCode` (gates the **web** UI; frequently empty) and `api.token` (the Kernel API token). Mixing them up produces two red herrings:

- No token / empty header → `{"code":-1,"msg":"Lock screen password authentication failed, please refresh or reopen …"}` — reads as "SiYuan is locked", so you go hunting for a lock screen that does not exist.
- `accessAuthCode` sent as `Authorization: Token …` → `Auth failed [header: Authorization]` — reads as "wrong token", so you re-read the same wrong field.

Rules:
1. Read `conf.api.token`. If it is empty, the API is unauthenticated **only** when `accessAuthCode` is also empty; otherwise ask the user rather than guessing another field.
2. `Authorization: Token <api.token>`; `Cookie: siyuan_token=…`, `Bearer`, bare-value and query-string `?token=` forms are all rejected on 3.9.
3. Full token only — a truncated value yields the same 401 as a wrong one.
4. **Workspace first, token second.** Several workspaces coexist (`%USERPROFILE%\SiYuan` may be a leftover shell whose `data/` has no `^\d{14}-` notebook dirs, while the live library sits on another drive). Confirm the live one from `Win32_Process → SiYuan-Kernel.exe` `CommandLine` (`--workspace <dir>`, also `--port`), or from `system.workspaceDir`; a conf from the wrong workspace supplies a token that fails on the live kernel.
5. The live kernel can listen on both 6806 and its `--port` (same process). Either answers; pick one and stay on it.

**Q27 · `blocks` has no `title` / `parentID`, and per-doc content sums lie.** Two schema facts that break otherwise-correct queries:
1. Columns are `content` (block text) and `parent_id`; `SELECT title …` fails with `no such column: title`, and it fails *after* the query looks reasonable. Histogram by `type` (`d` doc, `h` heading, `p` paragraph, `l` list, `i` list item, `b` quote/callout, `t` table, `c` code, `m` math, `s` superblock).
2. `SUM(LENGTH(content))` for one `root_id` double-counts containers: `l` / `i` / `b` rows repeat their children's text, so a 25 k-char source reports 50 k+. Never compare that sum against a file's byte or char size to decide whether the import was complete — use the histogram plus a tail-signature query (`content LIKE '%编写说明%'`, `'%本批未覆盖清单%'`).
3. SQL reads trail writes by seconds (Q21) — sleeping is part of the check, not a sign of failure.

**Q28 · `filetree/changeSort` is a silent no-op on freshly created docs.** It returns `code:0`, leaves every `sort` at `0`, and the file tree keeps listing new siblings in reverse creation order. Same root cause as path-based `removeDoc` / `moveDocs` reporting `block not found` (Q10/Q11): the new doc is not in the treenode cache yet, so the handler walks past it.

- Do **not** retry it in a loop, and do not report the order as fixed.
- Use `/api/filetree/setSort` (`notebookSorts` / `docSorts`, at least one non-empty) when the build supports it; otherwise accept the default order.
- In the hand-off, say so plainly: 章节显示顺序为创建倒序，可在文件树里拖动调整 — one sentence, no apology loop.

**Q29 · A stale base silently rolls the document back to an older version.** The most expensive failure in this knowledge base: a passage the user already corrected is replaced by an earlier draft of the same passage. The write "succeeds" — the old text is real text, the headings still match, and marker checks pass, because the draft contains a plausible older sentence. The user sees 修改没了 / 内容又变回错的了 and cannot tell which write did it.

A base is either (a) an `exportMdContent` taken inside this operation — the only legal one — or (b) a local `.md`, an earlier export, a backup, a `references/` example, or text recalled from your own context — all illegal.

1. Export inside the operation that writes (Q20) and build the payload from that string. Don't assemble from a draft and check afterwards: no comparison can tell an old paragraph from a new one.
2. `preflight_guard(base, token, doc_id, new_md)` (`scripts/siyuan_surgery.py`) makes the refusal mechanical — it diffs the normalised live body against the payload and fails when a live prose line (≥30 chars) disappears, an `assets/…` link or `((id "…"))` block ref disappears, or the body shrinks >5%. `fix_a_replace` runs it before the first `deleteBlock`, so a refused write leaves the doc untouched.
3. `ContentLossError` is a question, not an obstacle. Show `lost_lines` and `counts` to the user, then either merge the lost content back (the normal outcome) or — only on an explicit yes — re-run with `allow_loss=True`.
4. Never "repair" a loss by re-inserting your older blocks. Some of the live content may be what the user deliberately deleted; compare the newest `history/<ts>-update/…/<doc>.sy` before restoring anything.
5. Post-write, `verify_markers(..., before=counts)` asserts assets, block refs and headings did not decrease; on a full rewrite also `structure_report()` (Q22).
6. If you cannot tell which of two versions is newer, or which doc the user means, stop and ask. Picking the version that reads better is how notes get lost.

**Q30 · Batch in-place text expansion (e.g. 「缩写首现补全称」) has its own five traps.** All five hit on a single 87-doc run; none is visible from a successful `code:0`.

1. **`/api/query/sql` silently caps rows.** `SELECT … WHERE type='p' AND markdown LIKE '%（%'` over the whole library (35 505 rows) returned **64** — no error, no `LIMIT`. Any full-library audit built on one query sees ~0.2% of the data and reports "全部正常". Always paginate with explicit `LIMIT/OFFSET` and assert `len(page) < step` to stop.
2. **`getBlockKramdown` returns a trailing attribute line.** The reply is `…正文…\n{: id="2026…" updated="2026…"}`, so an equality check against your intended markdown fails for every block and a whole batch reports `fail=327` although all 327 writes succeeded. Strip lines starting with `{:` (and collapse whitespace) before comparing — or compare against `getChildBlocks` children `markdown` (Q2).
3. **`ABBR（中文注）` is ambiguous — do not reorder it.** The gloss may be the term's Chinese name (`ISA（指令集架构）`) or a *feature description* (`SIMD（短、固定）`, `GPU（海量线程）`, `CPU（各 2 lane）`). Rewriting the latter as `短、固定（single-instruction multiple-data，SIMD）` produces nonsense in 11 blocks. Branch on the gloss: equal/variant of the Chinese name → `中文名（English，ABBR）`; otherwise keep the abbreviation first → `ABBR（English，中文名；原注文）`.
4. **Dual-sense acronyms must be excluded, not guessed.** `MIPS` (MIPS the architecture / millions of instructions per second), `CAS` (column address strobe / compare-and-swap), `NUMA` used as 「目录」, `ATM` (network tech / 取款机), `PC` (personal computer / program counter) — in this library most occurrences contradicted the dictionary sense, so each needed a context revert. Keep them out of the auto-dictionary; if one must be expanded, decide per block from surrounding words (`R4000`, `ISA`, `取钱例` are the tells).
5. **`re.escape` breaks multi-word patterns on Python 3.13** (space → `\ `), and a later `.replace('\-', '[\s\-]?')` silently destroys `[\s\-]+`. Split the phrase on `[\s\-]+`, escape each word, and re-join with `[\s\-]+` when matching a book's full name against OCR text.

Operational rule: run the rewrite as **read-only plan → per-block write → read-back → whole-library audit**, and audit by re-scanning for *remaining* bare abbreviations (should reach 0) instead of trusting the write log's counts.
