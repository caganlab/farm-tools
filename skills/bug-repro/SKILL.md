---
name: bug-repro
description: Write up bugs found in another tool (typically one you are reimplementing, benchmarking or comparing outputs against) as a numbered review, self-contained reproductions with their verbatim output, and GitHub issue drafts ready to paste, with a checker that reruns every repro. Use when a comparison or reimplementation turns up bugs in the other tool, when asked to "write up the bugs", "make repros", "draft issues", "report this upstream" or "file a bug", or to recheck existing repros against a new upstream version.
---

# Bug reproductions and upstream issue drafts

A worked example of the reproductions format, for 45 bugs in FastK:
https://github.com/ARU-life-sciences/mmkt/blob/main/notes/fastk_repros.md

## The files, in the project's `notes/`

1. **`TOOL_review.md`: every finding.** Each gets an ID (`FK-01`, `XX-12`), and:
   - where it is: `file.c:LINE` at a pinned upstream commit;
   - its category: bug (data loss / crash / wrong output), quirk, or missing feature;
   - its severity: high, medium or low;
   - its evidence: *Confirmed* (reproduced) or *Code* (read in the source only);
   - what your own tool does about it.
2. **`TOOL_repros.md`: a reproduction for every bug worth reporting.** The format is below; start
   from `templates/repros.md`.
3. **`TOOL_issues.md`: issue drafts.** Only once the user wants to report upstream. One section per
   issue, ready to paste.

Each bug also becomes a regression test in your own repo, named by its ID.

## The reproductions file

**Header:**
- **Tested:** upstream repo, exact commit (and tag), how it was built, OS and compiler.
- **How to run a block:** each is self-contained bash that starts `d=$(mktemp -d); cd "$d"`, with
  the tools on `PATH`. Say what's left behind, which blocks are destructive (they only touch `$d`),
  and what extra tools any block needs (Python version, valgrind, samtools...).
- **How the outputs were captured:** verbatim, from `bash repro.sh` against that commit. `$d`
  stands for the temporary folder. Note any block run on another machine or filesystem.
- **Upstream check:** all issues and PRs, open and closed, searched on a date; which bugs are
  already reported, and which are related.

**Summary table:**

| ID | bug | reproduced | suggest an issue | upstream |
|---|---|---|---|---|

- *reproduced*: yes / partly / no (code only).
- *suggest an issue*: yes / yes (low) / comment on #N / no.
- *upstream*: none / **#N** / related: #N.

**One section per bug, `## ID: short description`:**
- `**Suggested title:**` the symptom and its trigger, at most about 90 characters.
- **One paragraph:**
  - the mechanism, with `file.c:LINE` at the tested commit;
  - why it happens;
  - a realistic trigger, and its impact;
  - then `Suggested fix:` in one sentence, offered rather than demanded.
- **A ```` ```bash ```` block:** the smallest input that shows it, inline with `printf` or from a
  seeded ```` ```python ```` block above it. Put `echo "exit $?"` after the failing command, and
  add the `ls`, `head` or `cmp` lines that make the damage visible.
- `Observed (what to look at):` and then a plain ```` ``` ```` block with the output, verbatim.
- `Expected:` one or two sentences.
- `Reproduced: **yes**. Upstream: none.`, or `Upstream: #N (open or closed; what it says)`, or
  `related to #N`.

Separate sections with `---`. Bugs that share a root cause share a section.

## Issue drafts

**Header:**
- `# Draft issues for OWNER/REPO (not posted)`, and how the sections map: `## N. ID` holds a
  `**Title:**` line, and the rest is the body.
- The commit the repros were run on.
- The command that posts one: `gh issue create -R OWNER/REPO --title "..." --body-file BODY.md`.
- How placeholders like `#ISSUE-XX-NN` are replaced once the issues have numbers.
- The existing issues the drafts cite.

**Each body:**
- If the user wants to say the draft was AI-assisted, a short note at the top:
  `> [!NOTE]` and `> Drafted with an AI assistant.`
- The first sentence names the version and commit; then the symptom.
- The mechanism, with permalinks at the commit:
  `https://github.com/OWNER/REPO/blob/COMMIT/file.c#L10-L20`.
- **Repro:** the block and its output, as a ```` ```text ```` block.
- **Expected:** what should happen.
- A short suggested fix.

**Tone:** short and factual, crediting the tool. Never write "critical", "obviously" or
"careless". Say what you checked.

**Grouping:** one bug per issue, unless the bugs share a root cause.

## Rules

- **Pin upstream.** Build the exact commit, and capture every output from it. Before posting,
  rebuild the current upstream and rerun the repros: a bug may already be fixed.
- **The smallest input that shows the bug.** Use inline or seeded synthetic data, never private or
  unpublished data; a public accession only when real data is essential. A big repro states its
  size, runs on a compute node, and is marked `<!-- check: skip REASON -->`.
- **Safe and self-contained.** Each block uses its own temporary folder and touches nothing outside
  it, the destructive ones most of all.
- **Verbatim output only.** Never edit an Observed block by hand, except to write the temporary
  folder as `$d`.
- **Reproduced is not the same as read.** "Code only" findings say so. A crash seen only under
  valgrind is "partly".
- **Check upstream first:**
  ```sh
  gh issue list -R OWNER/REPO --state all --search "WORDS" --limit 50
  gh pr list -R OWNER/REPO --state all --search "WORDS"
  ```
  Record what you found in the summary table.
- **Run the checker before handing over,** and again before posting. Every repro must print what
  its file says.
- **Never post without the user's yes.** Get it for each batch: issues go public under their
  GitHub account. Drafts stay local, in `notes/`, and stay uncommitted if the user prefers. Once
  posted, record each issue's URL in the summary table and replace the `#ISSUE-ID` placeholders.

## The checker

```sh
python3 ~/.claude/skills/bug-repro/check_repros.py notes/TOOL_repros.md --path UPSTREAM_BUILD_DIR \
    [--only XX-01,XX-07] [--timeout 600] [--keep] [--prelude stubs.sh]
```

- **What it runs:** each ```` ```bash ```` block, after any ```` ```python ```` setup blocks in its
  section, as `bash repro.sh` in a fresh temporary folder, with `UPSTREAM_BUILD_DIR` first on
  `PATH`.
- **What it compares:** the merged stdout and stderr against the next output block (```` ``` ````,
  ```` ```text ```` or ```` ```console ````). The temporary folder is written as `$d`, process ids
  in crash lines become `PID`, and trailing spaces are ignored.
- **Section markers:** `<!-- check: skip REASON -->` skips a section; `<!-- check: varies -->`
  runs it but doesn't fail on a difference (races).
- **`--prelude`:** bash run before each block, for example to stub `curl` or `git clone` so repros
  run offline.
- **Exit status:** 1 if any repro differs.

**Tested on the FastK example above,** against FastK commit 0e24fb4: every section checked
matches.

**Sandbox:** some tools write straight to `/tmp` whatever `TMPDIR` says, so run the checker where
`/tmp` is writable (outside a sandbox).
