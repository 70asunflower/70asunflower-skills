---
name: paper-review
description: "LaTeX 论文投稿前审阅，尤重 IEEE / IEEEtran 会议论文。Triggers: 审论文, 检查 LaTeX, 编译不过, 查引用, 参考文献核对, 图表编号, IEEEtran, proofread paper, review paper, page limit, stale bbl. 只审已完成稿（句级语法逻辑、术语缩写、引用与图表顺序、LaTeX 静态健康、编译版面与图内文字核对），初稿写作归 paper，多席位模拟评审归 academic-paper-reviewer。"
---

# Paper Review

## Overview

This skill does one thing: **review a finished LaTeX manuscript** the way a hostile but fair reviewer
would, then fix what is fixable without touching the template. The failure modes that survive to
submission are rarely typographical — a subject that does not match its predicate, an acronym defined
at its third appearance, a figure numbered out of order, a reference list that silently renumbered, a
build error caused by one math command in a text-mode argument, a claim with no evidence behind it.
Two hard constraints run through every step: every claim must map to evidence, and every citation
must really exist. Drafting, restructuring and story design belong to the `paper` skill; this skill
does not ghost-write the body.

论文系列：读 `paper-reading` → 写 `paper` → 图 `paper-figures` → 审 `paper-review`（本技能）→ 汇报 `paper-slides`。

## When to use

- Review / audit / proofread a paper, or a section of one, before submission.
- Answer "is this sentence right?", "what is the subject here?", "should this be `a` or `an`?".
- Check consistency of a term or acronym across abstract, body and keywords.
- Reorder figures or verify that figure numbering matches the order the text cites them.
- Diagnose page count over the limit, or a missing figure, or cascading LaTeX errors.
- Produce a defect list with severity, for someone else to act on.
- Confirm the submission-side facts before upload: review mode (anonymous or not), page limit,
  funding list, author-name style.

For drafting, restructuring or story design, use the `paper` skill (`rewrite` / `audit` modes);
this skill only reviews what already exists.

**Boundary — 与 `academic-paper-reviewer` 的分工**：多席位模拟评审（4 卡片 + Devil's Advocate）、
re-review/calibration 等评审流程归那个第三方技能；本技能是**投稿前审阅单轨**（带可执行检查脚本，
LaTeX 静态健康、版面目检与图内文字核对是这里独有的）。"审论文"若指要出一版多视角评审意见 → 那边；
要起草、改稿或定故事线 → `paper` 技能。

The paper is usually under version control with a companion `<name>.log.md` change log. Read the log
first: it records earlier decisions and the reasons for them, including terms that must **not** be
changed again.

## Workflow

### Step 0 — Establish the state before changing anything

1. Run `git status` and report any uncommitted work, including changes staged by someone else.
2. Identify the authoritative source. A working copy on the desktop and a repository copy can differ;
   never assume which is newer. Compare with `sha256` and trust content over location.
3. Read the change log (`main.log.md` or equivalent) for decisions already settled.

### Step 0b — Local compile environment

Estimates are not results, so aim for a local compile before promising any page count. Run:

```bash
python scripts/check_env.py --need subfig,dblfloatfix,algorithmic,cite,booktabs
```

**Exit code 1 means unusable** — do not tell the author to compile until this passes. If TeX Live is missing, state the ~300 MB download size first and install portable (no elevation, outside system drive):

```bash
python scripts/check_env.py --install --scheme small --extra subfig,dblfloatfix,algorithmic
```

Engine rule: **`pdflatex` for English/IEEE**, **`xelatex` + `ctex` + Fandol fonts for Chinese**. For `.bib`-driven bibliographies (`\bibliography{...}`), **always run four passes (`pdflatex → bibtex → pdflatex → pdflatex`)** — a `pdflatex`-only run silently reuses a stale `main.bbl`. Delete `main.bbl` before the first build when in doubt and inspect `main.blg`.

### Step 1 — Static health

```
python scripts/check_paper.py main.tex --bib references.bib --figdir figures
```

