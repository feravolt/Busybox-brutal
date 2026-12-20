#!/usr/bin/env python3
"""Compare public Android BusyBox binaries on a native Linux CPU, without root."""
import argparse
import base64
import bz2
import gzip
import hashlib
import json
import lzma
import os
from pathlib import Path
import resource
import signal
from statistics import median
import subprocess as sp
import tarfile
import tempfile
from time import perf_counter_ns
import zipfile


def fixtures(previous):
    line = b"head\ttext pattern abcd 1234567890 0123456789\tcolumns end\n"
    text = line * 32768
    Path("text").write_bytes(text)
    Path("dos").write_bytes(text.replace(b"\n", b"\r\n"))
    Path("bin").write_bytes(bytes(range(256)) * 4096)
    Path("many").write_bytes(text * 6)
    Path("small").write_bytes(text[:65536])
    Path("other").write_bytes(text[:-5] + b"END!\n")
    Path("copy").write_bytes(text)
    Path("dups").write_bytes(b"".join(f"{i:06d}\tword\n".encode() * 3 for i in range(16000)))
    Path("numbers").write_bytes(b"".join(f"{i % 1021:04d}\t".encode() + line for i in range(32768)))
    Path("graph").write_bytes(b"".join(f"{i} {i+1}\n".encode() for i in range(500)))
    Path("math").write_text("17*42+11\n" * 3000)
    Path("lzop").write_bytes(sp.check_output(["busybox", "lzop", "-c", "small"], executable=previous))
    Path("empty").touch()
    Path("bigdir").mkdir()
    for i in range(4096):
        Path(f"bigdir/file-{i:05d}").touch()
    Path("msg").write_text("Subject: benchmark\nContent-type: text/plain\n\nsample\n")
    Path("stamp").touch()
    Path("gz").write_bytes(gzip.compress(text, mtime=0))
    Path("bz").write_bytes(bz2.compress(text))
    Path("xz").write_bytes(lzma.compress(text))
    Path("lz").write_bytes(lzma.compress(text, format=lzma.FORMAT_ALONE))
    Path("b64").write_bytes(base64.encodebytes(text))
    Path("b32").write_bytes(base64.b32encode(text) + b"\n")
    Path("uu").write_bytes(b"begin-base64 644 sample\n" + base64.encodebytes(text) + b"====\n")
    with zipfile.ZipFile("z.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.write("text")
    with tarfile.open("a.tar", "w") as t:
        t.add("text")
    Path("tree").mkdir()
    for i in range(512):
        Path(f"tree/a{i:04d}").write_bytes(line)
    Path("files").write_text("".join(f"tree/a{i:04d}\n" for i in range(512)))
    Path("link1").symlink_to("text")
    Path("login").write_bytes(b"\x01\0\x03\x00\x33\0\0\0".ljust(400, b"\0"))
    Path("edcmd").write_text("1p\nq\n")
    Path("p.diff").write_text("--- tree/a0000\n+++ tree/a0000\n@@ -1 +1 @@\n-" + line.decode() + "+ok\n")
    sp.run(["ar", "rc", "tiny.a", "text"], check=True)
    Path("debian-binary").write_bytes(b"2.0\n")
    Path("data.tar.gz").write_bytes(gzip.compress(Path("a.tar").read_bytes(), mtime=0))
    sp.run(["ar", "rc", "pkg.deb", "debian-binary", "data.tar.gz"], check=True)
    Path("contexts").write_text("/sample u:object_r:system_file:s0\n")


def workloads():
    # Each row is (argv, stdin, expected exit status, only compare status).
    # No shell expansion here. All write paths are in the private temporary tree.
    for command in """
        cat
        rev
        nl
        fold -w 24
        expand
        unexpand -a
        fmt -w 65
        grep -Fc pattern
        fgrep -c pattern
        egrep -c pattern|abcd
        cut -f2
        cut -b 2-12,16-48
        head -n 30000
        tail -n 30000
        tail -c 1234567
        paste -s -
        tee
        tr a-z A-Z
        tr -s 0-9
        tr -d 0-9
        wc -l
        wc -c
        wc
        sed s/pattern/changed/g
        sed -n /pattern/p
        awk {s+=length($0)}END{print(s)}
        tac
        unix2dos
        iconv -f UTF-8 -t UTF-8
        base64
        base32
        uuencode sample
        gzip -c
        more
        less
        uniq -c
        strings
    """.splitlines():
        if command.strip():
            yield command.split(), "text", 0, False
    for name in "cksum crc32 sum md5sum sha1sum sha224sum sha256sum sha384sum sha512sum sha3sum".split():
        yield [name], "many", 0, False
    for source, commands in {
        "numbers": ["sort", "sort -u", "sort -k1,1", "sort -n"],
        "many": ["base64", "base64 -w 0", "base64 -w 64", "tail -n 20", "tail -n 10000"],
        "dups": ["uniq -d", "uniq -c", "uniq -u"],
        "small": ["hexdump -C", "hd", "xxd", "od -tx1", "bzip2 -c", "lzop -c"],
        "lzop": ["lzopcat", "unlzop -c"], "bin": ["strings -n 8", "tr -dc a-z", "wc -cm", "cat -v"],
        "text": ["dd bs=65536", "grep -F pattern", "grep -v absent", "grep -c ^head",
                 "sed s/abcd/xy/", "awk {print($1)}"],
        "dos": ["dos2unix"], "math": ["bc"], "graph": ["tsort"],
        "b64": ["base64 -d"], "b32": ["base32 -d"], "uu": ["uudecode -o -"],
        "gz": ["zcat", "gunzip -c"], "bz": ["bzcat", "bunzip2 -c"],
        "xz": ["xzcat", "unxz -c", "xz -dc"], "lz": ["lzcat", "unlzma -c", "lzma -dc"],
        "a.tar": ["tar -xOf -"], "files": ["cpio -o -H newc"],
    }.items():
        for command in commands:
            yield command.split(), source, 0, False
    for shell in ("sh", "ash", "hush", "bash"):
        yield [shell, "-c", "for i in " + ("x " * 2500) + "; do [ 10 -lt 11 ]; done"], "empty", 0, False
        yield [shell, "-c", "for i in " + ("x " * 2500) + "; do :; done"], "empty", 0, False
        yield [shell, "-c", "i=0; while [ $i -lt 2500 ]; do i=$((i+1)); done; echo $i"], "empty", 0, False
    yield ["sed", r"s/\(.*\) pattern/\1=/"], "small", 0, False
    yield ["awk", "{s+=length($0)} END {print s}"], "text", 0, False
    yield ["printf", "%08x\n"] + ["1993"] * 2048, "empty", 0, False
    yield ["echo", "data"] + ["sample"] * 2048, "empty", 0, False
    for command in """
        :
        [
        [[
        test
        true
        arch
        uname -m
        nproc
        getconf LONG_BIT
        hostid
        hostname
        pwd
        id -u
        groups root
        whoami
        env
        nice /bin/true
        printenv LC_ALL
        which sh
        ulimit -n
        kill -l
        date -u -d @1000000000 +%F
        cal 2 2024
        usleep 1
        sleep 0
        expr 123 + 456
        dc -e9p
        seq 1 100000
        factor 360
        dirname tree/test
        basename tree/test
        readlink -f link1
        realpath link1
        stat -c %s text
        ls tree
        ls -1 bigdir
        ls -la bigdir
        ls -ln bigdir
        ls -la tree
        ls -R tree
        find tree -type f
        du -a tree
        tree tree
        cmp text copy
        diff text copy
        comm dups dups
        join dups dups
        paste text copy
        unzip -p z.zip
        file text z.zip a.tar
        run-parts --list tree
        runlevel login
        getenforce
        sestatus
        matchpathcon -n -f contexts /sample
        getopt ab -a -b
        ipcalc -n 192.0.2.1/24
        clear
        ttysize
        ascii
        lsattr text
        getfattr text
        getfattr -d text
        flock -n empty /bin/true
        touch -t 202401010000 stamp
        chmod 600 stamp
        truncate -s 100 sized
        cp text out
        install -m 600 text out
        ln -sf text sym
        mkdir -p sub/dir
        rm -f missing
        toybox true
        help fmt
        --list
        --list-full
    """.splitlines():
        args = command.split()
        if not args:
            continue
        if args[0] in ("[", "[[", "test"):
            args += ["-s", "text"] + ([] if args[0] == "test" else ["]" * len(args[0])])
        yield args, "empty", 0, False
    for cmd in (
        "bbconfig", "fsync stamp", "setfattr -n user.hello -v abc stamp", "chgrp 0 stamp",
        "lsblk", "lsusb", "lspci", "lsscsi", "mount", "acpi", "ipcs -q",
        "sysctl kernel.ostype", "selinuxenabled",
        "last", "who", "w", "users", "mknod node p",
        "pipe_progress", "shred -n 0 -z victim", "nohup /bin/true", "softlimit /bin/true",
        "ionice -p 1", "uclampset -p 1", "ts -s", "reformime -i",
        "envuidgid root /bin/true", "httpd -d hello%20there",
        "mktemp -d dir.XXXXXX", "killall -l", "setarch linux64 /bin/true",
    ):
        args = cmd.split()
        name = args[0]
        if name == "chgrp":
            args[1] = str(os.getgid())
        source = {"ts": "small", "reformime": "msg", "pipe_progress": "text"}.get(name, "empty")
        yield args, source, int(name == "selinuxenabled"), name in (
            "last", "who", "w", "users", "bbconfig", "mount", "lsblk", "acpi", "ts", "mktemp", "ipcs", "uclampset")
    # The named path does not exist. Exercise option handling only,
    # never issue a trim on a host filesystem.
    yield ["fstrim", "missing/mountpoint"], "empty", 1, False
    for name in ("false", "tty"):
        yield [name], "empty", 1, False
    for command in ("ps", "minips", "free", "uptime", "vmstat", "df .", "uuidgen", "shuf -i 1-30000",
                    "lsmod", "iostat", "top -b -n 1", "top -b -d 0 -n 10", "pwdx 1", "ps -A"):
        yield command.split(), "empty", 0, True
    for command in (
        "readelf -a /bin/true", "ar t tiny.a", "dpkg-deb -c pkg.deb",
        "dd if=text of=out bs=8192", "split -b 262144 text part", "link text hardlink",
        "unlink victim", "mv victim moved", "rmdir folder", "mkfifo fifo",
        "fallocate -l 4096 space", "rm victim", "mkdir folder2", "readahead text",
        "mktemp scratch.XXXXXX", "xargs /bin/echo",
        "time /bin/true", "timeout 5 /bin/true", "setsid /bin/true",
        "envdir tree /bin/true", "chpst /bin/true", "ed -s text",
        "patch --dry-run -p0", "setpriv -d", "taskset -p 1",
        "chrt -p 1", "pgrep -l -x bb-non-existent", "pidof bb-non-existent",
        "mountpoint /",
        "ulimit", "pstree", "mpstat",
    ):
        args = command.split()
        name = args[0]
        source = {"xargs": "files", "ed": "edcmd", "patch": "p.diff"}.get(name, "empty")
        status = 1 if name in ("pidof", "pgrep") else 0
        yield args, source, status, name in ("mktemp", "pstree", "mpstat", "chrt", "taskset")


def reset(args):
    name = args[0]
    if name in ("mv", "rm", "unlink", "shred"):
        Path("victim").touch()
    if name == "rmdir":
        Path("folder").mkdir(exist_ok=True)
    if name == "mkdir" and args[-1] == "folder2":
        path = Path("folder2")
        if path.exists():
            path.rmdir()
    for filename in {"mknod": ["node"], "link": ["hardlink"], "mkfifo": ["fifo"], "cp": ["out"],
                     "install": ["out"], "mv": ["moved"], "ln": ["sym"]}.get(name, ()):
        Path(filename).unlink(missing_ok=True)


def run(path, args, stream, stdout):
    stream.seek(0)
    return sp.run(["busybox", *args], executable=path, stdin=stream, stdout=stdout,
                  stderr=sp.PIPE if stdout == sp.PIPE else sp.DEVNULL,
                  env={"LC_ALL": "C", "PATH": "/usr/bin:/bin", "TZ": "UTC", "TERM": "dumb"})


def signature(proc, args, volatile):
    name = args[0]
    out = proc.stdout
    if name == "--help" and out.startswith(b"BusyBox v"):
        out = out.partition(b"\n")[2]
    if name in ("cp", "install", "dd") and ("out" in args or "of=out" in args):
        out += Path("out").read_bytes()
    if name == "split":
        out += b"".join(p.read_bytes() for p in sorted(Path(".").glob("part*")))
    if name == "top" and proc.returncode == 0:
        if not all(field in out for field in (b"Mem:", b"CPU:", b"PID", b"COMMAND")):
            raise RuntimeError("missing top fields")
    if volatile:
        return (proc.returncode,)
    err = b"" if name in ("time", "dd") else proc.stderr
    return proc.returncode, hashlib.sha256(out).digest(), hashlib.sha256(err).digest()


def check(paths, args, stream, status, volatile):
    signatures = []
    for path in paths:
        reset(args)
        proc = run(path, args, stream, sp.PIPE)
        signatures.append(signature(proc, args, volatile))
    if any(s[0] < 0 for s in signatures):
        return "signal"
    if status is not None and all(s[0] != status for s in signatures):
        return "unsupported" if signatures[0] == signatures[1] else "changed"
    if signatures[0] != signatures[1]:
        return "changed"
    return None


def measure(paths, args, stream, rounds, status):
    # Pair wall times, reverse order every round and leave setup outside the timer.
    def child_cpu():
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        return usage.ru_utime + usage.ru_stime

    cpu = [[], []]

    def sample(path, index):
        reset(args)
        initial = child_cpu()
        start = perf_counter_ns()
        proc = run(path, args, stream, sp.PIPE if args[0] == "printf" else sp.DEVNULL)
        elapsed = perf_counter_ns() - start
        cpu[index].append((child_cpu() - initial) * 1000000)
        if status is not None and proc.returncode != status:
            raise RuntimeError(f"unexpected exit {proc.returncode}")
        return elapsed / 1000

    samples = [[], []]
    for i in range(rounds):
        for j in (i % 2, 1 - i % 2):
            samples[j].append(sample(paths[j], j))
    before, after = samples
    ratio = median(b / a for a, b in zip(before, after))
    slower = sum(b > a for a, b in zip(before, after))
    times = [round(median(before)), round(median(after)), round(ratio, 3), slower, rounds]
    if args[0] != "--help":
        times.extend(round(median(values)) for values in cpu)
    return times


def investigate(paths, args, source, status, volatile, rounds):
    with open(source, "rb") as stream:
        failure = check(paths, args, stream, status, volatile)
        if failure:
            return failure
        if not rounds:
            return "ok"
        first = measure(paths, args, stream, rounds, status)
        if args[0] == "--help":
            return first
        if first[0] < 1500 or first[2] > 1.04:
            return first + measure(paths, args, stream, max(21, rounds), status)
        return first


def timeout(*_):
    raise TimeoutError("timeout")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--rounds", type=int, default=11)
    parser.add_argument("--only", nargs="+", help="Select applets for a repeat run")
    opts = parser.parse_args()
    paths = [opts.previous.resolve(), opts.current.resolve()]
    if os.geteuid() == 0:
        parser.error("Run as an ordinary user")
    if opts.rounds < 0:
        parser.error("--rounds must be non-negative")
    if hasattr(os, "sched_setaffinity"):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM, timeout)
    command_lists = [sp.check_output(["busybox", "--list"], executable=p).decode().splitlines()
                     for p in paths]
    if not command_lists[0] or command_lists[0] != command_lists[1]:
        raise ValueError("command inventory changed")
    start = Path.cwd()
    failures = []
    with tempfile.TemporaryDirectory() as basedir:
        os.chdir(basedir)
        try:
            fixtures(paths[0])
            names = set(command_lists[0])
            cases = list(workloads())
            if not opts.only:
                cases += [(["--help", name], "empty", None, False) for name in sorted(names)]
            for args, source, status, volatile in cases:
                if opts.only and args[0] not in opts.only:
                    continue
                if args[0] not in names and not args[0].startswith("--"):
                    continue
                label = " ".join(args[:2] if len(args) > 20 else args)
                if source != "empty" and args[0] != "--help":
                    label += " <" + source
                label = label.replace("x " * 2500, "x... ")
                try:
                    signal.alarm(45)
                    result = investigate(paths, args, source, status, volatile,
                                         min(5, opts.rounds) if args[0] == "--help" else opts.rounds)
                except (OSError, RuntimeError) as exc:
                    result = "error " + type(exc).__name__
                finally:
                    signal.alarm(0)
                if isinstance(result, str) and result not in ("unsupported", "ok"):
                    failures.append(label)
                print("ROW", json.dumps([label, result, volatile], separators=(",", ":")), flush=True)
        finally:
            os.chdir(start)
    if failures:
        raise SystemExit("Differences to inspect: " + ", ".join(failures))


if __name__ == "__main__":
    main()
