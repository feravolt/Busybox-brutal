#!/usr/bin/env bash
# Run static Android binaries under Linux qemu-user. No Android root required.
set -euo pipefail
cd "$(dirname "$0")/.."
check_abi() {
    local file=$1 emulator=$2 abi=$3
    local -a bb=("qemu-$emulator" "$PWD/dist/$file")
    chmod +x "dist/$file"
    "${bb[@]}" --list > "dist/$file.applets"
    for applet in ash hush sha1sum sha256sum; do
        grep -Fxq "$applet" "dist/$file.applets"
    done
    "${bb[@]}" ash -c 'test "$((7 * 6))" = 42'
    "${bb[@]}" hush -c 'test -n "busybox"'
    for tool in sha1sum sha256sum; do
        printf abc | "${bb[@]}" "$tool" | diff - <(printf abc | "$tool")
    done
    echo "$file: $(wc -l < "dist/$file.applets") applets, shell and checksum tests passed"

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
        test ! -d "$MODPATH/system/xbin"
    )
}
check_abi busybox7 arm armeabi-v7a
check_abi busybox8 aarch64 arm64-v8a
check_abi busybox86 i386 x86
check_abi busybox64 x86_64 x86_64
