---
name: release-setup
description: Make a repo release-ready, once per repo, before its first release. Adds a CHANGELOG.md. For a Rust crate with binaries it adds a cargo-dist (dist 0.34) GitHub release workflow; for Rust libraries and Python packages it sets up source-only releases; optionally a CI test workflow. Use when asked to set up releases, release binaries, cargo-dist, a release workflow or a CHANGELOG, "make X release-ready", or when relcheck reports no release workflow or no CHANGELOG. Cutting a version is the release skill's job, which comes after this one.
---

# Make a repo release-ready

The setup is one local commit, separate from any version bump. Nothing here publishes anything. Pushing that commit is an outward step, so confirm before doing it. After this, the `release` skill takes over.

## 0. Look first
- Run `relcheck --offline` in the repo (farm-tools). It shows the package type (Rust crate, Rust workspace or Python), the tag style, any workflow, and whether there is a CHANGELOG.
- Respect each repo's habits. Some projects attach binaries by hand on purpose. Leave out repos the user only contributes to.
- Ask the user once, giving defaults:
  - **Targets:** the 4 below are the default.
  - **Tag style,** if the repo has no tags yet: `vX.Y.Z` or bare `X.Y.Z`.
  - **Whether they want a CI test workflow** (section 3).

## 1. CHANGELOG.md
If there is none, create one from `templates/CHANGELOG.md`.
- **Heading style:** `## X.Y.Z` (or `## X.Y.Z (Name)` if releases are named). The version comes first, with no `v`, no brackets and no date. cargo-dist 0.34 takes the GitHub release title from the heading text, so a date or `[X.Y.Z]` in the heading ends up in the title.
- If the repo already uses another style, keep it, and note that its releases need `gh release edit TAG --title ...` after the build.
- **`## Unreleased`** collects changes between releases. The release skill renames it to the new version.
- **Existing tags:** you can add short entries for them from `git log --oneline A..B`. Keep the prose plain and factual.

## 2a. Rust crate with binaries: cargo-dist 0.34
On a fresh repo, **don't run `dist init`**. With `--yes` it writes dist-workspace.toml and default targets, and it adds targets nobody asked for even when given `-t`. Copy the config block instead:

1. **Cargo.toml `[package]`:**
   - `repository = "https://github.com/OWNER/REPO"` is required, or `dist generate` stops with "Github CI support requires you to specify the URL".
   - Also check `description`, `license`, `readme`, and an `include = [...]` list (e.g. `["/src", "/tests", "/Cargo.toml", "/Cargo.lock", "/README.md", "/LICENSE", "/CHANGELOG.md"]`), so crates.io gets only the sources.
2. **The dist block:** append `templates/dist-config.toml` to the workspace root's Cargo.toml, then choose the targets:
   - **Default:** `aarch64-apple-darwin`, `x86_64-apple-darwin`, `x86_64-unknown-linux-gnu`, `x86_64-pc-windows-msvc`.
   - **Drop Windows** if the code uses Unix-only APIs. Check first with `cargo check --release --target x86_64-pc-windows-msvc`. For crates with C dependencies (libdeflate, zstd), add `--config "target.$T.libdeflate.rustc-link-lib=[]" --config "target.$T.zstd.rustc-link-lib=[]"` to check without the C toolchain.
   - **Add `x86_64-unknown-linux-musl`** for users on old Linux. The gnu binary is built on ubuntu-22.04, so it needs glibc 2.34+, and libssl.so.3 if it links OpenSSL. A musl build needs no OpenSSL (use rustls), and mimalloc helps its speed.
   - **Add `aarch64-unknown-linux-gnu`** if wanted; it builds natively on ubuntu-22.04-arm.
   - **Runners in 0.34:** macos-15 (arm), macos-15-intel, ubuntu-22.04, ubuntu-22.04-arm, windows-2022.
   - **Debug info:** if `[profile.release]` keeps it for profiling, add `debug = false` under `[profile.dist]`.
3. **Windows with libdeflate:** pin libdeflate-sys at 1.26.1 (`cargo update -p libdeflate-sys --precise 1.26.1`). Version 1.27.0 fails under MSVC ("C atomics require C11").
4. **Generate:** run `dist generate`, which writes `.github/workflows/release.yml`.
   - `dist generate --check` must exit 0.
   - `dist plan` lists the archives.
   - `dist plan --tag=vX.Y.Z` fails if the tag doesn't match the Cargo.toml version.

   Never hand-edit release.yml: the workflow reads the targets from the plan, so a later target change only touches Cargo.toml.
5. **Optional local build:** `dist build --artifacts=local --target x86_64-unknown-linux-gnu`, as a cluster job.
6. **Replace any older release workflow** in the same commit.
7. **Upgrading an old cargo-dist pin:** `dist init --yes` keeps the config and its targets, bumps `cargo-dist-version` and regenerates the workflow. Versions below about 0.28 use retired ubuntu-20.04 runners whose jobs queue forever, so they must be upgraded.

## 2b. Rust library, or Python package
dist refuses a workspace with no binaries, so these get source-only releases. At release time:
```bash
awk -v v=X.Y.Z '{h=$0; gsub(/[][]/, "", h)} h ~ /^## / {if (f) exit; split(h, a, " "); if (a[2] == v) {f=1; next}} f' CHANGELOG.md | sed '/./,$!d' > "$TMPDIR/notes.md"
gh release create TAG -R OWNER/REPO --verify-tag --title "X.Y.Z" --notes-file "$TMPDIR/notes.md"
```
`--verify-tag` is required. Without it, gh creates the tag itself on whatever the remote branch is, for example after a failed push.

## 3. Optional: a CI test workflow
Ask first; it is separate from release.yml. `templates/ci.yml` runs `cargo test` on Linux, Apple silicon and Intel macOS, plus `cargo clippy`. Adapt the matrix, for example with an MSRV job, or a build with the SIMD code compiled out so the portable path is tested too. A CI run on macOS often finds platform breakage that would otherwise only appear in the release run.

## 4. Commit, then push the branch and the tag separately
- **Commit:** make one commit, "Set up cargo-dist releases and CHANGELOG". Stage files by name, because sandboxes can leave placeholder files.
- **Push the branch on its own, and the first tag later** (`git push origin TAG`). A tag that arrives in the same push as the first release.yml, or the repo's first branch, can start no workflow run. The fix is `git push origin :refs/tags/TAG && git push origin TAG`. Only move a tag before anything has used it (no release, crates.io or bioconda yet).
- **ssh refused from a cluster:** if `git@github.com:` gives "Permission denied (publickey)", push over https with gh as the credential helper (`gh auth setup-git`).

## 5. Hand over
- Re-run `relcheck`. It should show the release workflow (pinned version and targets) and the CHANGELOG.
- Note the setup in the project's notes: targets and tag style.
- For the first version, follow the `release` skill.

## After a tag push
- **"No artifacts found", or a transient download error in one job:** run `gh run rerun RUN_ID --failed`.
- **The macOS arm job cancelled while waiting for a runner:** re-run it. If it never gets one, drop `aarch64-apple-darwin` and point Apple-silicon users to `cargo install`.
- **A failed build:** fix it, commit, and move the tag only if nothing has used it yet.
