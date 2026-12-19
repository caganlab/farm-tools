# farm-tools

Small terminal tools for working on the LSF farm over ssh. They are
plain bash and Python 3 scripts (standard library only), they call no web services (except
`relcheck`, which looks things up on crates.io, GitHub and bioconda, with no login needed), and they
only read: none kills, moves or deletes anything. The exceptions are `bq`, which submits the job
you give it, `cspace clean`, which deletes old temp files after showing them and asking, and `hub`,
which writes only to its own git repo.

The most useful one is probably **the jobs picker, `bjpick`**: a pop-up list of your jobs where the
highlighted job shows a live card (time against its limit, memory and CPU against what it asked for,
why it is pending or how it failed) and the tails of its stdout and stderr, updated every two
seconds. Just type `bjpick` in any terminal.

## Quick start (on the farm)

```bash
git clone https://github.com/caganlab/farm-tools ~/farm-tools
cd ~/farm-tools
./install.sh --deps
```

That links the tools into `~/.local/bin` and downloads anything they need that you don't already
have (fzf, fd, mdcat, viu and chafa, as prebuilt Linux binaries, into the same directory; no
root or compiling). Without `--deps` it only links the tools and lists what is missing. If it says
`~/.local/bin` is not on your `PATH`, add the line it prints to `~/.bashrc` and open a new shell.
Then try:

```bash
bjstat          # summary of your jobs
bjpick          # the jobs picker; Esc closes, Enter follows a job's logs
bq -x -m 8G -t 2h -- echo hi    # dry run: shows the bsub command it would submit
```

Every tool has `-h`. Updating is `git pull` in `~/farm-tools` (the installed commands are links, so
they update with it). `./install.sh --uninstall` removes the links. The installer never overwrites a
command you already have with the same name; it tells you and skips it. Set `PREFIX=/some/dir` to
install somewhere other than `~/.local/bin`.

## The tools

**`bq`** is `bsub` with sensible defaults. It prints only the job id, so `j=$(bq -m 16G -n 8 -t 30h -- cmd)`
just works. It fills in the memory request in all three places LSF wants it (`-M`, `select[mem>]`,
`rusage[mem=]`), keeps multi-core jobs on one host, picks the queue from the run limit, writes logs
to `./logs/NAME.<jobid>.out/.err`, and runs the command under bash with `pipefail`. Arrays (`-a 1-100%20`),
dependencies (`-w "$j1 $j2"`), module loads (`-l 'samtools/1.20'`) and a dry run (`-x`) are built in.

**`bdone`** waits for jobs to finish and then prints one line per job: state, exit code, peak memory
against what was requested, run time, and whether LSF killed it for memory or time. For failures it
shows the tail of stderr. Exit status is 0 when all succeeded, 1 when some failed, 3 on timeout.

**`bjstat`** is a readable summary of your jobs: counts, ETAs per job group, why jobs are pending in
plain words, jobs near their memory or time limits, memory and CPU actually used against the request
with smaller `-M`/`-n` suggestions, and how busy each queue is. `bjstat JOBID` looks at one job in
depth (time and memory bars, log tails with the LSF report trimmed, the files it has written since it
started and where, and a diagnosis of the exit), and `bjstat JOBID -F` follows its stdout and stderr
live. `bjstat --explain` is a glossary of LSF terms.

**`bjpick`** is an fzf picker over your jobs with a live preview: the job card plus the tails of its
logs, redrawn every two seconds. Enter follows the logs full-screen. If a job's stdout and stderr
are nearly empty because its tools write their own log files, it finds the newest log file the job
has written in its directories and shows that too. If you use zellij, one key gives
you a pop-up job monitor (see below).

**`figs`** browses the figures (PNG, JPG, SVG, PDF) in a project, newest first, with previews in the
terminal. It asks the terminal what it can display and uses kitty graphics (Ghostty, kitty), sixel
(WezTerm, iTerm2, foot) or chafa's text rendering (anything else, including inside zellij).
`figs -w` redraws the newest figure as it is written, which is handy in a split next to a running
plot script or a LaTeX/typst build.

