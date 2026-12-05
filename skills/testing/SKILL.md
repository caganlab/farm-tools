---
name: testing
description: Plan, build and run tests for bioinformatics tools and pipelines (Rust command-line tools, Python pipelines, R packages), especially on an LSF cluster. Covers golden byte-identical harnesses; differential tests against reference tools (samtools, seqkit, gffread, bcftools, R or scipy for statistics); hand-rolled robustness and differential fuzzing run as LSF job arrays; truth sets, held-out data and gates; before/after benchmarks; and turning every bug into a regression test. Use when asked to test, stress test, fuzz, validate, benchmark, or "optimise but keep output byte identical"; to compare with another tool; to set up a test harness or CI tests; when someone asks "are we sure there are no bugs?" or "does it replicate X faithfully?"; or before merging or releasing a change that touches outputs.
---

# Testing bioinformatics tools

This skill is distilled from many sessions of testing genomics tools on the Sanger farm. Templates are in `templates/`:
- `golden/`: a byte-identical regression harness.
- `fuzz/`: an LSF fuzz runner, a binary snapshot script and an old-vs-new differential fuzz loop.

`bq` and `bdone` are the farm-tools job helpers; plain `bsub` works the same way.

## First: which kinds of testing does this need?
- **A refactor or optimisation that must not change output.** Use a golden harness (§1), then a real-data sweep and an independent review.
- **Something another tool already does** (faidx, `gffread -x`, bedcov, k-mer counting, ...). Use differential tests against that tool (§2).
- **Parsers and CLIs that read untrusted files.** Use robustness fuzzing, plus differential fuzzing when there is an oracle (§3).
- **A scientific method** (detection, classification, annotation). Use ground truth and gates (§4). Agreement with another tool is not accuracy.
- **Speed.** Benchmark old against new (§5).
- **Always:** every bug found becomes a named regression test in the repo (§6).

Before starting, tell the user the plan in a few lines, including what each layer can and cannot show.

## Ground rules (missing these costs the most time)
- **Test the binary you think you're testing.**
  - `cargo test` does not rebuild the release binary, so run `cargo build --release` first and check `--version` or `git describe`.
  - Freeze binaries before submitting jobs (`templates/fuzz/snapshot.sh`). LSF jobs read the binary when they start, so a rebuild while they're queued tests the wrong build. Kill and resubmit any job that would run a stale binary.
  - For Python, test the installed package in a clean env as well as the checkout. Source-tree paths make tests pass in the checkout and fail when installed: `env -i HOME=$HOME PATH=<env>/bin:/usr/bin:/bin <env>/bin/python -m unittest discover -s tests -p 'test_*.py'`.
  - After a release, rerun the quick golden cases on the downloaded release binary.
- **Check the harness before trusting a result.**
  - "Every window differs" and "40 proteins missing" have both turned out to be harness bugs: a CRAM needed an index, and a scorer couldn't parse the other tool's headers. Run the harness on a known-equal pair first.
  - A filter test that selects zero records tests nothing.
  - A gate that passes nothing, or everything, is suspect. One pipeline's evidence gate silently passed nothing in every species while its hundreds of unit tests passed.
  - Assert on every confidence metric you compute. A chance-level identity score that is computed but never checked lets false calls through.
- **Where to run.**
  - Unit tests and quick checks can run interactively. Never run them on a login or head node.
  - Anything longer than a minute or two, anything multi-core, and anything on real data goes to LSF jobs: arrays for sweeps, waited on with `bdone` (or `bwait`).
  - A wait that times out is not completion, so check the job state.
  - Pass `$LSB_JOBINDEX` through a script or a quoted `bash -c '...'` so it isn't taken literally.
- **Scratch space and files.**
  - Run each case or fuzz iteration in a `mktemp -d` directory removed on exit (`trap 'rm -rf "$w"' EXIT`). In jobs, use node-local `/tmp`.
  - Tests must not write into the repo.
  - Shared `/tmp` and Lustre file-count quotas fill up, so use one cargo target dir (not one per variant). Delete benchmark data and test copies when done. Commit only scripts, small fixtures and result tables.
  - Container or module wrappers often see only certain mounts, so give them absolute paths.
- **Keep the harness.** Put it in the repo: `tests/` for cargo or unittest, and `bench/` or `dev/` with a README for cluster-scale scripts. A harness that lives only in a session's scratch directory disappears with it.

