# TOOL bug reproductions

Reproductions for the TOOL bugs listed in `notes/TOOL_review.md` (XX-01..XX-NN), written so that
each can be pasted into a GitHub issue on https://github.com/OWNER/REPO.

**TOOL version tested:** OWNER/REPO commit `COMMIT` (vX.Y), built with BUILD on PLATFORM
(OS, compiler).

**How to run a block.** Each block is self-contained bash: it makes a fresh directory with
`mktemp -d`, writes its inputs there, runs the TOOL programs (they must be on `PATH`) and prints
what shows the bug. The files stay in `$d` for inspection (`rm -rf "$d"` afterwards). The
destructive cases (XX-..) only touch files the block made in `$d`. Extra needs: NONE / Python 3.9+
(seeded inputs) / valgrind / samtools.

**How the outputs were captured.** Each "Observed" block is the verbatim output of running the
block with `bash repro.sh` against the COMMIT binaries, with the temporary directory written as
`$d`. Bash reports crashes from a script as `repro.sh: line N: PID Segmentation fault ...`.
Recheck them all with
`python3 ~/.claude/skills/bug-repro/check_repros.py notes/TOOL_repros.md --path BUILD_DIR`.

**Upstream check** (all issues and PRs of OWNER/REPO, open and closed, on DATE). NONE of the bugs
below is reported yet / XX-NN is issue #N.

## Summary

| ID | bug | reproduced | suggest an issue | upstream |
|----|-----|------------|------------------|----------|
| XX-01 | SHORT DESCRIPTION | yes | yes | none |

---

## XX-01: SHORT DESCRIPTION

**Suggested title:** SYMPTOM when TRIGGER

MECHANISM, with `file.c:LINE` at COMMIT: what the code does, why that is wrong, a realistic way to
hit it, and what it costs the user. Suggested fix: ONE SENTENCE.

```bash
d=$(mktemp -d); cd "$d"
printf '>s\nACGT\n' > in.fa
TOOL ARGS in.fa; echo "exit $?"
```

Observed (WHAT TO LOOK AT):

```
OUTPUT, VERBATIM
```

Expected: WHAT SHOULD HAPPEN.

Reproduced: **yes**. Upstream: none.

---
