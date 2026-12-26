#!/usr/bin/env bash
# Build a single FeraVolt profile with the Linux Android NDK.
set -euo pipefail
cd "$(dirname "$0")/.."

case "${1:-}" in
    arm7)   target=armv7a-linux-androideabi23; arch=arm;    name=busybox7 ;;
    arm8)   target=aarch64-linux-android37;     arch=arm64;  name=busybox8 ;;
    x86)    target=i686-linux-android23;        arch=i386;   name=busybox86 ;;
    x86_64) target=x86_64-linux-android37;      arch=x86_64; name=busybox64 ;;
    *) echo "Usage: $0 {arm7|arm8|x86|x86_64}" >&2; exit 2 ;;
esac

export PATH="${ANDROID_NDK_HOME:?Set ANDROID_NDK_HOME to the NDK root}/toolchains/llvm/prebuilt/linux-x86_64/bin:$PATH"
command -v "$target-clang"
# The static CRT's ELF note describes the NDK build. Check Clang's target
# directly so a different driver on PATH cannot silently change the API.
api=$(echo __ANDROID_API__ | "$target-clang" -E -P -x c - | tail -n 1)
echo "Compiling $1 with $target-clang (Android API $api)"
[[ "$api" == "${target: -2}" ]] || exit 1
out="$PWD/build/$1"
mkdir -p "$out" dist
args=(O="$out" ARCH="$arch" CC="$target-clang" AR=llvm-ar NM=llvm-nm
      STRIP=llvm-strip OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump)
make "${args[@]}" "fera_${1}_defconfig"
python3 scripts/android/build-toybox.py "$target" "$out"
make "${args[@]}" -k -j"${JOBS:-$(nproc)}" busybox
install -m 755 "$out/busybox" "dist/$name"
file "dist/$name"
