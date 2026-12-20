#!/usr/bin/env bash
# Run static Android binaries under Linux qemu-user. No Android root required.
set -euo pipefail
cd "$(dirname "$0")/.."
check_abi() {
    local file=$1 emulator=$2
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
    echo "$file: $(wc -l < "dist/$file.applets") applets passed smoke tests"
}
check_abi busybox7 arm
check_abi busybox8 aarch64
check_abi busybox86 i386
check_abi busybox64 x86_64