Reports non-ASCII characters, brace balance, `$` parity, environment pairing, missing
`\includegraphics` files, math-only commands inside `\text{}`, bibliography order versus first
citation, literal `[17]`-style citations, figure/table numbering versus reference order, duplicate
acronym expansions, `a`/`an` before numbers, and bare spaces between number and unit.

A `FAIL` is a rule that is definitely broken. A `WARN` needs a human decision. Fix every `FAIL`
before continuing.

### Step 2 — Sentence-level review

Work sentence by sentence, never in bulk. For each sentence decide whether the **subject** can carry
its predicate, whether both sides of a contrast belong to the same category, and whether every
participle clause has somewhere to attach. The catalog of failure modes with worked examples is in
`references/cases.md` (items 1, 2, and the D section of the checklist).

Present findings as a menu: quote the original, state the defect, offer two concrete rewrites,
and let the author choose. Do not rewrite the whole paragraph on your own initiative.

### Step 3 — Terminology and acronyms

Treat the **abstract, the keyword list and the body as three independent regions**: an acronym may be
expanded once in each, because a reader who only sees the abstract never sees the body's definition.
Two expansions inside one region is the defect, not two across regions. A consequence worth stating
out loud to the author: the body may not lean on the abstract's definition, so an acronym expanded
only in the abstract still needs its full form at its first use in the body.

Then check for terms that are similar in form but different in meaning, where a global replace would
destroy the sense.

`references/checklist.md` section A carries the criteria; item 5 of `references/cases.md` is the
worked case where a global replace would have been wrong.

### Step 4 — Citations and bibliography

Verify that `\bibitem` order equals first-citation order, every entry is cited and every `\cite` resolves, and no literal `[17]` appears in the body. Before adding a citation, check whether inserting mid-list renumbers later entries. Reality and claim support come from the `paper` skill's reference verification package; this step covers numbering, order, and one-to-one mapping.

If a `.bib` file coexists with a hand-written `thebibliography`, delete it or mark it as a derived mirror so two sources of truth do not drift. For `.bib` + `IEEEtran.bst`, audit the silent formatting traps in `references/checklist.md` (B9–B14: no hardcoded `and others`, wrap `{Art. no.}` rather than bare single-number `pages`, no duplicate `author`+`organization` in `@manual`, use `url` for online manuals, update Early Access years, and sync any companion reference ledger).

### Step 5 — Figures and tables

Rendered numbers follow the order the float environments are declared, not the order they land on
the page. Check both directions: declaration order must produce the numbering, and the text's
`\ref` sequence must be non-decreasing starting at 1. Adding a float at the top of the sequence
breaks both at once.

Report figure identity as "rendered number + filename + first line of the caption" so the author can
match it against what they see in the PDF.

### Step 5b — The text *inside* the figures is part of the paper

Extract the text layer of every figure PDF and diff its terms and numbers against the body:

```python
import fitz, re
t = re.sub(r"\s+", " ", " ".join(p.get_text() for p in fitz.open("figures/fig5.pdf")))
```

No source-level check can see this, and it catches two real defect classes:

- **Term split.** The body was changed to `partial power collapse` while the panel still says
  `asymmetric`. Words baked into a figure cannot be fixed by editing LaTeX — the figure has to be
  re-exported, so report this as its own class: *needs a new figure export*, not *needs a wording fix*.
- **Numbers that exist only inside a figure.** A value printed in a panel but never defined in the
  body (`60.5 W` alongside a body that only ever quotes input power) leaves the reader unable to
  trace it. Either define it in the text or label the basis inside the panel.

Run this for every figure whose labels carry words rather than units.

### Step 5c — Statement strength must be uniform

Collect every place one claim is made — abstract, contribution list, the section, both figure
captions, the text inside the figures, the conclusion — and check that they hedge to the same degree.
A body that says *we attribute* / *consistent with* next to a panel asserting *Converged Root Cause*
reads as an overclaim, and a reviewer will quote the stronger one back at you. This sweep is also the
cheapest guard against a half-finished terminology change: a narrative fix typically lives in six or
more spots, and fixing three of them is worse than fixing none.