## 1. Golden (byte-identical) regression harness
Start from `templates/golden/` (see its README).

1. Build the reference binary from the current release or main and freeze it as `bin/tool_ref`. Build the working tree into one separate target dir and copy it to `bin/tool_new`.
2. Write `cases.txt` with lines `tier|name|args`; `$C` stands for the corpus dir.
   - `q` cases take seconds and run on every check. `s` cases are slower and run at checkpoints, serially, for clean timings.
   - Cover every subcommand and option family, plus `--help` and `--version`.
   - Cover the input variants: plain, gzip, BGZF and stdin; 1 vs N threads; an empty file; no trailing newline; CRLF; lowercase/soft-masked; IUPAC and N; non-ASCII; very long lines; duplicate IDs; truncated or corrupt gzip; a missing file; bad arguments.
   - Error cases count, because the exit code and message are output too.
   - Generate edge inputs with a small script instead of committing many files.
3. Record the baseline twice and compare it with itself. If it isn't deterministic (for example, ties broken in hash-map order), make a reference build with only that fixed, or normalise that one thing.
4. `compare.py` compares stdout, stderr, the exit code and every file byte for byte.
   - Normalise only named, explained things: dates, version strings, panic locations, thread ids, and outputs known to be unordered. List each at the top of the file.
   - No broad regexes.
5. Gate every commit on "N cases compared, 0 differences", plus the timing table from the `.time` files.
6. Fixtures miss things, so add two more checks:
   - A real-data sweep as an LSF array over many genomes or samples, e.g. every command × input variant × thread count.
   - An independent review: a reviewer subagent, or the user running `/code-review`. Aim it at error paths: swallowed write errors, a dying reader thread read as EOF, huge allocations from extreme arguments, quadratic paths. A large golden suite has missed all of these before.
7. Intended output changes: list each one with an example diff and get the user's agreement. Update the goldens in a commit of their own. Never regenerate goldens just to make the check pass.

For a golden test that runs under `cargo test`, keep expected files in `tests/data/expected/<variant>/` and report the first differing line.

## 2. Differential testing against a reference
- **Good oracles:**
  - samtools (faidx, region extraction, flagstat, idxstats, bedcov).
  - seqkit (stats, sliding, translate), seqtk, `gffread -x/-y`, cutadapt, bcftools, bedtools, EMBOSS, `gzip -dc`.
  - R (`fisher.test`, `mantelhaen.test`) or scipy for statistics.
  - An independent Python re-implementation.
  - Load modules at exact versions and record them.
- **Compare what is really comparable.**
  - Bytes when the format is the same.
  - An md5 of sorted or concatenated records where order or splitting legitimately differs, e.g. multi-threaded part files.
  - Per-cell values with a stated tolerance for numbers.
  - Give counts with denominators: "0 of 3,326 windows differ".
- **Explain every difference before fixing anything.** It may be a bug in ours, a bug in theirs, a definition difference (report both values), or a deliberate divergence. Record deliberate divergences in the README and in test comments ("checked with samtools 1.20"). Divergence where your tool is better is fine; keep the oracle as a test.
- **Take reference values from the reference, never from memory** (genetic-code tables, statistics results).
- **"Are we sure it replicates X faithfully?"** Answer with an honest coverage statement: which commands, which data, at what scale, and what was never compared.

## 3. Fuzzing
Hand-rolled fuzzers work well without cargo-fuzz or a nightly toolchain. There are two kinds.
- **Robustness.** Random or corrupted inputs; it passes if there is no crash, panic, hang or huge allocation (errors are fine). In Rust, write a fuzz example binary:
  - Build it with a `[profile.fuzz]` that has `inherits = "release"`, `panic = "unwind"`, `overflow-checks = true` and `debug-assertions = true`.
  - It truncates and corrupts real files, catches panics, groups them by source line, and has a hang watchdog.
- **Differential.** Random valid inputs from a seeded generator, run through the old and new binaries (`templates/fuzz/fuzz_diff.sh`) or through the tool and an oracle. Compare all outputs.

