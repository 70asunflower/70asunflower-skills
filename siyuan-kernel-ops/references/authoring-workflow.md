# Authoring workflow — traps and batch playbook

Companion detail for `SKILL.md` §9. Read before a non-trivial write, and before any chapter-by-chapter import.

## Child documents: the `/` trap

Since 3.8.10 a document title may legitimately contain `/` (e.g.「…高性能 I/O」). Two consequences:

- `getHPathByID` + `/子文档标题` can be ambiguous — a title slash is indistinguishable from a level separator.
- `createDocWithMd` treats `/` in `path` as hierarchy: it silently creates a truncated parent shell (「…高性能 I」) plus a child doc named `O`, and the body lands in the child.

Rules:

1. Resolve the parent **by ID**, never by reconstructing a path.
2. Preflight the intended path with `getIDsByHPath`; after `createDocWithMd`, assert the returned ID's `getHPathByID` matches what you meant.
3. Sanitize filename-derived titles (`I/O → IO`) before the call.
4. Never pass the SQL `path` column (an internal `.sy` path) as `path` — it nests the doc under an ID-only branch.

If it already happened, repair in place instead of re-importing: `updateBlock` the body into the shell parent (it is empty, so nothing is lost) → `renameDocByID` to the intended title → `removeDocByID` the stray child → repoint every `((id "title"))` that referenced either. Details in Q9.

## Anchor for a new section

Take the last block of the *preceding* section as `previousID`, so the `---` (`tb`) divider that already trails it becomes the boundary of the new section. Saves adding a separator and guarantees the new heading never lands after the divider — the common "section spliced into the next one" mistake.

## Batch import (books, course notes, chapter sets)

The shape to reuse when a source folder keeps growing one chapter at a time:

1. Sanitize the title derived from the filename (`I/O → IO`), and strip the source file's leading H1 so it does not repeat the tree title; import the body from line 2 on.
2. Preflight idempotency by hpath (`SELECT id FROM blocks WHERE type='d' AND hpath='<target>'`), skip when it exists — this is what makes re-runs safe when the user trickles in files.
3. Build a parent index page plus one container page per chapter, and link the children with `((id "title"))`. The parent then works as a TOC and every future chapter is one append.
4. Create containers **before** their children: `createDocWithMd` auto-creates a missing parent as an empty shell, which later reads as a stray document.
5. Verify each doc with a `type` histogram (`h`/`p`/`l`/`t`/`c`) **and** the source's closing signature (e.g.「编写说明」「本批未覆盖清单」). The histogram proves structure, the signature proves the tail landed — a block count alone cannot tell truncation from a short chapter.
6. Report the result as a compact outline, not a block listing.