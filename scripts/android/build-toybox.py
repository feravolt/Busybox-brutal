#!/usr/bin/env python3
"""Build the additional AOSP commands and their static Android dependencies."""
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import subprocess as sp
import sys

HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[1] / "build/android-src"
REVISIONS = {
    "external/toybox": "11a5aac75bbd7237dbd399c1bcce88d05ee1f0c0",
    "external/selinux": "f43d51bda8d1d2e81b20af3d7cf0feb768d57d9f",
    "external/pcre": "97c88cac89b8b7ac03bf370678877d8582e500b5",
    "system/core": "f27a8b52f9bf2b6c185c244ea0d7373df6ecfd8a",
}


def checkout(project):
    rev = REVISIONS[project]
    path = CACHE / project.split("/")[-1]
    url = "https://android.googlesource.com/platform/" + project
    git = ["git", "-C", path]
    if not (path / ".git").exists():
        sp.run(["git", "init", "-q", path], check=True)
    head = sp.run(git + ["rev-parse", "--verify", "-q", "HEAD"],
                  stdout=sp.PIPE, text=True).stdout.strip()
    if head != rev:
        sp.run(git + ["fetch", "--no-tags", "--depth=1", url, rev], check=True)
        sp.run(git + ["-c", "core.autocrlf=false", "checkout", "-q", "--detach", rev],
               check=True)
    return path


def configure(toy, out):
    generated = toy / "android/device/generated"
    cfg = (generated / "config.h").read_text()
    # Use Toybox's built-in digest implementation in static NDK builds.
    cfg = cfg.replace("CFG_TOYBOX_LIBCRYPTO 1", "CFG_TOYBOX_LIBCRYPTO 0")
    cfg = cfg.replace("USE_TOYBOX_LIBCRYPTO(...) __VA_ARGS__", "USE_TOYBOX_LIBCRYPTO(...)")
    cfg = cfg.replace("SKIP_TOYBOX_LIBCRYPTO(...)\n", "SKIP_TOYBOX_LIBCRYPTO(...) __VA_ARGS__\n")
    names = set(re.findall(r"APPLET_ODDNAME\(([^,]+),",
                           (HERE.parents[1] / "miscutils/android_toybox.c").read_text()))
    # OLDTOY aliases use the canonical command's help and option string.
    needed = names | {"true", "md5sum"}
    table = []
    device = set()
    for line in (generated / "newtoys.h").read_text().splitlines():
        match = re.match(r"USE_(\w+)\((?:NEW|OLD)TOY\(([^,]+),", line)
        if not match or f"#define CFG_{match[1]} 1\n" not in cfg:
            continue
        device.add(match[2])
        if match[2] in needed:
            # ':' normally only runs inside the Toybox shell. BusyBox also
            # exposes it as a directly invocable applet.
            if match[2] == ":":
                line = line.replace("TOYFLAG_NOFORK", "TOYFLAG_MAYFORK")
            table.append(line)
    if needed - device:
        raise ValueError(f"Missing Toybox commands: {needed - device}")
    (out / "generated").mkdir(exist_ok=True)
    (out / "generated/config.h").write_text(cfg)
    (out / "generated/newtoys.h").write_text("\n".join(table) + "\n")
    expected = set((HERE / "toybox.list").read_text().splitlines())
    if device != expected:
        raise ValueError(f"Android device command set changed: {sorted(expected ^ device)}")


