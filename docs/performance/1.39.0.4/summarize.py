#!/usr/bin/env python3
"""Regenerate and check the published tables from the individual timing pairs."""
import argparse
import json
from pathlib import Path
import re
from statistics import median

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ABIS = {"arm7": "ARMv7", "arm8": "ARM64", "x86": "x86", "x86_64": "x86-64"}
ROUNDS = 16
TITLE = "1.39.0.3 vs 1.39.0.4"


def read_results(abi):
    path = HERE / (abi + ".jsonl")
    meta, *rows = map(json.loads, path.read_text(encoding="utf-8").splitlines())
    if (meta["abi"] != abi or meta["rounds"] != ROUNDS or meta["mode"] != "native"
            or list(meta["archives"]) != ["1.39.0.3", "1.39.0.4"] or len(rows) != 40):
        raise ValueError(f"Unexpected sample set in {path}")
    for row in rows:
        pairs = row["pairs"]
        if len(pairs) != ROUNDS or any(len(p) != 4 or any(
                type(n) is not int or n <= 0 for n in p) for p in pairs):
            raise ValueError(f"Bad timing pairs in {path}")
        if row["args"][0] == "top":
            if row["stdout"] != "dynamic":
                raise ValueError("Unexpected top output marker")
        elif not re.fullmatch("[a-f0-9]{64}", row["stdout"]):
            raise ValueError(f"Invalid output digest in {path}")
    return meta, rows


def stats(row, cpu=False):
    before, after = int(cpu), int(cpu) + 2
    old = median(p[before] for p in row["pairs"])
    new = median(p[after] for p in row["pairs"])
    wins = sum(p[before] > p[after] for p in row["pairs"])
    return old, new, old / new, wins


def label(row):
    args = row["args"]
    if args[0] in ("ash", "hush", "sh", "bash"):
        return args[0] + " -c LOOP"
    name = " ".join(args)
    if row["stdin"] != "empty":
        name += " < " + row["stdin"]
    return name


def render(sets):
    ref, cases = sets["arm7"]
    names = list(map(label, cases))
    if len(set(names)) != len(names):
        raise ValueError("Duplicate case")
    for meta, rows in sets.values():
        if meta["archives"] != ref["archives"] or any(
                (r["args"], r["stdin"]) != (s["args"], s["stdin"]) for r, s in zip(cases, rows)):
            raise ValueError("Cannot compare different modules or workloads")

    lines = [f"## Wall time ratios for {TITLE}", "",
             "Command | " + " | ".join(ABIS.values()), "---|---:|---:|---:|---:"]
    quick = ["   Command                  ARMv7    ARM64      x86   x86-64"]
    featured = {"ls -1 bigdir", "ls -la bigdir", "top -b -n 1", "base64 < many",
                "base64 -d < b64", "tail -n 20 < many", "head -n 30000 < text",
                "cmp text copy", "tr a-z A-Z < text"}
    for i, name in enumerate(names):
        ratios = [stats(rows[i])[2] for _, rows in sets.values()]
        if name in featured:
            quick.append(f"   {name:<21}" + "".join(f"{r:8.2f}x" for r in ratios))
        lines.append("`" + name.replace("|", r"\|") + "` | " + " | ".join(f"{r:.2f}×" for r in ratios))
    if len(quick) != len(featured) + 1:
        raise ValueError("Missing README case")

    for abi, (_, rows) in sets.items():
        lines.extend(["", "## " + ABIS[abi], "",
                      f"[Raw measurements]({abi}.jsonl) · Median elapsed and CPU times in microseconds. "
                      "Wins count pairs with lower elapsed time in 1.39.0.4.", "",
                      "Command | Old µs | New µs | Speedup | Wins / 16 | Old CPU µs | New CPU µs",
                      "---|---:|---:|---:|---:|---:|---:"])
        for name, row in zip(names, rows):
            old, new, ratio, wins = stats(row)
            a, b, _, _ = stats(row, cpu=True)
            lines.append("`" + name.replace("|", r"\|") + "`"
                         + f" | {old:.1f} | {new:.1f} | {ratio:.2f}× | {wins} | {a:.1f} | {b:.1f}")
    return "\n".join(lines) + "\n", "\n".join(quick) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write the generated tables")
    opts = parser.parse_args()
    tables, quick = render({abi: read_results(abi) for abi in ABIS})
    root = ROOT / "README"
    original = root.read_text(encoding="utf-8")
    start = original.index("   Command                  ARMv7")
    end = original.index("\n\n", start) + 1
    targets = {HERE / "results.md": "# Android applet timings\n\n[Method and reproduction](README.md)\n\n" + tables,
               root: original[:start] + quick + original[end:]}
    for path, text in targets.items():
        if opts.write:
            path.write_bytes(text.encode("utf-8"))
        elif path.read_text(encoding="utf-8") != text:
            raise SystemExit(f"Table mismatch in {path}")
    print("Verified 4 ABIs, 40 workloads, 2560 pairs and both tables.")


if __name__ == "__main__":
    main()