### Step 6 — Layout and page limit

Measure before cutting. Reduce cost in order: delete redundant content → recompose/widen figure aspect ratio → tighten float widths → relax placement specifiers → revisit `\topfraction`/`\textfraction`. **Never change line spacing, font size, or margins** (template compliance outranks page limit). Full arithmetic is in `references/latex-ieee.md`.

🔴 **The page budget is a step function, not a length.** Never predict a page-count delta: apply edits to a scratch copy, compile, and count. When an edit flips the page count, try a comparable trim in the same paragraph/region (edits that flip alone often cancel as a pair). Re-measure after every figure replacement — a taller aspect ratio can add a page with zero text change (prefer wider figure aspect over shrinking `\includegraphics` width, which shrinks in-figure text). Sensitive regions: abstract/keywords on page 1, column-break tail lines, and the final conclusion paragraph.

### Step 6b — Verify against a real compile

Estimates are not results. Ask the author for the compiled PDF and measure it:

```
python scripts/check_layout.py paper.pdf --verify "<a string only the latest revision has>"
```

`--verify` first, because a PDF of the wrong revision invalidates everything else: pick a token that
changed in the revision under review (a corrected grant number, a renamed label) and confirm it is
present. Then read: page count, per-column bottom margin, and the **spread of gaps before headings**.

A blank gap is abnormal or not only relative to the same document's own distribution — never against
an absolute threshold. A gap in the middle of a column with nothing in the source at that point is a
float artifact, and the test is to comment out the full-width float and recompile.

Two further checks belong here, because "the artifact is current" is not something to assume — a
submission PDF that looked fine was in fact built from a source two edits old, and both packages
were 37 minutes behind:

- **Freshness, proven three ways.** (1) Compare the artifact's mtime against *all* inputs, source and
  every figure. (2) Rebuild from the current source in a scratch directory and compare the extracted
  text — identical text means the artifact *is* that revision. (3) For a package, hash-compare every
  entry against the working tree, per file; "I rebuilt it a moment ago" is not evidence.
- **Normalise before comparing text.** Strip whitespace *and* line-end hyphens. Otherwise a
  line-broken word (`mea-\nsured`) reads as a missing string and you report a false defect.
- **Fonts.** A submission PDF must have every font subset-embedded (names carry an `ABCDEF+` prefix).
  A font name without that prefix is one the venue's PDF checker may reject.

Report page count, bottom margin and the abnormal-gap verdict as measured numbers, and say which
items still need an author decision.

### Step 7 — Land the changes and report

For each edit: apply it, re-run Step 1, append an entry to the companion log (before text, after
text, reason, verbatim self-check data, scope), rebuild the submission package, and commit by
logical unit. Then confirm the commit contains only the intended files.