def build(target, directory):
    out = directory / "aosp"
    out.mkdir(parents=True, exist_ok=True)
    toy, sel, pcre, core = map(checkout, REVISIONS)
    sel = sel / "libselinux"
    pkg = core / "libpackagelistparser"
    configure(toy, out)
    flags = [f"--target={target}", "-O3", "-fno-semantic-interposition", "-ffunction-sections", "-fdata-sections",
             "-fno-strict-aliasing", "-fPIC", "-D_GNU_SOURCE", "-I" + str(HERE),
             "-I" + str(sel / "include"), "-include", HERE / "static-ndk.h"]
    objects = []
    toys = []
    tasks = []

    def add(source, extra, group=objects):
        obj = out / (source.parents[1].name + "-" + source.parent.name + "-" + source.name + ".o")
        group.append(obj)
        compiler = "clang++" if source.suffix == ".cpp" else "clang"
        tasks.append([compiler, *flags, *extra, "-c", source, "-o", obj])

    # AOSP's peek_le() reads binary data through plain char pointers.
    # Signed char would sign-extend ELF fields on x86 and x86-64.
    toyflags = ["-funsigned-char", '-DTOYBOX_VENDOR="-android"', "-I" + str(out), "-I" + str(toy), "-I" + str(toy / "android/device")]
    add(toy / "main.c", toyflags + ["-Dmain=brutal_toybox_entry"], toys)
    for name in re.findall(r'"(lib/\w+\.c)"', (toy / "Android.bp").read_text()):
        # Keep the previous level for the ARM64 Toybox hash routines.
        # On the same native runner -O3 slowed sha224sum on 4 MiB inputs.
        extra = ["-O2"] if name == "lib/hash.c" and target.startswith("aarch64-") else []
        add(toy / name, toyflags + extra, toys)
    for folder, commands in {
        "android": "getenforce load_policy log restorecon runcon sendevent setenforce",
        "lsb": "md5sum",
        "other": "acpi chcon fmt gpiod help ionice memeater nbd_client readelf uclampset",
        "pending": "dhcp",
        "posix": "file getconf iconv ps true ulimit",
    }.items():
        for name in commands.split():
            add(toy / "toys" / folder / (name + ".c"), toyflags, toys)
    add(HERE / "log.c", [], objects)
    add(HERE / "arc4random.c", [], objects)

    sel_flags = ["-D" + opt for opt in """
        ANDROID DISABLE_SETRANS NO_MEDIA_BACKEND NO_X_BACKEND NO_DB_BACKEND USE_PCRE2
        NO_PERSISTENTLY_STORED_PATTERNS HAVE_STRLCPY HAVE_REALLOCARRAY AUDITD_LOG_TAG=1003
        """.split()]
    sel_flags += ["-I" + str(d) for d in (sel / "src", pkg / "include",
                   core / "libcutils/include", pcre / "include")]
    for name in """
        android/android android/android_device android/android_seapp
        booleans callbacks canonicalize_context check_context context enabled
        freecon getenforce getfilecon init is_customizable_type label
        label_backends_android label_file label_support lgetfilecon load_policy
        lsetfilecon matchpathcon policyvers procattr regex selinux_config
        selinux_internal seusers setenforce setfilecon setrans_client sha1
        """.split():
        add(sel / "src" / (name + ".c"), sel_flags)
    add(pkg / "packagelistparser.cpp", ["-I" + str(pkg / "include"),
                                        "-fno-exceptions", "-fno-rtti"])
    for name in re.findall(r'"(src/pcre2_\w+\.c)"', (pcre / "Android.bp").read_text()):
        # Git on Windows can check out this symlink as a one-line file.
        if name == "src/pcre2_chartables.c":
            name += ".dist"
        add(pcre / name, ["-x", "c", "-DHAVE_CONFIG_H", "-DPCRE2_CODE_UNIT_WIDTH=8",
                          "-I" + str(pcre / "include")])

    with ThreadPoolExecutor(max_workers=int(os.getenv("JOBS", os.cpu_count() or 2))) as pool:
        results = list(pool.map(sp.run, tasks))
        for result in results:
            result.check_returncode()
    # Toybox and BusyBox have many functions named identically (e.g. xmalloc).
    # Keep only the dispatcher visible to BusyBox during the final link.
    combined = out / "toybox.o"
    sp.run(["ld.lld.exe" if os.name == "nt" else "ld.lld", "-r", "-o", combined, *toys], check=True)
    sp.run(["llvm-objcopy", "--keep-global-symbol=brutal_toybox_entry", combined], check=True)
    archive = directory / "libbrutaltoys.a"
    archive.unlink(missing_ok=True)
    sp.run(["llvm-ar", "rcs", archive, combined, *objects], check=True)


if __name__ == "__main__":
    build(sys.argv[1], Path(sys.argv[2]).resolve())
