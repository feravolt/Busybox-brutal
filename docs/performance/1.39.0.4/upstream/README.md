# Official BusyBox 1.39 vs Brutal 1.39.0.4

[Results for all four ABIs](results.md) · [Build and timing logs](https://github.com/feravolt/Busybox-brutal/actions/runs/50619118237) · [Separate comparison with Brutal 1.39.0.3](../results.md)

Listing 4,096 file names with `ls -1` ran **2.26–2.82× faster** in Brutal. Base64 encoding of an 11,206,656-byte file ran **4.04–5.55× faster**. Reading its last 20 lines with `tail -n 20` ran **5.24–6.81× faster**. Brutal finished first in all 16 pairs for each of these three workloads on every ABI.

The elapsed time for one `top -b -n 1` sample rounded to **1.00×** on all four ABIs. Its 100 ms CPU sampling interval dominates the result. On ARM64, `egrep -c 'pattern|abcd'` took about 2% longer in Brutal, losing all 16 pairs. The tables cover 40 workloads across 28 command names. They do not estimate a speedup for the full set of 469 commands.

## What was compared

- **Official BusyBox 1.39.0.git** at [2f228591f](https://git.busybox.net/busybox/commit/?id=2f228591fce684273a0210f85a24394e22447f77), the base of this release. The [build script](../../../../scripts/android/build-upstream.sh) extracts that exact Git tree and leaves the applet sources, libbb and makefiles untouched. It selects the tested commands, shell aliases and relevant features from the public profiles using `allnoconfig`. The original compiler flags select `-Oz`. The copy buffer is 4 KiB. No Brutal tuning flags, LTO, Polly or applet patches are applied.
- **Android compatibility** comes from one forced [header](../../../../scripts/android/upstream-bionic.h). It supplies declarations for glob functions on API 24 and a missing signal-set helper, renames the upstream `strchrnul` fallback to avoid a Bionic collision on API 37 and uses the Android calling convention on i386. The build logs include the compiler, optimization level and hashes of the configuration and executable.
- **Brutal 1.39.0.4** uses the 469-command binaries extracted directly from the [public module](https://github.com/feravolt/Busybox-brutal/releases/tag/v1.39.0.4) built at [6a4df66c7](https://github.com/feravolt/Busybox-brutal/commit/6a4df66c7ce740cf07c9f2faf03a76b6c2409b4b). Its ZIP SHA-256 is `623e83e9e33b5c52cc0dd06b556960fecce254fa7edd0a7b56650de00593a48d`.
- Both builds use static Bionic and Android NDK r30 (30.0.16248370), targeting API 24 on ARMv7 and x86 and API 37 on ARM64 and x86-64. The results combine the effects of code changes, compiler flags and build size. Attributing a gain to a single patch would require a separate comparison.

## Runners and evidence

ABI | Upstream build | Linux host | CPU model | Raw data
---|---|---|---|---
[ARMv7](https://github.com/feravolt/Busybox-brutal/actions/runs/50619118237/job/156192745275) | [Build log](https://github.com/feravolt/Busybox-brutal/actions/runs/50619118237/job/156192508469) | aarch64 | Neoverse-N2 | [arm7.jsonl](arm7.jsonl)
[ARM64](https://github.com/feravolt/Busybox-brutal/actions/runs/50619118237/job/156192745222) | [Build log](https://github.com/feravolt/Busybox-brutal/actions/runs/50619118237/job/156192508233) | aarch64 | Neoverse-N2 | [arm8.jsonl](arm8.jsonl)
[x86](https://github.com/feravolt/Busybox-brutal/actions/runs/50619118237/job/156192745276) | [Build log](https://github.com/feravolt/Busybox-brutal/actions/runs/50619118237/job/156192508508) | x86_64 | AMD EPYC 9V45 96-Core Processor | [x86.jsonl](x86.jsonl)
[x86-64](https://github.com/feravolt/Busybox-brutal/actions/runs/50619118237/job/156192745220) | [Build log](https://github.com/feravolt/Busybox-brutal/actions/runs/50619118237/job/156192508445) | x86_64 | AMD EPYC 9V74 80-Core Processor | [x86_64.jsonl](x86_64.jsonl)

Each Ubuntu 24.04 job ran two static Android binaries on one pinned logical CPU. The script checked that the executable behind `/proc/<pid>/exe` was the Android binary. All four jobs ran directly, including the 32-bit binaries. The hosts differ, so compare versions **within a column**. Phone performance depends on the device, OS and storage.

## How to read the results

- One untimed run per binary checked successful exit and matching stdout and stderr. For live `top` output, the check required the CPU, memory, PID and command fields instead. The `ls -la` output can vary across hosts because it includes the current and parent directories.
- Each case has 16 timed pairs with alternating order. Process startup is included. Output goes to `/dev/null`. Input is a regular file, including when redirected to stdin. In particular, the large gains for `tail -n 10000` depend on seeking backwards in the file. They do not describe a pipe or `tail -f`.
- The first JSON line identifies the host, kernel, CPU index, execution mode, versions and SHA-256 digests. Each remaining line contains the exact arguments, stdin fixture, warm-up stdout SHA-256 or `dynamic`, and 16 arrays of `[upstream wall µs, upstream CPU µs, Brutal wall µs, Brutal CPU µs]`. CPU time includes user and kernel time from the child process.
- **Speedup = median upstream wall time / median Brutal wall time.** A value of 2× means half the elapsed time. Below 1× means a slowdown. A win is a pair where Brutal's wall time is strictly lower. The results include all cases, with no exclusions or outlier trimming.

The script creates `text` with 32,768 identical 57-byte lines, `copy` with the same contents and `many` with six copies of `text`. The other fixtures are CRLF, Base64 and Base32 versions of `text`. The shell rows use `LOOP` for a 2,500-iteration integer comparison and increment loop. See the raw arguments for the full command.

## Verify and repeat

From the root of a full clone with Python 3.9+, run the [table verifier](../summarize.py). It checks the upstream binary hashes against values recorded from the build logs, confirms identical Brutal binaries across the two comparisons and recomputes all tables from the checked-in samples. Use `--write` to regenerate the tables.

```sh
python3 docs/performance/1.39.0.4/summarize.py
```

To rebuild the original, use an x86-64 Linux build host with GNU make, GCC, binutils and the Linux NDK. The source commit must be present locally. Set `abi` to `arm7`, `arm8`, `x86` or `x86_64`.

```sh
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/30.0.16248370"
abi=arm8
bash scripts/android/build-upstream.sh "$abi"
sha256sum "build/upstream-$abi/busybox"
```

On a matching Linux CPU, put the corresponding executable in `build/upstream-$abi/busybox` and run the [measurement script](../../../../scripts/android/measure-speed.py) as an ordinary user. Use the exact published ZIP as `current.zip`. The first command below downloads the module from GitHub Releases. Compare both binary hashes with the first line of the checked-in JSONL file. If the script detects emulation, keep those results separate from native runs.

```sh
curl -fL -o current.zip https://github.com/feravolt/Busybox-brutal/releases/download/v1.39.0.4/Brutal_busybox_v1.39.0.4_feravolt_multiarch.zip
abi=arm8
python3 scripts/android/measure-speed.py --upstream "$abi" \
    "build/upstream-$abi/busybox" current.zip > "$abi-repeat.jsonl"
```
