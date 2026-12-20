#!/usr/bin/env python3
"""Compare Android BusyBox builds using identical workloads on the same CPU."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import subprocess as sp
import tempfile
from time import perf_counter_ns
import zipfile

ABIS = {
    "arm7": ("busybox7", "qemu-arm", {"armv7l", "armv8l", "aarch64"}),
    "arm8": ("busybox8", "qemu-aarch64", {"aarch64"}),
    "x86": ("busybox86", "qemu-i386", {"i386", "i686", "x86_64"}),
    "x86_64": ("busybox64", "qemu-x86_64", {"x86_64"}),
}
ARCHIVES = {
    "1.39.0.3": "ab2eb49c0eef68fdad98fe45a9c3580e668597f0476eebf24550d64e5ceb4cae",
    "1.39.0.4": "623e83e9e33b5c52cc0dd06b556960fecce254fa7edd0a7b56650de00593a48d",
}
ROUNDS = 16


def fixtures():
    text = b"head\ttext pattern abcd 1234567890 0123456789\tcolumns end\n" * 32768
    for name, data in (("text", text), ("copy", text), ("many", text * 6),
                       ("dos", text.replace(b"\n", b"\r\n")), ("empty", b""),
                       ("b64", base64.encodebytes(text)), ("b32", base64.b32encode(text) + b"\n")):
        Path(name).write_bytes(data)
    Path("bigdir").mkdir()
    for i in range(4096):
        path = Path(f"bigdir/file-{i:05d}")
        path.touch()
        os.utime(path, (1700000000, 1700000000))


def cases():
    for src, commands in (
        ("empty", ("ls -1 bigdir", "ls -la bigdir", "ls -ln bigdir", "top -b -n 1",
                   "top -b -d 0 -n 10", "cmp text copy", "paste text copy")),
        ("many", ("base64", "base64 -w 0", "tail -n 20", "tail -n 10000")),
        ("b64", ("base64 -d",)), ("b32", ("base32 -d",)), ("dos", ("dos2unix",)),
        ("text", ("base32", "head -n 30000", "paste -s -", "tee", "rev", "fold -w 24",
                  "unix2dos", "uniq -c", "cut -f2", "cut -b 2-12,16-48", "grep -Fc pattern",
                  "grep -F pattern", "fgrep -c pattern", "egrep -c pattern|abcd",
                  "tr a-z A-Z", "tr -d 0-9", "tr -s 0-9", "sed s/abcd/xy/",
                  "awk {s+=length($0)}END{print(s)}", "wc -l", "sort -u", "tac")),
    ):
        for command in commands:
            yield src, command.split()
    for shell in ("ash", "hush", "sh", "bash"):
        yield "empty", [shell, "-c", "i=0; while [ $i -lt 2500 ]; do i=$((i+1)); done; echo $i"]


UPSTREAM = "2f228591fce684273a0210f85a24394e22447f77"


def extract(archives, binary, upstream):
    paths = []
    for version, archive in zip(ARCHIVES, archives):
        if upstream and not paths:
            if b"BusyBox v1.39.0.git" not in archive.read_bytes():
                raise ValueError("Expected the upstream BusyBox 1.39 development binary")
            if archive.name != "busybox" or not os.access(archive, os.X_OK):
                raise ValueError("Use the executable named busybox from build-upstream.sh")
            paths.append(str(archive))
            continue
        if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVES[version]:
            raise ValueError(f"Expected official benchmark input {version}")
        dest = Path(version, "busybox")
        dest.parent.mkdir()
        with zipfile.ZipFile(archive) as z:
            dest.write_bytes(z.read("system/xbin/" + binary))
        dest.chmod(0o700)
        paths.append(str(dest.resolve()))
    return paths


def launcher(abi, path, emulate):
    _, emulator, hosts = ABIS[abi]
    if not emulate and platform.machine() in hosts:
        # Detect automatic binfmt emulation as well as missing 32-bit support.
        try:
            with sp.Popen([path, "sleep", "1"]) as probe:
                try:
                    native = os.path.samefile(f"/proc/{probe.pid}/exe", path)
                finally:
                    probe.terminate()
            if native:
                return [], "native"
        except OSError:
            pass
    exe = shutil.which(emulator)
    if not exe:
        raise SystemExit(f"Install qemu-user for {abi}")
    return [exe, "-0", "busybox"], sp.check_output([exe, "--version"], text=True).splitlines()[0]


def cpu_us():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((r.ru_utime + r.ru_stime) * 1e6)


def sample(commands, args, src):
    env = {"LC_ALL": "C", "TZ": "UTC", "PATH": "/usr/bin:/bin", "TERM": "dumb"}
    with open(src, "rb") as stream:
        def run(cmd, output):
            stream.seek(0)
            cpu = cpu_us()
            start = perf_counter_ns()
            result = sp.run(cmd, stdin=stream, stdout=output, stderr=sp.PIPE, env=env, check=True)
            elapsed = (perf_counter_ns() - start + 500) // 1000
            return result, [elapsed, cpu_us() - cpu]

        # A warm-up also checks correctness before redirecting timed output.
        a, b = [run(cmd, sp.PIPE)[0] for cmd in commands]
        if args[0] == "top":
            for proc in (a, b):
                if any(k not in proc.stdout for k in (b"CPU:", b"Mem:", b"PID", b"COMMAND")):
                    raise ValueError("Missing top fields")
            digest = "dynamic"
        else:
            if a.stdout != b.stdout or a.stderr != b.stderr:
                raise ValueError(f"Output mismatch for {args}")
            digest = hashlib.sha256(a.stdout).hexdigest()
        pairs = []
        for n in range(ROUNDS):
            order = (1, 0) if n % 2 else (0, 1)
            pair = [None, None]
            for index in order:
                pair[index] = run(commands[index], sp.DEVNULL)[1]
            pairs.append(pair[0] + pair[1])
    return dict(args=args, stdin=src, stdout=digest, pairs=pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("abi", choices=ABIS)
    parser.add_argument("archives", nargs=2, type=Path)
    parser.add_argument("--emulate", action="store_true")
    parser.add_argument("--upstream", action="store_true",
                        help="first input is upstream busybox, second is the 1.39.0.4 ZIP")
    opts = parser.parse_args()
    if os.geteuid() == 0:
        parser.error("Run as an ordinary user")
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    archives = [p.resolve() for p in opts.archives]
    original = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        try:
            paths = extract(archives, ABIS[opts.abi][0], opts.upstream)
            prefix, mode = launcher(opts.abi, paths[0], opts.emulate)
            meta = dict(abi=opts.abi, mode=mode, host=platform.machine(), kernel=platform.release(),
                        cpu=cpu, archives=ARCHIVES, rounds=ROUNDS,
                        binaries=[hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in paths])
            if opts.upstream:
                meta["upstream"] = UPSTREAM
                meta["archives"] = {"1.39.0.4": ARCHIVES["1.39.0.4"]}
            print(json.dumps(meta), flush=True)
            fixtures()
            for src, args in cases():
                commands = [prefix + [path] + args for path in paths]
                print(json.dumps(sample(commands, args, src), separators=(",", ":")), flush=True)
        finally:
            os.chdir(original)


if __name__ == "__main__":
    main()
