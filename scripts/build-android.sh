#!/usr/bin/env bash
# Build a single FeraVolt profile with the Linux Android NDK.
set -euo pipefail
cd "$(dirname "$0")/.."

case "${1:-}" in
    arm7)   target=armv7a-linux-androideabi23; arch=arm;    name=busybox7 ;;
    arm8)   target=aarch64-linux-android35;     arch=arm64;  name=busybox8 ;;
    x86)    target=i686-linux-android23;        arch=i386;   name=busybox86 ;;
    x86_64) target=x86_64-linux-android35;      arch=x86_64; name=busybox64 ;;
    *) echo "Usage: $0 {arm7|arm8|x86|x86_64}" >&2; exit 2 ;;
esac

export PATH="${ANDROID_NDK_HOME:?Set ANDROID_NDK_HOME to the NDK root}/toolchains/llvm/prebuilt/linux-x86_64/bin:$PATH"
command -v "$target-clang"
out="$PWD/build/$1"
mkdir -p "$out" dist
args=(O="$out" ARCH="$arch" CC="$target-clang" AR=llvm-ar NM=llvm-nm
      STRIP=llvm-strip OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump)
make "${args[@]}" "fera_${1}_defconfig"
make "${args[@]}" -k -j"${JOBS:-$(nproc)}" busybox
install -m 755 "$out/busybox" "dist/$name"
file "dist/$name"