Running them:
- Make each run deterministic per seed (`--seed S --iters N`) so any failure reproduces exactly. Add a `KEEP=1` flag that keeps failing cases.
- Freeze the binaries, then run an LSF array where seed = base + `$LSB_JOBINDEX` (`templates/fuzz/lsf_run.sh`): `bq -a 1-16 -m 2G -t 4h -J fuzz_parse -- "$PWD/lsf_run.sh" parse 1000 2000`. Work in node-local scratch.
- Fuzz a frozen snapshot or a copy of the repo while development carries on.
- For each finding:
  1. Minimise it.
  2. Write a self-contained `repro/<id>/run.sh`.
  3. Rank it by severity (wrong result, then crash, then hang, then bad message) in a findings report.
  4. Fix it and add a named regression test (§6).

  Re-run the fuzzers after the fixes and report the case counts.
- valgrind memcheck on the release binary is worth a run for unsafe code or a C oracle.

## 4. Ground truth, gates and evaluations
- **Tool-against-tool agreement is not accuracy.** Build ground truth:
  - Plant known features in real or simulated data.
  - Derive truth from a reference, e.g. by alignment.
  - Or curate truth and record its sources.
- **Check the benchmark can be passed at all.** Features planted where no method could detect them make the benchmark meaningless.
- **Prevent leakage.** Hold what's tested out of whatever builds the references (holdout databases, references rebuilt without the test genus, leave-one-out).
- **Gates come in two sizes.**
  - A small labelled fixture in CI, with floors and ceilings set just below and above current main (e.g. floors 2 points under).
  - A full-scale cluster script for what the fixture can't exercise. It should `submit`, then `check`, and exit 1 on failure.
- **Every gate must be able to fail and to pass.** Check each one gives both outcomes on known cases.
- **After a gate passes, ask whether it reflects biology.** For example: is the region actually supported by reads?
- **Report before→after with denominators**, e.g. "recall 691→707/894". Say which comparisons are independent and which aren't (multiple testing, overlapping clades).
- **Re-run dated numbers rather than quoting them.**

## 5. Benchmarks
- Freeze the old binary. Time old and new in the same job, on the same node and input files, alternating the order or after a warm-up run.
- Repeat each measurement (`hyperfine -w 1 -r 5`, or `/usr/bin/time -f '%e %M'` and take medians), and record peak RSS.
- Interactive nodes are shared and noisy, so for numbers you'll quote, use a job. Never mix numbers from different nodes.
- "Have we lost performance anywhere?" needs a table over every subcommand and input type, not just the optimised path.
- Delete benchmark inputs and outputs afterwards. Keep the script and the results table.

## 6. Bugs into regression tests; unit and CLI tests
- **Every fixed bug gets a test named after it.** Generate its input at test time (under `CARGO_TARGET_TMPDIR`) rather than committing data. Confirm review findings against the code before fixing them.
- **Test the CLI, not just the library.**
  - Run the built binary from the tests (`env!("CARGO_BIN_EXE_<name>")`).
  - Parse every subcommand with `try_parse_from`. A tool with 100+ passing unit tests had every search command panic in debug builds.
  - Check `| head` (broken pipe), stdin, `-` and missing files.
  - Run `cargo test` in debug as well, for the overflow checks.
- **Seeded random tests.** Put a small xorshift or LCG generator in the test with a fixed seed, and compare the new implementation with the old or naive one across many sizes.
- **Python.**
  - `unittest` needs nothing installed: `python -m unittest discover -s tests -p "test_*.py"`.
  - Keep small fixtures in `tests/data`.
  - Tests that need external tools should skip cleanly when the tools are missing.
  - Run the whole pipeline in a separate smoke test as a job.
- **R.** Use testthat. Install the Suggests packages first, or validation tests skip silently. Compare with plain-R reference implementations and exact invariants.
- **Terminal and interactive tools.**
  - Drive them in a pseudo-terminal (Python `pty.fork`): send keys, then check the output and the exit status.
  - Stub external commands with shell functions.
  - Use throwaway git repos and caches (`XDG_CACHE_HOME`) and dry-run flags.
  - Say plainly what couldn't be seen, such as real terminal rendering.

## Reporting
- **Lead with the gate result and the numbers:** cases compared and how many differ, recall with denominators, the timing table. Then say what was not covered.
- **Write numbers only from outputs you've seen.** If something you said turns out wrong, correct the record.
- **Don't commit until the tests pass.** Record where the harness lives and how to run it, in the README or tests README.