Write each edit as a script file with assertions — anchor occurs exactly once, expected page count,
no forbidden string survives, output files byte-identical where expected — and run that. Inline
`python -c` one-liners have eaten backticks and quotes here, silently corrupting a change log entry
while still reporting success — and in this machine's cmd shell, a multi-line `python -c` additionally
loses stdout silently (you don't even see the success print), so always write a `.py` file and run it.
Hash comparisons on this machine: `certutil -hashfile <file> SHA256` (cmd) or `sha256sum` (Git Bash).

Keep build artifacts out of the package: `main.aux`, `main.log`, `main.out`, `main.toc`, `main.pdf`,
`missfont.log` — **and `main.bbl` / `main.blg`**. A stale `main.bbl` shipped next to `references.bib`
silently overrides it whenever the venue compiles without rerunning bibtex. Note that `.gitignore`
often covers `main.aux` and `main.pdf` while missing the `.bbl`/`.blg` pair, so they show up as
untracked files and get mistaken for pending work.

If the repository has more than one line of work in it, check `git status` immediately before
committing and stage by explicit pathspec: never sweep another line's modified figures into your
commit, and leave their uncommitted work exactly as you found it. The same applies to a shared
package — rebuilding it is fine, committing it on their behalf is not.

Report as a before/after table plus the self-check numbers. State explicitly which items could not be
verified without a real compile, and list anything deliberately left unchanged and why.

### Step 8 — Submission metadata and compliance

The items in `references/checklist.md` section I decide whether the paper *can* be submitted; static
checks never see them.

- **Review mode.** If the call for papers is unreachable, use the Wayback CDX API (case 23). Two
  independent sources must agree before you conclude; state the sources and their dates. If the venue
  is anonymous, the submitted PDF must not name authors or affiliations — and the funding
  acknowledgement has to go too, since it identifies the institution.
- **Page limit** from this venue's own call, not from another conference's habit.
- **Funding.** Compare the current list against *all* historical versions, not just the last commit;
  the current list is often not the union. Whether to restore a dropped grant is the group's call,
  not yours.
- **Names.** Byline in mixed case; `SURNAME, INITIALS` is IEEE Xplore's rendering, not a style to
  type.
- **Deadline** converted to the author's time zone, plus any hard action such as marking the
  submission ready for review.

Report these as a short table with what is confirmed and what is still open.

## Reporting format

```
改前 → 改后 table, one row per change
校验: <verbatim output of the static check>
落盘: log entry, package rebuild, commit hash + file scope
仍需确认: <items needing a real compile or an author decision>
刻意未动: <with the reason, so it is not "fixed" again later>
```

## Red lines

- **Never invent a citation, number, or result**, and never alter claim strength while polishing (`may` ≠ `does`, `consistent with` ≠ `caused`, simulation ≠ measured).
- Never override line spacing, font size, or margins; never claim or predict a page-count outcome without a real compile.
- Never run a global replace without reading every match in context; never "unify" a term marked deliberately kept in the change log.
- Never edit a formal `.md` with a tool that normalises Markdown (`~`, `\_`, tables); write directly and verify diff line count.
- Never report a tooling defect without corroborating via a second route (strip PDF hyphenation/whitespace before string matching).
- Never decide funding attribution, anonymity, or author-name style on the author's behalf; never silently restructure a requested polish into a rewrite without outline approval.
- Sweep every place a claim lives (abstract, contributions, body, captions, in-figure PDF text, conclusion) in one pass; treat figure-internal wording mismatches as a separate figure re-export task.

## Resources

- `scripts/check_env.py` — read-only LaTeX environment report (engines, versions, package
  resolution, the exact binary paths, exit code usable as a gate). `--install` is the only mode that
  downloads or writes anything: a portable, no-elevation TeX Live into a non-system drive.
- `scripts/check_paper.py` — read-only static checker on the LaTeX source. Never writes, never uses
  the network.
- `scripts/check_layout.py` — read-only layout forensics on a **compiled PDF**: per-column blank
  space, the spread of gaps before headings, where each float landed and whether it is full width,
  reference numbering, and a revision-consistency check. Needs PyMuPDF (本机已装). `--verify` miss
  exits 1, so it can gate a build script; a missing/corrupt PDF exits with a one-line error.
- `references/checklist.md` — the full checklist by dimension (terminology, citations, figures,
  sentence-level grammar, numbers and units, LaTeX health, layout, process), each item with its
  criterion and a note on whether it can be automated.
- `references/cases.md` — thirty-one real defects generalised into patterns, with how to
detect each. Cases 26–31 cover the layers the source cannot show: a stale `.bbl`, wording baked into
figure PDFs, a half-stated mechanism, a claim living in six places, a package that lags its source,
and `.bib` / `IEEEtran.bst` silent formatting traps.
- `references/latex-ieee.md` — layout arithmetic (including what a full-width float really costs),
  float placement behaviour, measuring a compiled PDF, template compliance, atomic
  submission-package rebuild, and the fixed sequence of actions for editing a paper.
- 写作侧细则（故事线、大纲、段落角色、论断-证据表、五维自审）归 `paper` 技能的
  「写作与改稿轨道」；本技能只负责审阅与审阅驱动的修复。
