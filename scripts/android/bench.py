#!/usr/bin/env python3
"""Compare two native static BusyBox builds. No root, network or special devices."""
import argparse
import hashlib
import os
from pathlib import Path
import random
from statistics import median
import subprocess as sp
import tempfile
from time import perf_counter_ns


def invoke(path, args, source=None, stdout=sp.PIPE):
    # Both releases must see the same argv[0] and input file names.
    return sp.run(["busybox", *args], executable=path, stdin=source, stdout=stdout,
                  stderr=sp.PIPE, timeout=30)


def check(paths, args, source=None, help_text=False, allow_error=False):
    results = []
    for path in paths:
        if source:
            source.seek(0)
        proc = invoke(path, args, source)
        output = proc.stdout
        if help_text and output.startswith(b"BusyBox v"):
            output = output.partition(b"\n")[2]
        results.append((proc.returncode, hashlib.sha256(output).digest(), proc.stderr))
    if results[0] != results[1]:
        raise ValueError(f"Results differ for {args}: {results}")
    if results[0][0] < 0 or (not help_text and not allow_error and results[0][0]):
        raise ValueError(f"Command failed: {args}, {results[0]}")


def compare(paths):
    for mode in ("--list", "--list-full"):
        check(paths, [mode])
    names = invoke(paths[0], ["--list"]).stdout.decode().splitlines()
    for name in names:
        check(paths, ["--help", name], help_text=True)
    print(f"Verified both lists and help for {len(names)} commands")
    rng = random.Random(102)
    with tempfile.TemporaryFile() as data:
        data.write(b"\n\0\r\t\nA\0B\n" + "Юникод\n".encode())
        for n in (1, 126, 127, 128, 129, 255, 256, 257, 4095, 4096, 4097, 16383, 16384, 16385, 65536):
            data.write(b"x" * n + b"\n")
        data.write(rng.randbytes(150000) + b"\nlast record")
        for i in range(1, 32):
            check(paths, ["wc", "-" + "".join(c for j, c in enumerate("lcmwL") if i & 1 << j)], data)
        for arg in ("1-", "2-5,4-8,1-2,1,2,1-", "2,1,5-6,10,7,10", "4-9,2,7-10,15-"):
            for opt in ([], ["-D"]):
                check(paths, ["cut", *opt, "-b", arg, "-O", "::"], data)
        for args in [["sort", "-z"], ["sort"], ["cut", "-d", "x", "-f1,3"],
                     ["sed", "s/xxx/123/"], ["wc", "-lc", "-", "-"]]:
            check(paths, args, data)
        for args in (["awk", "{print length($0)}"], ["awk", "-v", "RS=x", "{print length($0)}"],
                     ["sed", r"s/\(xxx\)/\1&\1/g"], ["sed", r"s/x*/y/g"],
                     ["sed", "s/x/y/2"], ["sort", "-u"], ["sort", "-s", "-k1"]):
            check(paths, args, data)
        for opts in (["-dc", "a-z"], ["-d", "x"], ["-s", "x"], ["-ds", "a-z", "0-9"],
                     ["-cs", "a-z", "X"], [r"\000-\377", "abc"], ["a-z", "A-Z"]):
            check(paths, ["tr", *opts], data)
        for applet in ("base64", "base32"):
            for col in (0, 1, 3, 76, 640, 768, 9999):
                check(paths, [applet, "-w", str(col)], data)
        for cmd in (["head", "-n", "64"], ["head", "-q", "-n", "64", "-", "-"],
                    ["head", "-c", "16385"], ["tail", "-n", "64"], ["tail", "-n", "0"],
                    ["tee"], ["unix2dos"], ["dos2unix"], ["grep", "-aFc", "x"]):
            check(paths, cmd, data)
        for args in (["fold", "-w", "24"], ["fold", "-bs", "-w", "8"], ["fold", "-w", "1"],
                     ["uniq", "-c"], ["uniq", "-if", "1"], ["uniq", "-w", "0"],
                     ["uniq", "-dz"], ["uniq", "-us", "2"], ["paste", "-s"],
                     ["paste", "-sd", r":\0\n", "-", "-"]):
            check(paths, args, data)
        for size in (479, 480, 481, 15359, 15360, 15361):
            data.seek(0)
            data.truncate()
            data.write(rng.randbytes(size))
            for name in ("base32", "base64"):
                check(paths, [name, "-w", "7"], data)
                data.seek(0)
                encoded = invoke(paths[0], [name], data).stdout
                with tempfile.TemporaryFile() as src:
                    src.write(encoded)
                    check(paths, [name, "-d"], src)
                    src.seek(0)
                    src.truncate()
                    src.write(b"  !!" + encoded[:-4])
                    check(paths, [name, "-d"], src, allow_error=True)
    with tempfile.TemporaryDirectory() as folder:
        a, b = (Path(folder) / name for name in ("a", "b"))
        a.write_bytes(b"a\0\n" * 8000)
        for pos in (0, 16383, 16384, 16385, 23999, 24000):
            buf = a.read_bytes()
            b.write_bytes(buf[:pos] + b"!" + buf[pos+1:])
            for opts in ([], ["-l"], ["-s"]):
                check(paths, ["cmp", *opts, str(a), str(b)], allow_error=True)
    print("Verified empty, NUL-separated, long, binary and unterminated records")


