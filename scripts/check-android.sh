#!/usr/bin/env bash
# Run static Android binaries under Linux qemu-user. No Android root required.
set -euo pipefail
cd "$(dirname "$0")/.."
check_abi() {
    local file=$1 emulator=$2 abi=$3
    trap 'echo "Failed at $BASH_COMMAND" >&2' ERR
    local -a bb=("qemu-$emulator" "$PWD/dist/$file")
    chmod +x "dist/$file"
    "${bb[@]}" --list > "dist/$file.applets"
    # All former commands, the remaining BusyBox applets and the device
    # Toybox table. Sorting the actual list without -u also catches duplicates.
    export LC_ALL=C
    diff -u <(sort -u scripts/android/{busybox,toybox}.list) <(sort "dist/$file.applets")
    "${bb[@]}" ash -c 'test "$((7 * 6))" = 42'
    "${bb[@]}" hush -c 'test -n "busybox"'
    "${bb[@]}" --help halt | grep -Fx 'Usage: halt [-d DELAY] [-nf]'
    for tool in sha1sum sha224sum sha256sum; do
        printf abc | "${bb[@]}" "$tool" | diff - <(printf abc | "$tool")
    done
    "${bb[@]}" :
    printf 'one two three\n' | "${bb[@]}" fmt -w 8 | diff - <(printf 'one two\nthree\n')
    printf abc | "${bb[@]}" iconv -f UTF-8 -t UTF-8 | diff - <(printf abc)
    "${bb[@]}" readelf -h "dist/$file" | grep -F 'ELF'
    "${bb[@]}" file "dist/$file" | grep -F 'ELF'
    "${bb[@]}" getconf LONG_BIT | grep -Ex '32|64'
    "${bb[@]}" hostid | grep -Ex '[0-9a-f]{8}'
    # Only query status and help. Never load policies or relabel the host.
    "${bb[@]}" getenforce | grep -Ex 'Disabled|Enforcing|Permissive'
    "${bb[@]}" sestatus | grep -F 'SELinux status'
    printf '/sample u:object_r:system_file:s0\n' > "dist/$file.contexts"
    "${bb[@]}" matchpathcon -n -f "dist/$file.contexts" /sample | grep -Fx 'u:object_r:system_file:s0'
    for tool in chcon getenforce load_policy restorecon runcon setenforce; do
        "${bb[@]}" --help "$tool" | grep -F "usage: $tool"
    done
    # RUN_LVL and pid share the same offsets in the two Bionic utmpx ABIs.
    python3 -c 'import struct, sys
size = 400 if sys.argv[1] in ("busybox8", "busybox64") else 384
sys.stdout.buffer.write(struct.pack("<h2xi", 1, ord("3")).ljust(size, b"\0"))' "$file" > "dist/$file.utmp"
    "${bb[@]}" runlevel "dist/$file.utmp" | grep -Fx 'N 3'
    echo "$file: $(wc -l < "dist/$file.applets") applets, Android checks passed"

    # Source the installer with manager helpers in a disposable module tree.
    # Linux has no /system/xbin, so this covers the fallback to /system/bin.
    (
        MODPATH=$(mktemp -d)
        trap 'rm -rf -- "$MODPATH"' EXIT
        mkdir -p "$MODPATH/system/xbin"
        cp module/module.prop "$MODPATH/"
        cp dist/busybox{7,8,86,64} "$MODPATH/system/xbin/"
        getprop() { echo "$abi"; }
        ui_print() { echo "$1"; }
        abort() { echo "$1" >&2; exit 1; }
        set_perm() {
            cmp "$1" "dist/$file"
            # Use the same emulator for the installer's --list call.
            mv "$1" "$1.elf"
            printf '#!/bin/sh\nexec qemu-%s "$0.elf" "$@"\n' "$emulator" > "$1"
            chmod "$4" "$1"
        }
        source module/customize.sh
        test "$(readlink "$MODPATH/system/bin/sha256sum")" = busybox
        test ! -L "$MODPATH/system/bin/su"
        test ! -L "$MODPATH/system/bin/toybox"
        test ! -d "$MODPATH/system/xbin"
    )
}
check_abi busybox7 arm armeabi-v7a
check_abi busybox8 aarch64 arm64-v8a
check_abi busybox86 i386 x86
check_abi busybox64 x86_64 x86_64
