---
name: hub
description: Keep the project hub (~/hub, or $HUB_DIR) current and pass findings between projects. Use when finishing a meaningful piece of work in any project (results, a release, a decision, a new blocker), when a session-start [hub] message lists notes waiting for this project, when something you found matters to another project, or when the user asks what their projects are doing, for updates, or for overlap between projects.
---

# The project hub

The hub is a local git repo (`~/hub`, or `$HUB_DIR`) with one status file per project (`projects/<name>.md`) and notes passed between projects (`notes/<name>.md`). The user reads it with `hub` (the digest). Every Claude session working in a project keeps that project's file true. The `hub` command (farm-tools) does the mechanics; `hub -h` lists its commands.

At session start a hook prints a `[hub]` line naming this project and its file, plus any notes waiting for it. Later in the session, a `[hub]` line before a prompt means new notes have arrived for this project; treat them as below. `hub here` gives the name too. "This project" is the one the session started in, even after the shell has cd'd elsewhere.

If there is no hub yet and the user wants one, `hub init` creates it. Setup is in "Setting it up" below.

## Reading
- **Context:** read this project's file (`hub show`) when you need its context. Read other projects' files only when the task touches them. Don't read the whole hub.
- **When the user asks about their projects** ("what's everything doing", "any updates", "where are we on X"), use `hub` for the digest and `hub changes 7` for the week. Answer from these rather than opening every repo.

## GitHub issues (if the hub has a GitHub copy)
If the hub repo has a GitHub remote, the user may track work there as issues. An issue belongs to a project through its label (`hub` creates one per project, named after it) or a title starting `NAME:` or `[NAME]`. `hub show` lists this project's open issues, and `hub issues` lists them all. They come from a cache the hooks refresh, so they work inside a sandbox too. When the user mentions an issue, read it with `gh issue view N -R OWNER/REPO` (the hub's origin). Treat issues as context, not as tasks to start, and comment on or close one only when the user asks.

## Updating this project's file
Update it when something meaningful changed:
- a result with numbers;
- a step finished;
- a release;
- a decision the user made;
- a new blocker, or one cleared;
- a change of plan.

Don't update it for routine edits, and don't update it more than once for the same change.

1. `hub path` gives the file. If there's none, run `hub new` and fill in every section.
2. Edit the sections; don't append a diary. **Now** is where things stand today, so replace stale lines rather than adding below them. git keeps the history.
3. Keep it under about 40 lines. `hub save` warns when a file is over 45: if it does, tighten the file in the same turn (replace stale lines, move detail into the repo's own docs) and save again.
   - Exact numbers and paths only when they come from outputs you've seen.
   - No job lists or git status; those go stale within the hour.
   - Plain, factual wording.
   - Never put manuscript text or anything confidential here.
4. **Blocked on** says who or what is being waited for: the user, a job, data, or another project. Write "Nothing" if nothing is.
5. **Useful elsewhere** lists findings, tools, data or pitfalls another project could use, naming that project.
6. `hub save NAME "what changed"` commits the file and sets `updated:`. Only edit your own project's file; other projects get notes.

## Passing something to another project
When you find something another project should know, leave it a note:
- its output format changed;
- a bug that affects it;
- a tool or result it could reuse;
- something it depends on is released or blocked.

`hub note TARGET "what, where (paths/versions), and what they might need to do"`

The note is signed with this session's project. If the work was really for another project (for example, a session started in ~ that worked on a tool's repo), sign it as that project with `hub note --from TOOL TARGET "..."`. To replace an earlier note of yours, delete its line in `notes/TARGET.md` before adding the new one.

Make the note stand on its own, because it will be read by a session with none of your context. Mention notes you left in your reply to the user. Don't message other running sessions directly; notes wait until that project is next opened.

## Acting on notes waiting for this project
When the session-start `[hub]` message lists notes, or `hub notes` shows them:
1. Weigh each one against what the user asked for in this session. Don't start unrequested work. Tell the user about the notes in a line, and act if it fits the task or they agree.
2. Once a note is dealt with (acted on, recorded in **Useful elsewhere** or **Next**, or judged not relevant), delete its line from `notes/<name>.md`.
3. `hub save NAME "handled notes from X"`. git keeps the record of the deleted notes.

## Don'ts
- Don't run `git push` on the hub yourself. If it has a GitHub copy, the session hooks push new commits; `hub push` exists for the user. The hub holds unpublished work: never make its remote public or push it anywhere else. Edit files only in the local hub, never on GitHub.
- Don't edit another project's file. Leave that project a note instead.
- Don't create hub files for one-off directories, such as a scratch dir or a single question in ~.

## Setting it up (once, by the user)
1. `hub init` creates `~/hub` (or `$HUB_DIR`) with `projects/`, `notes/`, a template and a git repo.
2. Add `hub hook` to Claude Code's hooks in `~/.claude/settings.json`, on SessionStart, UserPromptSubmit and Stop (Stop with `"async": true`), each `{"type": "command", "command": "/full/path/to/hub hook", "timeout": 10}`.
3. Optional GitHub copy: create a **private** repo, then `git -C ~/hub remote add origin URL`. The hooks push to it in the background (they run outside Claude's sandbox, so they can reach GitHub), and `hub` shows open issues and warns if a push failed.
