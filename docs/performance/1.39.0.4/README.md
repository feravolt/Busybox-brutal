# Brutal BusyBox 1.39.0.4 performance

**[Official BusyBox 1.39 vs Brutal 1.39.0.4](upstream/README.md)** · [Results for all four ABIs](upstream/results.md)

## Additional comparison with Brutal 1.39.0.3

[All 40 workloads and per-ABI timings](results.md) · [GitHub Actions run](https://github.com/feravolt/Busybox-brutal/actions/runs/50617604959) · [Measurement script](../../../scripts/android/measure-speed.py)

**The baseline is 1.39.0.3.** These numbers measure the last round of optimizations in the public Android builds. The 1.38.0.1 module was used for the command inventory comparison only.

On a directory of 4,096 files, `ls -1` was 2.25–3.50× faster. Encoding an 11,206,656-byte file with `base64` was 2.58–3.35× faster. Reading its last 20 lines with `tail` was 4.07–8.36× faster. Each of those commands finished sooner in all 16 pairs on each ABI.

`top -b -n 1` still waits 100 ms to sample CPU load. Elapsed time rounded to 1.00× on every ABI. Some workloads slowed down, including `tr a-z A-Z` on ARMv7 and x86. Check the number of wins as well as the ratio. Small differences with mixed wins can reflect scheduling noise.

## Runners and evidence

Each link in the first column opens the original job. The checked-in JSON Lines files preserve every pair even after Actions logs expire.

ABI | Linux host | CPU model reported by lscpu | Raw data
---|---|---|---
[ARMv7](https://github.com/feravolt/Busybox-brutal/actions/runs/50617604959/job/156187803027) | aarch64 | Neoverse-N2 | [arm7.jsonl](arm7.jsonl)
[ARM64](https://github.com/feravolt/Busybox-brutal/actions/runs/50617604959/job/156187802754) | aarch64 | Neoverse-V3 | [arm8.jsonl](arm8.jsonl)
[x86](https://github.com/feravolt/Busybox-brutal/actions/runs/50617604959/job/156187803063) | x86_64 | AMD EPYC 7763 | [x86.jsonl](x86.jsonl)
[x86-64](https://github.com/feravolt/Busybox-brutal/actions/runs/50617604959/job/156187803046) | x86_64 | AMD EPYC 9V74 | [x86_64.jsonl](x86_64.jsonl)

Each Ubuntu 24.04 job ran two static Android binaries on one pinned logical CPU. The script checked that the executable behind `/proc/<pid>/exe` was the Android binary. All four jobs ran directly, including the 32-bit binaries. The hosts differ, so compare versions **within a column**. Phone performance depends on the device, OS and storage.

## How to read the results

- One untimed run per binary checked successful exit and matching stdout and stderr. For live `top` output, the check required the CPU, memory, PID and command fields instead. The `ls -la` output can vary across hosts because it includes the current and parent directories.
- Each case has 16 timed pairs with alternating order. Process startup is included. Output goes to `/dev/null`. Input is a regular file, including when redirected to stdin. In particular, the large gains for `tail -n 10000` depend on seeking backwards in the file. They do not describe a pipe or `tail -f`.
- The first JSON line identifies the host, kernel, CPU index, execution mode, versions and SHA-256 digests. Each remaining line contains the exact arguments, stdin fixture, warm-up stdout SHA-256 or `dynamic`, and 16 arrays of `[old wall µs, old CPU µs, new wall µs, new CPU µs]`. CPU time includes user and kernel time from the child process.
- **Speedup = median old wall time / median new wall time.** A value of 2× means half the elapsed time. Below 1× means a slowdown. A win is a pair where the new wall time is strictly lower. The results include all cases, with no exclusions or outlier trimming.

The script creates `text` with 32,768 identical 57-byte lines, `copy` with the same contents and `many` with six copies of `text`. The other fixtures are CRLF, Base64 and Base32 versions of `text`. The shell rows use `LOOP` for a 2,500-iteration integer comparison and increment loop. See the raw arguments for the full command.

## Verify the numbers

Run this from the repository root with Python 3.9 or later. It checks both comparisons, each with 2,560 pairs, and regenerates the upstream summary in the root README in write mode. Use `--write` to regenerate them.

```sh
python3 docs/performance/1.39.0.4/summarize.py
```

To repeat the timing run, use the original public ZIPs below. The earlier 1.39.0.3 artifact is subject to GitHub Actions retention. The exact hashes are pinned in the measurement script and the first line of each data file.

Version | Source commit | Module SHA-256
---|---|---
[1.39.0.3](https://github.com/feravolt/Busybox-brutal/actions/runs/50605727795) | [2dbdd57e9](https://github.com/feravolt/Busybox-brutal/commit/2dbdd57e9b66e36b3b9d180bc47959ae3584f61a) | `ab2eb49c0eef68fdad98fe45a9c3580e668597f0476eebf24550d64e5ceb4cae`
[1.39.0.4](https://github.com/feravolt/Busybox-brutal/releases/tag/v1.39.0.4) | [6a4df66c7](https://github.com/feravolt/Busybox-brutal/commit/6a4df66c7ce740cf07c9f2faf03a76b6c2409b4b) | `623e83e9e33b5c52cc0dd06b556960fecce254fa7edd0a7b56650de00593a48d`

On a matching Linux host, run as an ordinary user. Choose `arm7`, `arm8`, `x86` or `x86_64`. A host without 32-bit compatibility can use qemu-user, which will be identified in the metadata. Keep those timings separate from direct execution.

```sh
gh api repos/feravolt/Busybox-brutal/actions/artifacts/17357303487/zip > previous.zip
curl -fL -o current.zip https://github.com/feravolt/Busybox-brutal/releases/download/v1.39.0.4/Brutal_busybox_v1.39.0.4_feravolt_multiarch.zip
python3 scripts/android/measure-speed.py arm8 previous.zip current.zip > arm8-repeat.jsonl
```
