"""compare.py A B [case ...] [--times] [--keep-provenance]

Byte-compare every case dir in A with the same case in B: stdout, stderr, exit and every output
file. The set of files written must match too. Exits 1 on any difference, printing each one with
the byte where it starts. --times also prints a timing and peak-memory table from the <case>.time
files run.sh writes.

Normalise ONLY things that are expected to differ, each named here with the reason. Keep this list
short and specific: a broad regex hides real changes.

mm* provenance (mmio, /software/team301/mmio/docs/CONVENTIONS.md): mm* tools write a record line
into output files, and run.sh's stdout is such a file. It holds the build's version and git commit
(and absolute input paths), so it always differs between builds: PROVENANCE drops those lines and
the mm* tools' own SAM @PG lines. --keep-provenance compares them too. Inside compressed or binary
outputs (.gz, BAM, CRAM) the lines can't be dropped: run those cases with MM_NO_PROVENANCE=1.
"""
import os, re, sys

# (file-name regex, pattern, replacement, why)
NORMALISE = [
    (r"(^|/)stderr$", rb"panicked at [^\n]*?:\d+:\d+:", b"panicked at LOC:", "panic line numbers move with any edit"),
    (r"(^|/)stderr$", rb"thread '([^']*)' \(\d+\)", rb"thread '\1' (TID)", "thread ids"),
    # (r"\.log$", rb"Date: [^\n]*", b"Date: X", "run date in log files"),
    # (r"\.json$", rb'"version": "[^"]*"', b'"version": "X"', "version string, when comparing two releases"),
]
# The tools that write mmio records (PN of their @PG lines); add a tool here when it adopts mmio.
MM_TOOLS = rb"mmft|mmst|mmkt|mmat|mmbt|mmhm|mm-io"
PROVENANCE = [
    (r"", rb"(?m)^(?:#mm |##mm=|@CO\tmm )[^\n]*(?:\n|\Z)", b"",
     "mm* provenance record (#mm table/GFF3 line, ##mm= VCF line, @CO mm SAM line): version and git differ"),
    (r"", rb"(?m)^@PG\t[^\n]*?\tPN:(?:" + MM_TOOLS + rb")(?=[\t\n]|\Z)[^\n]*(?:\n|\Z)", b"",
     "an mm* tool's own SAM @PG line: VN differs between builds"),
]
KEEP_PROVENANCE = "--keep-provenance" in sys.argv
UNORDERED_LINES = {}      # {case: "why"}  stderr/stdout of these cases compared as sorted lines
UNORDERED_FASTA = ()      # file suffixes whose FASTA records are written in nondeterministic order


def norm(case, path, data):
    for fre, pat, rep, _ in NORMALISE + ([] if KEEP_PROVENANCE else PROVENANCE):
        if re.search(fre, path):
            data = re.sub(pat, rep, data)
    if path.endswith(UNORDERED_FASTA):
        recs = data.rstrip(b"\n").split(b"\n>")
        data = b"\n>".join(sorted(r.lstrip(b">") for r in recs)) + b"\n"
    if case in UNORDERED_LINES and os.path.basename(path) in ("stdout", "stderr"):
        data = b"\n".join(sorted(data.split(b"\n")))
    return data


def files(d):
    return {os.path.relpath(os.path.join(r, f), d) for r, _, fs in os.walk(d) for f in fs}


def times(A, B, cases):
    def t(p):
        try:
            e, m = open(p).read().split()[:2]
            return float(e), int(m)
        except (OSError, ValueError):
            return None
    rows = [(c, t(os.path.join(A, c + ".time")), t(os.path.join(B, c + ".time"))) for c in cases]
    rows = [r for r in rows if r[1] and r[2]]
    if not rows:
        return
    print(f"\n{'case':12} {'A s':>8} {'B s':>8} {'B/A':>6} {'A MB':>8} {'B MB':>8}")
    for c, (ea, ma), (eb, mb) in rows:
        print(f"{c:12} {ea:8.2f} {eb:8.2f} {eb / ea if ea else 0:6.2f} {ma / 1024:8.0f} {mb / 1024:8.0f}")
    print(f"{'total':12} {sum(r[1][0] for r in rows):8.2f} {sum(r[2][0] for r in rows):8.2f}")


def main():
    args = [a for a in sys.argv[1:] if a not in ("--times", "--keep-provenance")]
    A, B, only = args[0], args[1], set(args[2:])
    cases = sorted(c for c in os.listdir(A) if os.path.isdir(os.path.join(A, c)) and not c.startswith(".")
                   and (not only or c in only))
    bad = 0
    for case in cases:
        pa, pb = os.path.join(A, case), os.path.join(B, case)
        if not os.path.isdir(pb):
            print(f"{case}: missing in {B}"); bad += 1; continue
        fa, fb = files(pa), files(pb)
        if fa != fb:
            print(f"{case}: files differ: only in A {sorted(fa - fb)}, only in B {sorted(fb - fa)}"); bad += 1
        for f in sorted(fa & fb):
            x = norm(case, f, open(os.path.join(pa, f), "rb").read())
            y = norm(case, f, open(os.path.join(pb, f), "rb").read())
            if x != y:
                bad += 1
                i = next((k for k in range(min(len(x), len(y))) if x[k] != y[k]), min(len(x), len(y)))
                print(f"{case}/{f}: differs at byte {i} (sizes {len(x)} vs {len(y)})\n"
                      f"    A {x[max(0, i - 60):i + 60]!r}\n    B {y[max(0, i - 60):i + 60]!r}")
    print(f"{len(cases)} cases compared, {bad} differences")
    if "--times" in sys.argv:
        times(A, B, cases)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
