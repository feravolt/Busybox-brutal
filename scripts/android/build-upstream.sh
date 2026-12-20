#!/usr/bin/env bash
# Build the official BusyBox applets under test with the Android NDK.
set -euo pipefail
cd "$(dirname "$0")/../.."
base=2f228591fce684273a0210f85a24394e22447f77
case "${1:-}" in
    arm7) target=armv7a-linux-androideabi24; arch=arm ;;
    arm8) target=aarch64-linux-android37; arch=arm64 ;;
    x86) target=i686-linux-android24; arch=i386 ;;
    x86_64) target=x86_64-linux-android37; arch=x86_64 ;;
    *) echo "Usage: $0 {arm7|arm8|x86|x86_64}" >&2; exit 2 ;;
esac

root="$PWD"
out="$root/build/upstream-$1"
mkdir -p "$out"
src=$(mktemp -d "$out/src.XXXXXXXX")
export PATH="${ANDROID_NDK_HOME:?Set ANDROID_NDK_HOME}/toolchains/llvm/prebuilt/linux-x86_64/bin:$PATH"
SOURCE_DATE_EPOCH=$(git show -s --format=%ct "$base")
export SOURCE_DATE_EPOCH
git archive "$base" | tar -x -C "$src"
echo "Upstream $base, $target"
"$target-clang" --version

# Select the exercised commands and their user-facing features. Leave
# Makefile.flags and the upstream copy buffer at their upstream defaults.
grep -E '^CONFIG_(DESKTOP|INCLUDE_SUSv2|LONG_OPTS|SHOW_USAGE|FEATURE_VERBOSE_USAGE|LFS|TIME64|BUSYBOX|STATIC|INSTALL_NO_USR|FEATURE_BUFFERS_USE_MALLOC|FEATURE_USE_SENDFILE|MONOTONIC_SYSCALL|FEATURE_HUMAN_READABLE|UNICODE_.*|SUBST_WCHAR|LAST_SUPPORTED_WCHAR|LS|TOP|SLEEP|CMP|PASTE|BASE64|BASE32|HEAD|TAIL|TEE|REV|FOLD|DOS2UNIX|UNIX2DOS|UNIQ|CUT|GREP|EGREP|FGREP|TR|SED|AWK|WC|SORT|TAC|TEST|TEST1|TEST2|ECHO|PRINTF|ASH|ASH_.*|HUSH|HUSH_.*|SH_IS_ASH|BASH_IS_HUSH|FEATURE_(LS_.*|TOP.*|FAST_TOP|FANCY_HEAD|FANCY_TAIL|FANCY_ECHO|FANCY_SLEEP|CUT_REGEX|GREP_CONTEXT|TEE_USE_BLOCK_IO|TR_.*|AWK_.*|TEST_64|WC_LARGE|SORT_BIG|SHOW_THREADS|SH_.*|EDITING.*|TAB_COMPLETION|RTMINMAX.*))=' \
    "configs/fera_${1}_defconfig" > "$out/seed"
echo 'CONFIG_EXTRA_CFLAGS="-include '"$root"'/scripts/android/upstream-bionic.h"' >> "$out/seed"
cd "$src"
args=(ARCH="$arch" CC="$target-clang" AR=llvm-ar NM=llvm-nm
      STRIP=llvm-strip OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump)
KCONFIG_ALLCONFIG="$out/seed" make "${args[@]}" allnoconfig > "$out/config.log"
cp .config "$out/config"
make "${args[@]}" -j"${JOBS:-$(nproc)}" -k busybox
install -m 755 busybox "$out/busybox"
sha256sum "$out/busybox" "$out/config"
grep -oE -- ' -O[a-z0-9]+ ' coreutils/.ls.o.cmd | sort -u
