---
name: release
description: Release a tool (Rust crate or Python package) to crates.io, GitHub releases with binaries, and bioconda. Use when asked to release, publish, tag, cut a version, bump a version, put something on crates.io or bioconda, or "what's needed to release X". Runs relcheck first and follows its plan, confirming before every step that publishes.
---

# Release a tool

Releases go in a fixed order:
1. **The git tag.** The GitHub release workflow runs on it, and bioconda's source is the tag's tarball.
2. **crates.io.**
3. **bioconda.**

`relcheck` (farm-tools; `-h` for help) works out where the repo stands and prints the exact commands. This skill is how to carry them out safely. If the repo has no release workflow or no CHANGELOG yet, follow the `release-setup` skill first.

## 1. Find out where things stand

- Run `relcheck` in the repo, or `relcheck -V NEW` when a new version is named.
- If no version is named, look at the changes since the last tag (`git log --oneline LAST..`) and propose one: a patch for fixes, a minor version for new features or changed output. Ask before using it.
- **Release names:** if the project names its releases (some groups use, say, a random plant genus), follow that convention. Put the name in brackets after the version.
- **Family crates:** if `cratefam` (farm-tools) is set up, relcheck's "family crates" section (or `cratefam stale --dir .`) lists dependencies on sibling crates that are behind their newest release. Release binaries are built from Cargo.lock, so bring them up to date while preparing the version: `cargo update -p X`, or for a new minor version a Cargo.toml edit plus a build and test. When several sibling crates go out together, `cratefam order A B` gives the order: dependencies first, each on crates.io before the next is prepared.

Show the user the blockers and the plan in a few lines. Fix the blockers that are code or metadata yourself, such as a missing `version =` on a path dependency, a missing `description`, or a missing licence file. Ask first about blockers that are decisions:
- **A bioconda name clash** (the name may already belong to a different tool). Suggest names and check each with `relcheck --only bioconda -n NAME`.
- **A crates.io name owned by someone else.**
- **Moving cargo-dist to the installed version** (`dist init --yes`).

## 2. Prepare the version (local; no confirmation needed)

- **Bump the version.** Change it in Cargo.toml or pyproject.toml, then run `cargo update -p NAME` so Cargo.lock follows. Bump any other copies too: CITATION.cff, the README, the repo's own `recipe/meta.yaml`.
- **Write the CHANGELOG entry** from the commits since the last tag, plain and factual. Keep the version first in the heading (`## 0.3.6`, or `## 0.3.6 (Name)`), so relcheck and cargo-dist's changelog parser find it.
- **Build and test as an LSF job, not on a login node.** For example, `bq -m 8G -n 4 -t 1h -- 'cargo build --release && cargo test'`, then `bdone`. For Python, `python -m build` plus the tests.
- **Check the new code is really in the binary:** grep the release binary or run `--version`. Stale binaries are a classic trap.
- **Commit with a clear message.** Don't tag yet.

## 3. Outward steps: confirm each one first

These are public and hard to undo. Get a yes for each step, even if earlier steps were approved. If `git push` fails, for example because ssh from the cluster is refused, give the user the exact commands to run from their own machine rather than working around it.

1. **Tag and push.** Run `git tag vX.Y.Z`, matching the repo's tag style (relcheck says which).
   - **Push the branch and the tag separately:** `git push origin main`, then `git push origin vX.Y.Z`. A tag that arrives in the same push as the first release.yml, or as a repo's first branch, may start no workflow run.
   - **cargo-dist:** the tag push starts the Release workflow. Watch it with `gh run watch -R OWNER/REPO`. If a job fails with "No artifacts found", or a transient download error, re-run it with `gh run rerun ID --failed`.
   - **Workflows triggered by a release being created, and Python packages:** run `gh release create TAG --verify-tag --generate-notes`. Without `--verify-tag`, gh will happily create the tag itself on whatever the remote branch is.
   - **Release title:** cargo-dist takes it from the CHANGELOG heading. A heading with a date or `[X.Y.Z]` carries that into the title; fix it with `gh release edit TAG --title "..."` after the workflow finishes.
   - **Finally:** re-run `relcheck` and check that the release has its files attached.
2. **crates.io:** always publish from a clean clone of the tag, never from the working tree, because builds and sandboxes leave stray files that would get packaged.
   - Use relcheck's commands: clone into a temporary directory, `cargo publish --dry-run`, then `cargo publish`.
   - In a workspace, publish the dependencies first, in the order relcheck lists them.
   - `cargo login` is the user's job: never handle the token.
3. **bioconda:**
   - **Existing recipe:** the bioconda bot usually opens a version-bump PR within a day of the GitHub release. Check https://github.com/bioconda/bioconda-recipes/pulls?q=NAME before saying a PR is needed.
   - **New recipe:** draft it with `relcheck -w DIR`, or from the repo's own `recipe/meta.yaml`.
     - Fill in the sha256 relcheck printed.
     - Check that the run dependencies include the external tools the package calls, not just its imports.
     - The recipe goes in the user's fork of bioconda-recipes (set `BIOCONDA_RECIPES` to it), on a branch off `upstream/master`.
     - Opening the PR is outward-facing, so confirm first.
   - **Stale PRs:** mention any that relcheck flags so the user can close them.

## 4. Wrap up

Re-run `relcheck` and report what's live where, with links. If it says something is missing, report that rather than "done". Record the version, the date and anything pending (e.g. a bioconda PR awaiting review) in the project's notes.

**Tell the crates that use it.** With `cratefam` and a project hub (`hub`), once the version is on crates.io, `cratefam notes NAME VERSION` prints a `hub note` command for each sibling crate that uses this one and isn't on the new version yet, with the fix for each. Run them (hub notes are local) and mention them to the user. Each project's next session sees its note at start-up.

## Lessons
- **bioconda licences:** check the licence of bundled data as well as the code, and list every licence file in `license_file`.
- **Name clashes:** relcheck detects a clash by checking that bioconda's recipe points at this repo. Trust that over the name alone.
- **gh** may not be on PATH on shared clusters; find it before assuming it is missing.
