#!/usr/bin/env python3
"""Export the committed Android changes and replay them in an isolated Git index."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCES = ("--", ".", ":(exclude)patches")


def git(*args, data=None, env=None):
    return subprocess.run(["git", *args], cwd=ROOT, env=env, input=data,
                          stdout=subprocess.PIPE, check=True).stdout


def check(condition, message):
    if not condition:
        raise SystemExit(message)


def topics():
    entries = {}
    seen = set()
    for line in (HERE / "topics").read_text(encoding="utf-8").splitlines():
        name, *paths = line.split()
        check(re.fullmatch(r"[0-9]{4}-[a-z0-9-]+\.patch", name) and name not in entries,
              f"Invalid or duplicate patch name {name}")
        check(paths and len(set(paths)) == len(paths) and seen.isdisjoint(paths),
              f"Missing or repeated path in {name}")
        entries[name] = paths
        seen.update(paths)
    return entries, seen


def split_diff(data):
    parts = {}
    for part in re.split(rb"(?m)(?=^diff --git )", data):
        if not part:
            continue
        header = part.partition(b"\n")[0]
        match = re.fullmatch(rb"diff --git a/(\S+) b/\1", header)
        check(match, f"Unexpected diff header {header!r}")
        key = match[1].decode()
        check(key not in parts, f"Duplicate diff for {key}")
        parts[key] = part
    return parts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--write", action="store_true", help="regenerate from HEAD")
    actions.add_argument("--check", action="store_true", help="verify the checked-out patches")
    args = parser.parse_args()
    base = (HERE / "base-commit").read_text(encoding="ascii").strip()
    check(re.fullmatch("[0-9a-f]{40}", base), "Invalid upstream commit")
    git("merge-base", "--is-ancestor", base, "HEAD")
    entries, paths = topics()
    changed = set(git("diff", "--name-only", "--no-renames", base, "HEAD",
                      *SOURCES).decode().splitlines())
    check(changed == paths, f"Update patches/topics for {sorted(changed ^ paths)}")
    series = "".join(name + "\n" for name in entries).encode()
    if args.write:
        changes = split_diff(git("diff", "--binary", "--full-index", "--no-color",
                                 "--no-renames", "--no-ext-diff", "--no-textconv",
                                 "--src-prefix=a/", "--dst-prefix=b/", base, "HEAD", *SOURCES))
        for name, files in entries.items():
            (HERE / name).write_bytes(b"".join(changes[f] for f in files))
        (HERE / "series").write_bytes(series)
    check((HERE / "series").read_bytes() == series, "Unexpected patch order")
    check({p.name for p in HERE.glob("*.patch")} == entries.keys(), "Missing or extra patch")
    patches = []
    for name, files in entries.items():
        data = (HERE / name).read_bytes()
        check(list(split_diff(data)) == files, f"Unexpected files in {name}")
        patches.append(data)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git("read-tree", base, env=env)
        git("apply", "--cached", "--whitespace=nowarn", "-", data=b"".join(patches), env=env)
        git("diff", "--cached", "--exit-code", "--quiet", "HEAD", *SOURCES, env=env)
    print(f"Replayed {len(entries)} patches over {base[:12]}. All {len(paths)} paths match HEAD.")


if __name__ == "__main__":
    main()
