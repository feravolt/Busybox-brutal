#!/usr/bin/env python3
"""Package the four static FeraVolt builds into a single installable ZIP."""
from pathlib import Path
import hashlib
import re
import struct
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
MODULE = ROOT / "module"
# ELF class and e_machine. All four Android ABIs are little-endian.
ABIS = {"busybox7": (1, 40), "busybox8": (2, 183),
        "busybox86": (1, 3), "busybox64": (2, 62)}


def check_binary(name, data, version):
    elf_class, machine = ABIS[name]
    if (data[:6] != b"\x7fELF" + bytes((elf_class, 1))
            or struct.unpack_from("<H", data, 18)[0] != machine):
        raise ValueError(f"{name}: wrong Android ABI")
    if f"BusyBox {version}.brutal-feravolt".encode() not in data:
        raise ValueError(f"{name}: module and binary versions differ")
    if elf_class == 2:
        offset, = struct.unpack_from("<Q", data, 32)
        size, count = struct.unpack_from("<HH", data, 54)
    else:
        offset, = struct.unpack_from("<I", data, 28)
        size, count = struct.unpack_from("<HH", data, 42)
    loads = 0
    for i in range(count):
        entry = offset + size * i
        kind, = struct.unpack_from("<I", data, entry)
        if kind == 3:  # PT_INTERP
            raise ValueError(f"{name}: expected a static executable")
        if kind == 1:  # PT_LOAD
            loads += 1
            if elf_class == 2 and struct.unpack_from("<Q", data, entry + 48)[0] < 16384:
                raise ValueError(f"{name}: 64-bit LOAD alignment below 16 KiB")
    if not loads:
        raise ValueError(f"{name}: missing load segments")


def main():
    props = dict(line.split("=", 1) for line in
                 (MODULE / "module.prop").read_text().splitlines() if line)
    version = props["version"]
    if not re.fullmatch(r"v\d+(\.\d+){3}", version) or not props["versionCode"].isdigit():
        raise ValueError("Invalid module version")
    files = {}
    for name in ("module.prop", "customize.sh", "NOTICE", "META-INF/com/google/android/update-binary",
                 "META-INF/com/google/android/updater-script"):
        files[name] = (MODULE / name).read_bytes().replace(b"\r\n", b"\n")
    for name in ABIS:
        binary = (DIST / name).read_bytes()
        check_binary(name, binary, version)
        files["system/xbin/" + name] = binary

    output = DIST / f"Brutal_busybox_{version}_feravolt_multiarch.zip"
    with zipfile.ZipFile(output, "w") as archive:
        for name, data in files.items():
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            executable = name.startswith("system/") or name.endswith((".sh", "update-binary"))
            info.external_attr = (0o100755 if executable else 0o100644) << 16
            archive.writestr(info, data, zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise ValueError("Corrupt archive")
    print(hashlib.sha256(output.read_bytes()).hexdigest(), output.name)


if __name__ == "__main__":
    main()
