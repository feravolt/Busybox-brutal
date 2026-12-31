# Android patches

The changes are already in the source tree. Build the checkout directly.
The [series](series) lists the patches in application order. [topics](topics)
maps each patch to the files it owns. Each public profile has its own patch.

To inspect the series, run `python3 patches/export.py --check` from a full clone.
The check loads [the official BusyBox commit](base-commit) into a temporary
Git index, applies the patches and compares all paths and modes with HEAD.
It excludes only this directory and leaves the working tree and staging area alone.

To apply the series elsewhere, start in a clean BusyBox checkout at the exact
commit recorded in `base-commit`. Set `series_dir` to the absolute path of
this directory.

```sh
test "$(git rev-parse HEAD)" = "$(cat "$series_dir/base-commit")" || exit 1
while IFS= read -r patch; do
    git apply --index "$series_dir/$patch" || exit 1
done < "$series_dir/series"
```

## Changes since 1.38.0.1

The left column refers to the original FeraVolt patch numbers. The new
series keeps the changes that still apply to BusyBox 1.39 and NDK r30.
Shared declarations are in patches 0001–0003.

| Original | Current implementation |
| --- | --- |
| 1 | Upstream Kconfig builds on the host without the old header fix. |
| 2–3 | Mount tables and swap handling in 0005–0006. |
| 4–5, 9–10 | NDK Linux headers replace the SCSI, UBI, keyboard and MTD copies. Console changes remain in 0011–0012. |
| 6–8, 11 | Bionic supplies Ethernet helpers. The remaining ether-wake adjustment is in 0013. |
| 12–18 | System calls and IPC use current NDK declarations with 0004 and 0007–0008. |
| 19–20 | System logging uses current headers. Minix bit operations are covered by 0002 and 0009. |
| 21–24 | IPv6 networking is in 0014–0016. Bionic provides getifaddrs. |
| 25–28 | Platform, time and shell compatibility in 0002, 0010 and 0025 replace bundled libc routines. |
| 29–30 | Module lookup, loading and dependencies in 0019–0021. |
| 31–33 | Reboot handling, TLS portability and password API compatibility in 0023, 0018 and 0030. |
| 34–36 | Bionic resolves hostnames. The dietlibc resolver and its fallback are retired. |
| 37 | Android init and ash startup and history paths in 0022 and 0024. |
| 38 | Android Toybox and AOSP libselinux are integrated in 0034–0044. |
| 39 | Historical merge resolutions are included in the affected files. |
| 40 | The current version, compiler flags and public profiles are in 0069–0074. Android shell defaults are in 0024. |

Patches 0045–0068 and 0089–0090 cover dispatch, file and process handling and individual
applets. The remaining patches cover the build, installer, inventories,
tests, benchmarks, workflow and documentation. Patches 0091–0098 contain
the measurement and verification tools and the [comparison with
1.39.0.3](../docs/performance/1.39.0.4/results.md). Patches 0099–0106 cover
the [comparison with official BusyBox 1.39](../docs/performance/1.39.0.4/upstream/),
including the upstream build script, Android header and all four sample sets.

Patches 0107–0108 cover static Bionic startup and the old-kernel test.
The KernelSU link exclusions are in 0077 and the installer checks in 0083.

## Maintaining the series

Commit the source changes first. Update `topics` for new or removed paths
and `base-commit` when importing upstream. Run the following from the root.

```sh
python3 patches/export.py --write
python3 patches/export.py --check
```

Review the diff and commit the updated patches. The exporter reads committed
sources only. It refuses unmapped files and leaves obsolete patch files for
manual review.