def bench(paths, rounds):
    # Interleave old and new runs. Warm up the file cache, compare output
    # first and send the timed output to /dev/null on both builds.
    cases = [
        (["true"], 0, 80), (["--list"], 0, 20), (["--help", "xz"], 0, 5),
        (["wc", "-c"], 16, 1), (["wc", "-l"], 16, 1), (["wc"], 8, 1),
        (["cat"], 16, 20), (["tr", "a-z", "A-Z"], 4, 1),
        (["cut", "-b", "2-12,16-57"], 4, 1), (["cut", "-f2"], 4, 1),
        (["sort"], 2, 1), (["sed", "-n", "/pattern/p"], 2, 1),
        (["sed", r"s/\(.*\) pattern/\1=/"], 1, 1),
        (["grep", "-Fc", "pattern"], 4, 1),
        (["awk", "{s+=length($0)} END {print s}"], 2, 1),
        (["md5sum"], 8, 1), (["sha1sum"], 8, 1), (["sha256sum"], 8, 1),
        (["base64"], 4, 1), (["gzip", "-c"], 4, 1), (["bzip2", "-c"], 1, 1),
        (["toybox", "sha224sum"], 4, 1), (["fmt", "-w", "65"], 1, 1),
    ]
    block = b"".join(f"{(i * 3011) % 4096:04d}\t".encode() + b"the quick brown pattern jumps over 42 lazy dogs\tA0123456789\n"
                     for i in range(4096))
    with tempfile.TemporaryFile() as data, open(os.devnull, "wb") as sink:
        data.write(block * (1 + (16 << 20) // len(block)))
        for args, mib, repeat in cases:
            with tempfile.TemporaryFile() as source:
                data.seek(0)
                source.write(data.read(mib << 20))
                check(paths, args, source, help_text=args[0] == "--help")
                times = [[], []]
                for i in range(rounds):
                    for j in (i % 2, 1 - i % 2):
                        start = perf_counter_ns()
                        for _ in range(repeat):
                            source.seek(0)
                            sp.run(["busybox", *args], executable=paths[j], stdin=source,
                                   stdout=sink, check=True)
                        times[j].append((perf_counter_ns() - start) / repeat / 1000000)
                old, new = map(median, times)
                print(f"{' '.join(args):36} {old:8.3f} -> {new:8.3f} ms  {old / new:.2f}x", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--rounds", type=int, default=11)
    opts = parser.parse_args()
    if opts.rounds < 0:
        parser.error("--rounds must be non-negative")
    os.environ["LC_ALL"] = "C"
    pair = [opts.previous.resolve(), opts.current.resolve()]
    compare(pair)
    if opts.rounds:
        bench(pair, opts.rounds)
