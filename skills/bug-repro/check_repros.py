#!/usr/bin/env python3
"""check_repros.py FILE --path DIR [--only ID,ID] [--timeout S] [--keep]: rerun the repros in a
reproductions or issue-drafts file, and compare each with the output written under it.

FILE is Markdown in the bug-repro skill's format: each `## ` section is one bug; in it, every
```bash (or ```sh) block is a repro and the fenced block right after it (```, ```text, ```console)
is the output it printed. ```python blocks earlier in the section run first, in the same folder
(seeded input generators). Each repro runs as `bash repro.sh` in a fresh temporary folder, with
TMPDIR inside it and every --path DIR first on PATH, and its stdout and stderr merged as a terminal
shows them. Before comparing, the temporary folder's path is written `$d` (as `d=$(mktemp -d)`
blocks print it), process ids in crash lines become PID, and trailing spaces and blank lines at the
end are ignored.

--prelude FILE is bash run before each repro, in the same shell: e.g. functions that stand in for
`curl` or `git clone` so repros that fetch test data run offline.

In a section, `<!-- check: skip REASON -->` skips it (huge inputs, network), and
`<!-- check: varies -->` runs it but doesn't fail on a difference (races). Exit 1 if any differ.
"""
import argparse, difflib, os, re, shutil, subprocess, sys, tempfile

FENCE = re.compile(r"^```([\w-]*)[^\n]*\n(.*?)^```\s*$", re.M | re.S)
OUTPUT_LANGS = {"", "text", "console", "output", "txt"}
RUN_LANGS = {"bash", "sh", "shell"}
ID = re.compile(r"\b([A-Z][A-Z0-9]{0,7}-\d+[a-z]?)\b")


def norm(s, tmp):
    s = s.replace(os.path.realpath(tmp), tmp)
    s = re.sub(re.escape(tmp) + r"/tmp/tmp\.\w+", "$d", s)  # mktemp -d under our TMPDIR
    s = re.sub(re.escape(tmp) + r"/(run|tmp)\b", "$d", s)
    crash = r"(Segmentation fault|Aborted|Killed|Bus error|Floating point exception|Illegal instruction)"
    out = []
    for l in s.split("\n"):
        if re.search(r"line \d+: +\d+ +" + crash, l):  # bash pads the PID and the signal name
            l = re.sub(r"(line \d+:) +\d+ +" + crash + r"( \(core dumped\))? *", r"\1 PID \2\3 ", l)
            l = re.sub(r" {2,}", " ", l)
        out.append(l)
    out = [l.rstrip() for l in out]
    while out and not out[-1]:
        out.pop()
    return out


def sections(text):
    parts = re.split(r"^## +(.+)$", text, flags=re.M)
    for head, body in zip(parts[1::2], parts[2::2]):
        m = ID.search(head) or re.match(r"(\d+)\.", head)
        yield (m.group(1) if m else head.strip()[:40]), head.strip(), body


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--path", action="append", default=[], help="put DIR first on PATH (repeatable)")
    ap.add_argument("--only", help="comma-separated section ids (FK-01, or 3 for '## 3.')")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--keep", action="store_true", help="keep the temporary folders")
    ap.add_argument("--prelude", help="bash to run before each repro, in the same shell")
    a = ap.parse_args()
    want = set(a.only.split(",")) if a.only else None
    text = open(a.file).read()
    path = os.pathsep.join([os.path.abspath(p) for p in a.path] + [os.environ.get("PATH", "")])
    n_same = n_diff = n_skip = n_varies = n_none = 0
    for sid, head, body in sections(text):
        if want and sid not in want:
            continue
        if not any(m.group(1).lower() in RUN_LANGS for m in FENCE.finditer(body)):
            n_none += 1
            if want:
                print(f"{sid}: no repro block in this section")
            continue
        if want and sid not in want:
            continue
        if "<!-- check: skip" in body:
            n_skip += 1
            print(f"{sid}: skipped ({re.search(r'<!-- check: skip ?(.*?)-->', body).group(1).strip() or 'marked'})")
            continue
        varies = "<!-- check: varies" in body
        blocks = [(m.group(1).lower(), m.group(2)) for m in FENCE.finditer(body)]
        setup, k = [], 0
        for i, (lang, code) in enumerate(blocks):
            if lang == "python":
                setup.append(code)
                continue
            if lang not in RUN_LANGS:
                continue
            k += 1
            if i + 1 >= len(blocks) or blocks[i + 1][0] not in OUTPUT_LANGS:
                print(f"{sid} block {k}: no output block after it; not checked")
                continue
            tmp = tempfile.mkdtemp(prefix="repro.")
            run, tdir = os.path.join(tmp, "run"), os.path.join(tmp, "tmp")
            os.makedirs(run); os.makedirs(tdir)
            env = {**os.environ, "PATH": path, "TMPDIR": tdir}
            try:
                for j, py in enumerate(setup):
                    open(os.path.join(run, f"setup{j}.py"), "w").write(py)
                    subprocess.run([sys.executable, f"setup{j}.py"], cwd=run, env=env, timeout=a.timeout,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                open(os.path.join(run, "repro.sh"), "w").write((open(a.prelude).read() + "\n" if a.prelude else "") + code)
                r = subprocess.run(["bash", "repro.sh"], cwd=run, env=env, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, errors="replace", timeout=a.timeout)
                got = norm(r.stdout, tmp)
            except subprocess.TimeoutExpired:
                got = [f"(timed out after {a.timeout} s)"]
            finally:
                if not a.keep:
                    shutil.rmtree(tmp, ignore_errors=True)
            want_out = norm(blocks[i + 1][1], tmp)
            label = f"{sid}" + (f" block {k}" if sum(1 for l, _ in blocks if l in RUN_LANGS) > 1 else "")
            if got == want_out:
                n_same += 1
                print(f"{label}: same ({len(want_out)} lines)")
            else:
                if varies:
                    n_varies += 1
                    print(f"{label}: differs, marked 'varies'")
                else:
                    n_diff += 1
                    print(f"{label}: DIFFERS")
                for l in difflib.unified_diff(want_out, got, "written", "now", lineterm="", n=1):
                    print("    " + l)
            if a.keep:
                print(f"    kept: {tmp}")
    print(f"\n{n_same} same, {n_diff} differ, {n_varies} vary (allowed), {n_skip} skipped, "
          f"{n_none} section(s) without a repro")
    return 1 if n_diff else 0


if __name__ == "__main__":
    sys.exit(main())
