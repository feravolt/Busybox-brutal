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
    "${bb[@]}" --list-full | sed 's|.*/||' | diff -u "dist/$file.applets" -
    # All former commands, the remaining BusyBox applets and the device
    # Toybox table. Sorting the actual list without -u also catches duplicates.
    export LC_ALL=C
    diff -u <(sort -u scripts/android/{busybox,toybox}.list) <(sort "dist/$file.applets")
    "${bb[@]}" ash -c 'test "$((7 * 6))" = 42'
    "${bb[@]}" ash -c 'ulimit -c 0 && test "$(ulimit -c)" = 0'
    "${bb[@]}" hush -c 'test -n "busybox"'
    "${bb[@]}" --help halt | grep -Fx 'Usage: halt [-d DELAY] [-nf]'
    for tool in sha1sum sha224sum sha256sum; do
        printf abc | "${bb[@]}" "$tool" | diff - <(printf abc | "$tool")
    done
    "${bb[@]}" :
    "${bb[@]}" '[[' 2 -gt 1 ']]'
    "${bb[@]}" awk 'BEGIN { s="\0"; s="\00"; s="\000"; print "parsed" }' | grep -Fx parsed
    "${bb[@]}" --help uhttpd | grep -F -- '-s [IP:]PORT'
    if grep -aFq 'arc4random data MADV_WIPEONFORK failed' "dist/$file"; then
        echo "NDK r30 arc4random still requires MADV_WIPEONFORK in $file" >&2
        exit 1
    fi
    # Both success and failure of simple integer comparisons matter in loops.
    for tool in ash hush; do
        "${bb[@]}" "$tool" -c 'i=0; while [ "$i" -lt 75 ]; do i=$((i+1)); done; test "$i" -eq 75'
        "${bb[@]}" "$tool" -c '[ " -2 " -lt +1 ] && ! [ 8 -ge 9 ]'
    done
    printf 'a\nb\nlast' > "dist/$file.sample"
    "${bb[@]}" tail -n 2 "dist/$file.sample" | cmp - <(printf 'b\nlast')
    "${bb[@]}" cmp "dist/$file.sample" "dist/$file.sample"
    "${bb[@]}" paste "dist/$file.sample" "dist/$file.sample" | cmp - <(printf 'a\ta\nb\tb\nlast\tlast\n')
    "${bb[@]}" grep -Fc b "dist/$file.sample" | grep -Fx 1
    "${bb[@]}" rev "dist/$file.sample" | cmp - <(printf 'a\nb\ntsal')
    "${bb[@]}" base64 "dist/$file" > "dist/$file.b64"
    "${bb[@]}" base64 -d "dist/$file.b64" | cmp - "dist/$file"
    printf 'a\nb\nb\n\0tail' > "dist/$file.groups"
    "${bb[@]}" paste -sd : "dist/$file.groups" | cmp - <(printf 'a:b:b::tail\n')
    "${bb[@]}" uniq -d "dist/$file.groups" | cmp - <(printf 'b\n')
    printf 'a\nb\nb\n' | "${bb[@]}" uniq -d | cmp - <(printf 'b\n')
    printf 'abc\tdef\n' | "${bb[@]}" fold -b -w 4 | cmp - <(printf 'abc\t\ndef\n')
    printf 'abc\ndef\n' | "${bb[@]}" paste -sd : - | cmp - <(printf 'abc:def\n')
    seq 350 > "dist/$file.lines"
    "${bb[@]}" head -q -n 80 - - < "dist/$file.lines" | cmp - <(seq 160)
    "${bb[@]}" tee < "dist/$file.lines" | cmp - "dist/$file.lines"
    "${bb[@]}" tr -d 0-9 < "dist/$file.lines" | cmp - <(tr -d 0-9 < "dist/$file.lines")
    "${bb[@]}" unix2dos < "dist/$file.lines" > "dist/$file.dos"
    "${bb[@]}" dos2unix < "dist/$file.dos" | cmp - "dist/$file.lines"
    "${bb[@]}" tail -n 12 "dist/$file.lines" | cmp - <(seq 339 350)
    "${bb[@]}" top -b -n 2 -d 0 | grep 'PID.*COMMAND' > /dev/null
    "${bb[@]}" ls -1 module | diff - <(ls -1 module)
    "${bb[@]}" printf '%08x\n' 1993 | grep -Fx '000007c9'
    "${bb[@]}" printf '%*.*f,%s\n' 6 2 5.25 ok | grep -Fx '  5.25,ok'
    if "${bb[@]}" printf '%d' oops >/dev/null 2>&1; then
        echo "printf accepted an invalid integer" >&2
        return 1
    fi
    printf 'one\nb\0c\nlast' | "${bb[@]}" tac | cmp - <(printf 'lastb\0c\none\n')
    # Record boundaries, overlapping ranges, backreferences and carry
    # between blocks must survive the fast paths in the Android builds.
    printf 'b\0a\0' | "${bb[@]}" sort -z | cmp - <(printf 'a\0b\0')
    printf 'ab\n\0x' | "${bb[@]}" wc -lc | grep -Ex '[[:space:]]*1[[:space:]]+5'
    printf 'abcdefgh\n' | "${bb[@]}" cut -b 2-4,3-6,8 -O : | grep -Fx 'bcdef:h'
    printf 'a::c:d\n' | "${bb[@]}" cut -d : -f 1-3 | grep -Fx 'a::c'
    printf '1:2:3\n' | "${bb[@]}" cut -D -d : -f 3,1 | grep -Fx '3:1'
    printf 'a\0bb\n' | "${bb[@]}" awk '{print length($0)}' | diff - <(printf '1\n2\n')
    printf 'ab\n' | "${bb[@]}" sed 's/\(.\)/<&\1>/g' | grep -Fx '<aa><bb>'
    printf '%065537d' 0 | "${bb[@]}" tr -s 0 | cmp - <(printf 0)
    printf 'CAZ\0' | "${bb[@]}" tr A-Z a-z | cmp - <(printf 'caz\0')
    printf 'ab-cd_ef\n' | "${bb[@]}" tr '\-_' '+/' | grep -Fx 'ab+cd/ef'
    printf 'abcde' | "${bb[@]}" base64 -w 3 | diff - <(printf 'YWJ\njZG\nU=\n')
    printf 'foo' | "${bb[@]}" base32 -w 0 | cmp - <(printf 'MZXW6===')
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
        test "$(readlink "$MODPATH/system/bin/[")" = busybox
        for skipped in su toybox : '[['; do
            test ! -L "$MODPATH/system/bin/$skipped"
        done
        test ! -d "$MODPATH/system/xbin"
    )
}
check_abi busybox7 arm armeabi-v7a
check_abi busybox8 aarch64 arm64-v8a
check_abi busybox86 i386 x86
check_abi busybox64 x86_64 x86_64