**`md`** renders Markdown in the terminal with mdcat; `md -w FILE` re-renders whenever the file changes.

**`tol`** finds a Darwin Tree of Life species' data on the Wellcome Sanger Institute farm from a ToL id
(`tol dmAdoAnnu1`), a species name or part of one: assemblies and releases, reads, GenomeScope
k-mer stats and the paths to them. `tol -f ID hap1` prints the current release FASTA, `tol -p ID` the
species directory, `tol -k ID` the k-mer directory. *Note: unlike the other tools this one is
specific to Sanger's Tree of Life data layout (`/data/tol/data/<project>/<group>/<Genus_species>`)
and is only useful there. `TOL_DATA` overrides the root if it moves.*

**`tolasm`** lists the latest assembly of every Tree of Life species on the Sanger farm, one row each:
the curated FASTA it picks (ToL's designated reference, or a newer curation of the same specimen;
never a symbiont, a metagenome or hap2 alone), the second haplotype where there is one, the GCA
accession, assembly level and date (from the NCBI assembly report in each release), the NCBI
lineage (from taxonkit's local taxonomy), and ploidy from several sources side by side: GoaT's
direct measurement and estimate, GenomeScope's fitted p and FastK PloidyPlot's k-mer call, plus a
combined value whose rules `tolasm -h` explains. Filter with `-c CLADE` (any lineage name or
taxid), `--ploidy 4|3-6|poly`, `--pairs` (both haplotypes), `--level chromosome`, `--released`,
`-g` groups or `-p` projects; `--count COLUMN` counts instead, and `--paths` prints species and
path only. The scan of the whole data tree (about two minutes) is cached for a day. *Like `tol`,
it is specific to Sanger's ToL data layout.*

**`relcheck`** is for people who write tools: run it in a Rust or Python git repo and it works out
what it would take to release it to crates.io, as GitHub release binaries, and on bioconda. It says
what is already published where, what blocks a release (a version that wasn't bumped, a dependency
crates.io won't accept, a name already taken on bioconda by a different tool, no licence file), and
then prints the exact commands in the order to run them. `relcheck -V 0.4.0` plans a new version,
`-w DIR` drafts a bioconda recipe (with the source tarball's sha256 once the tag is pushed), and
`-n NAME` tries another bioconda name. It only reads; you run the commands. If you use `cratefam`
(below), it also warns when the crate's dependency on a sibling crate is behind that crate's newest
release.

**`cratefam`** is for people who maintain several Rust crates that use one another. It reads each
repo's Cargo.toml and Cargo.lock and prints the family's dependency graph layer by layer: layer 0
uses no sibling crate, and each layer uses only layers below it, so that is the order to release
in. Each dependency is marked against the newest release on crates.io:
- **ok:** the lock file has it;
- **update:** Cargo.toml already allows it, and `cargo update -p X` is enough;
- **bump:** Cargo.toml's requirement excludes it, so it needs an edit, a build and a test.

It also flags a version that is tagged but not on crates.io, and an old second checkout of a crate.
`cratefam users X -t` lists everything that uses X, directly or not. `cratefam order X` gives what
to release, in order, after X changes. `cratefam stale` lists only what is behind (exit 1 if
anything is). `cratefam notes X VERSION` prints `hub note` commands telling each crate that uses X
about the new version and the fix. `cratefam dot | dot -Tpng -o family.png` draws the graph. The
repos come from a project hub's `dir:` lines and from `~/.config/cratefam/repos` (one per line,
globs allowed), or from `-r DIR`. Release binaries are built from Cargo.lock, so an "update" left
undone ships an old copy of the sibling crate. `inbox` shows a one-line count of crates behind.
`cratefam hook` is a Claude Code SessionStart hook: in a family crate whose sibling dependencies have
newer releases, it tells the session which, the fix for each, and their CHANGELOG lines since the
locked version (silent otherwise, about half a second).

**`inbox`** is for keeping up with many Claude Code sessions at once. It reads the end of each
session's transcript on this machine (only reads; nothing is sent to them) and says which are waiting
on you: an open permission prompt, or a question in the last reply, which it shows. It also lists
replies you haven't read and sessions whose last message from you got no reply. To that it adds your
LSF jobs that failed (killed ones are grouped separately), cron failures and pending pushes (if you
use `chores`), projects in a project hub blocked on you (if you keep one), GitHub pull requests that
request your review (if `gh` is set up), and a nearly full `/tmp`. It ends with a short "Next" list.
`inbox -a` adds working and quiet sessions, and `--no-net` skips GitHub.

**`cspace`** is for people who run Claude Code on shared machines. Claude Code keeps every session's
temp files and scratchpad in `/tmp/claude-UID`. That is the node's local `/tmp`, shared with everyone
on it, and big build folders and test data pile up there. `cspace` shows how full `/tmp` is and how
much of it is yours. It breaks that down by project and session (still open or ended), lists each
session's biggest folders with rebuildable build folders flagged, and lists stray files left directly
in `/tmp`. `cspace clean` deletes what is safe: ended sessions' folders, build folders, and old temp
folders and stray files, only when nothing in them has been written for two days (`--days N`). It
shows everything first and asks; `--dry` prints the `rm` commands. To move Claude's temp files off
`/tmp` for good, export `CLAUDE_CODE_TMPDIR=/a/dir/of/yours` (mode 0700, e.g. on Lustre) in your shell
profile. New sessions then use it, and `cspace` looks there too, showing your group's file-count quota
on Lustre. `cspace hook` is a Claude Code SessionStart hook that warns when `/tmp` is 85% full.

**`hub`** is a project hub for people who run Claude Code sessions in many projects. It is a git repo
(`~/hub`, or `$HUB_DIR`; create it with `hub init`) holding one short status file per project (goal,
where it stands, next steps, what it is blocked on, what other projects could use) and notes passed
between projects. Each project's Claude sessions keep its file current (the `hub` skill below says
how), so `hub` alone prints a digest of everything, `hub -1` one line per project, and `hub changes 7`
the week's changes. A session that finds something another project should know leaves a note with
`hub note TARGET "..."`. `hub hook`, run as a Claude Code hook, tells each session about its project's
file and the notes waiting for it, and pushes new commits to a GitHub copy if the hub has one. Make
that copy a private repo: it holds unpublished work. Its issues then show up in the digest, grouped
by project.

## Examples

The outputs below are real (trimmed, paths shortened), except the `bjpick` sketch.

**Submit a job with `bq`, wait for it with `bdone`.** `bq` prints only the job id, so you can keep it
in a variable. `-x` shows the `bsub` it would run instead of submitting:

```console
$ bq -x -m 16G -n 8 -t 30h -J map -- 'minimap2 -t 8 ref.fa reads.fq.gz > aln.paf'
bsub -q long -n 8 -M 16000 -R select[mem>16000] rusage[mem=16000] span[hosts=1] -J map
     -o ./logs/map.%J.out -e ./logs/map.%J.err -W 30:00 bash -c 'set -o pipefail; minimap2 ...'

$ j=$(bq -m 16G -n 8 -t 30h -J map -- 'minimap2 -t 8 ref.fa reads.fq.gz > aln.paf')
$ bdone $j        # waits; here for a job that ran out of time
JOBID     IDX   STAT  EXIT MAXMEM       REQ    RUNTIME   REASON         NAME
642554    0     EXIT  140  330 Mbytes   8 G    1h00m     RUNLIMIT       e2e3.Huperzia_selago
    | User defined signal 2
```

Arrays and dependencies: `bq -a 1-100%20 -J chunk -- 'run.sh $LSB_JOBINDEX'`, then
`bq -w "$j" -J merge -- merge.sh` starts only when job `$j` has finished successfully.

**See all your jobs with `bjstat`:**

```console
$ bjstat
  1 running · 3 pending · 3 done · 1 failed   (done/failed = last ~hour)
  Using 1 cores, 0.1G RAM in use of 8.0G reserved

By job group  (grouped by prefix; -g name for full names)
  group          run  pend  done  fail  med runtime  fin/hr         ETA  queue
  assembly         0     3     0     0            -       0  no history  hugemem
  e2e3             1     0     3     1        7m30s       4      ~4m07s  normal

Why pending
      3  There are no suitable hosts for the job

Needs attention
  1 job(s) failed:
            642554  e2e3.Huperzia_selago  exit 140, TERM_RUNLIMIT: job killed after reaching
                    LSF run time limit   .../logs/e2e3.Huperzia_selago.642554.err

Resource use of finished jobs  (to right-size the next batch)
  group  n  med mem  peak mem  requested  cpu eff  suggestion
  e2e3   3     0.8G      0.8G       8.0G      98%  -M 2G would do
```

**Look into one job with `bjstat JOBID`** (`-F` follows its logs live instead):

```console
$ bjstat 642554
642554  e2e3.Huperzia_selago  EXIT  queue normal  1 core  node-13-27

Time
  submitted 11:45, waited 1s in the queue
  started   11:45, ran 1h00m of 1h00m limit  ████████████████████████
  finished  12:45 (4m51s ago)

Resources
  memory    max 0.3G, avg 0.1G of 8.0G  █░░░░░░░░░░░░░░░░░░░░░░░  4% efficient
            next time -M 1G would do (uses < 1/4 of the request)
  cpu       0.1 of 1 core(s) on average  (11% efficient, peak 1.0)

Exit
  exit code 140: SIGUSR2 (LSF run-limit warning)
  TERM_RUNLIMIT: hit the queue's / -W run limit; use a longer queue or checkpoint

Logs
  stdout: .../logs/e2e3.Huperzia_selago.642554.out  2K, last write 4m52s ago
  stderr: .../logs/e2e3.Huperzia_selago.642554.err  22B, last write 4m58s ago
    │ User defined signal 2
```

**Pick a job with `bjpick`.** A sketch of the screen: your jobs on the left; on the right, the same card for the highlighted
job plus the last lines of its stdout and stderr, redrawn every two seconds. Move with the arrow
keys, type to filter, Enter to follow a job's logs full-screen, Esc to close.

```console
$ bjpick
  642901 RUN   normal  8  map.chr1      myproject  │ 642901  map.chr1  RUN  queue normal  8 cores
> 642554 EXIT  normal  1  e2e3.Huper…   rnaedit    │ Time
  983557 PEND  hugemem 16 asm.v2        assembly   │   started 11:45, ran 23m of 30h limit  ██░░░
                                                   │ ── stdout · 2K · last write 3s ago · live ──
                                                   │ [M::mm_idx_gen] read 1.2 Gbp ...
```

**Browse figures with `figs`:**

```console
$ figs                     # figures in this project (git repo or dir), newest first, with previews
$ figs -w results/         # keep showing the newest figure written under results/
$ figs show plots/pca.png  # draw one figure right here
```

**Read Markdown with `md`:** `md README.md`, `md -w notes.md` (re-renders whenever it changes), or
`some-command | md`.

**Plan a release with `relcheck`** (trimmed, path shortened):

```
$ relcheck -V 0.4.0
tidk 0.4.0  (Rust crate, ~/telomeric-identifier)
crates.io
  ✓ tidk: crates.io has 0.3.3; 0.4.0 would be new (owners: Euphrasiologist)
GitHub release
  ✓ cargo-dist release workflow: .github/workflows/release.yml (pinned 0.30.2, you have 0.34.0)
bioconda
  ✓ recipe recipes/tidk exists (version 0.3.3; built package 0.3.3)
  · native libraries in Cargo.lock -> recipe needs host: openssl, build: cmake
Steps
   1. sed -i 's/^version = "0.3.3"/version = "0.4.0"/' Cargo.toml   # and Cargo.lock: cargo update -p tidk
   ...
   4. git tag v0.4.0
   5. git push origin main v0.4.0
   6. d=$(mktemp -d) && git clone --depth 1 --branch v0.4.0 … $d && cd $d
   7. cargo publish --dry-run
   ...
```

**Find a species' data with `tol`:**

```console
$ tol dmAdoAnnu1
Adonis annua  (dicots · taxon 212759 · darwin, tol)
  /lustre/scratch122/tol/data/f/6/0/d/d/9/Adonis_annua

Release  reference → GCA_964200825.2
  dmAdoAnnu1.hap1.2        GCA_964200825.2    GCA_964200825.2.fa.gz 4.2G ★
  dmAdoAnnu1.hap2.2        GCA_964214385.2    GCA_964214385.2.fa.gz 4.2G

Reads
  dmAdoAnnu1   hic-arima2     1 cram (284.4G)
  dmAdoAnnu1   pacbio         12 bam (278.8G)

K-mers  k31
  GenomeScope: haploid 7.12 Gb, het 26.1%, fit 90.9%

$ minimap2 -x asm5 $(tol -f dmAdoAnnu1 hap1) my_contigs.fa > aln.paf
$ cd $(tol -p 'Adonis annua')
```

## What each tool needs

The installer checks all of this. LSF, Python 3, curl, `pdftoppm` and ImageMagick are already on the
farm's head nodes.

| Tool | Needs |
|------|-------|
| `bq`, `bdone` | LSF (`bsub`, `bjobs`) |
| `bjstat` | LSF, Python 3.8+; `fd` for the "files written" section |
| `bjpick` | LSF, Python 3, `fzf` 0.56+, `curl` (for the live preview) |
| `figs` | `fzf`, `fd`, and `chafa` and/or `viu`; `pdftoppm` for PDFs, `inkscape` or ImageMagick for SVGs |
| `md` | `mdcat` (or Python `rich` with `md -r`) |
| `tol` | Python 3; access to the Sanger ToL data tree |
| `tolasm` | Python 3.8+, access to the Sanger ToL data tree; `taxonkit` (with NCBI's taxdump) for lineages; `goat-cli` for GoaT ploidy (optional) |
| `relcheck` | Python 3, git, internet access; `cargo` for Rust repos; `gh` and `dist` (cargo-dist) to run the steps it prints |
| `cspace` | Python 3; `lfs` for the Lustre quota line (optional) |
| `inbox` | Python 3; optional: LSF (`bjobs`), `gh` (or `GH=/path/to/gh`), `chores`, a hub in `~/hub` or `$HUB_DIR` |
| `hub` | Python 3.8+, git; optional: `gh` (or `GH=/path/to/gh`) for a GitHub copy's issues |
| `cratefam` | Python 3.11+ (or `tomli`), git, access to index.crates.io (`--offline` uses the cache); Graphviz `dot` for drawing |

## Other LSF sites

The queue names default to those of the Wellcome Sanger Institute farm (`normal` up to 12 h, `long`
up to 48 h, `week` up to 7 days, then `basement`). Set your own with environment variables:

```bash
export BQ_QUEUES="short:60 medium:720 long"   # queue:max-minutes, shortest first; the last has no limit
export BQ_DEFAULT_QUEUE=medium                # used when no -t is given
export BJSTAT_QUEUES="short medium long"      # general queues bjstat compares when suggesting a switch
```

Other overrides: `FIGS_MODE=kitty|sixel|symbols` forces a figure renderer, `FIGS_CHAFA` points at a
chafa binary that isn't on `PATH`, `MDCAT` likewise for mdcat, and (with zellij)
`ZBIG_GEOM="x y width height"` sets the size `zbig` grows a pane to.

If you use Claude Code, `bjstat` also tells you which Claude session submitted each set of jobs, by
reading the session files under `~/.claude`. Without them that column is simply left out.

## Optional: Claude Code skills

If you use Claude Code, `skills/` holds skills that a Claude session loads when a task calls for
them. `./install.sh --claude` links them into `~/.claude/skills`.

**`testing`** is a method for testing bioinformatics tools on a cluster, distilled from many
sessions of testing genomics tools on this farm. It helps Claude choose between and run:
- golden byte-identical regression harnesses (for refactors and optimisations);
- differential tests against reference tools such as samtools, seqkit, gffread and bcftools;
- hand-rolled robustness and differential fuzzing as LSF job arrays;
- truth sets, held-out data and gates for scientific methods;
- before/after benchmarks;
- regression tests for every bug found.

It also carries the lessons that cost the most time: testing a stale binary, a harness bug that
looks like a result, a gate that can't fail, and scratch files filling `/tmp` or the Lustre
file-count quota. `skills/testing/templates/` has a ready golden harness (`run.sh`, `compare.py`,
`check.sh`) and fuzz scripts (`lsf_run.sh`, `snapshot.sh`, `fuzz_diff.sh`). They are plain shell
and Python, usable without Claude.

**`bug-repro`** is for bugs found in another tool, typically one you reimplement or compare outputs
against. It has Claude write them up as a numbered review, then as reproductions: each bug gets a
self-contained bash block on a tiny input, its verbatim output, what was expected, the source lines
at a pinned commit, a suggested fix and the upstream issue status. Then, only when you say so, it
writes GitHub issue drafts ready to paste. `skills/bug-repro/check_repros.py` reruns every repro in
such a file against an upstream build and diffs each against the output written under it, so a
file stays true and can be rechecked against a new upstream version. The format follows
[mmkt's FastK reproductions](https://github.com/ARU-life-sciences/mmkt/blob/main/notes/fastk_repros.md).
Nothing is ever posted without your yes.

**`release-setup`** makes a repo release-ready, once, before its first release: a CHANGELOG.md, and
for a Rust tool a cargo-dist (0.34) GitHub workflow that builds binaries for macOS, Linux and Windows
when a version tag is pushed. Rust libraries and Python packages get source-only releases, and a CI
test workflow (`templates/ci.yml`) is optional. It carries the traps that broke real releases: `dist
init` adding unwanted targets, a missing `repository` field, libdeflate failing under MSVC, a tag
pushed together with the workflow starting no run, and old cargo-dist pins whose runners no longer
exist.

**`release`** cuts a version: it runs `relcheck`, bumps the version, writes the CHANGELOG entry, builds
and tests as an LSF job, then tags, publishes to crates.io from a clean clone of the tag, and handles
bioconda (usually the bot's PR). It asks before every step that publishes. With `cratefam`, it brings
sibling-crate dependencies up to date first, and afterwards leaves hub notes for the crates that use
the new release.

**`hub`** tells Claude sessions how to keep the project hub (see `hub` above): when to update a
project's file and how to keep it short and current, how to leave notes for other projects, and what
to do with notes waiting for this one. It ends with the setup (`hub init` and the hooks).

## Optional: zellij

Nothing above needs zellij. If you do use it (a terminal multiplexer, like tmux), the jobs picker
and figure browser can pop up over whatever you're doing with one key: `Alt b` for jobs, `Alt e`
for figures, and `Alt s` switches to another of your zellij sessions. Set it up with:

```bash
./install.sh --zellij            # add --deps to also download zellij 0.42 if you don't have it
```

This also installs `zbig`, a small helper that grows the pop-up pane to nearly full screen (zellij
can't size pop-ups from a keybinding itself), and `zpick`, the session switcher. zellij 0.42 has no
command to switch sessions from a script, but its plugins can, so `zpick` lists your sessions
(exited ones too) in fzf and hands your choice to `zswitch`, a 70-line plugin whose Rust source is
in `zswitch/` and whose compiled form (`zellij/zswitch.wasm`) is linked into
`~/.config/zellij/plugins`. Enter switches, and `ctrl-n` starts a new session named as you typed,
in the current directory. The first time, zellij pops up a question asking whether zswitch may
change sessions: press `y`, and it remembers. Outside zellij, `zpick` simply attaches.
To rebuild the plugin yourself: `rustup target add wasm32-wasip1 && cd zswitch && cargo build --release`.

Then add the keys:

1. If you have no `~/.config/zellij/config.kdl` yet, create one with
   `mkdir -p ~/.config/zellij && zellij setup --dump-config > ~/.config/zellij/config.kdl`.
2. Paste the `shared { ... }` block from `zellij/keybindings.kdl` inside the `keybinds { ... }` section.
   None of the keys clashes with zellij's own, and they work in every mode.
3. Check it with `zellij setup --check` (it should say "Well defined"), then start a new session or
   detach and reattach.

On a Mac the terminal must send Option as Alt: in Ghostty add `macos-option-as-alt = true` to its
config; in iTerm2 set Profiles › Keys › Left Option key to "Esc+".

## Licence

MIT.
