# Benchmarking

Static estimates say how code *should* scale. A benchmark measures how it
*does*, on real inputs, and checks that two versions return the same results.

```bash
uv run codeslop bench slow.py -F dedupe --sizes 100,1000,10000 --against fast.py
uv run codeslop bench slow.py -F dedupe --input "list[str]" --format json
```

In the web app, the Optimization Lab has a **Measure it** panel under every
comparison. The API endpoint is `POST /api/v1/benchmark`.

## What is measured

The function must be defined at module level and take one argument. For each
input size `n`, an input is generated deterministically (same seed for both
versions):

| `input_kind` | Input |
|---|---|
| `list[int]` | `n` random integers in `[0, n)`, so duplicates occur |
| `sorted list[int]` | the same, sorted |
| `list[str]` | `n` random 8-letter strings |
| `str` | a random string of length `n` |
| `int` | `n` itself |

Each call receives a fresh copy of the input. Per size the runner reports:

* **time**: the median of up to 7 samples. Each sample loops enough calls to
  last at least 2 ms. Copying the input happens outside the timed region.
* **peak memory**: what Python allocated during one call (`tracemalloc`),
  excluding the input.
* **output digest**: a hash of a canonical form of the result. Sets and dicts
  compare by value. Generators are consumed first. The output itself is never
  returned, only its type and length.

Two versions are compared size by size:

* `outputs_match` tells whether both versions returned the same result.
* `speedup` is the original median divided by the proposed median.
* `memory_ratio` is the proposed peak divided by the original peak.

**Observed growth** is the least-squares slope of log(time) against log(n). A
value near 2 means time roughly quadrupled when `n` doubled. It is a
measurement on one machine, not a complexity proof. It needs at least three
sizes, and small sizes are dominated by constant overhead.

## Sandbox

Submitted code never runs in the API or CLI process. Each benchmark starts a
fresh `python -I -S -B` process:

* **Resource limits**, which the child sets on itself before it compiles any
  submitted code:
  * address space: 512 MB;
  * CPU time: 20 s;
  * file size: 0, so nothing can be written;
  * open files: 16;
  * core dumps: none.
* **Wall-clock limit** of 30 s. The parent kills the whole process group when
  it is reached.
* **Network**: on Linux with unprivileged user namespaces, the child runs under
  `unshare -rn`, in a network namespace with no interfaces. Results report
  `network_isolated`. Where isolation is unavailable, the audit hook below
  still blocks sockets, but that is a weaker guarantee.
* **Audit hook**: installed before the submitted code loads. It blocks:
  * imports of `socket`, `subprocess`, `ctypes`, `multiprocessing`, `signal`
    and similar modules;
  * process creation, signals, file system changes and directory listing;
  * opening any file outside the standard library, and opening anything for
    writing.
* **Environment**: an empty temporary working directory, a minimal
  environment, no site-packages (standard library only), and a capped output
  size.

Python audit hooks are defence in depth, not a security boundary: determined
code can sometimes get around them. The boundaries are the separate process,
the resource limits, the network namespace and the time limit. **That is why
the API ships with benchmarking off.** Enable it only on a server you control:

```bash
CODESLOP_BENCHMARKS_ENABLED=true          # default false
CODESLOP_BENCH_RATE_LIMIT_PER_MINUTE=5    # per client
CODESLOP_BENCH_CONCURRENCY=1              # simultaneous benchmarks; extra requests get 429
CODESLOP_BENCH_MAX_N=100000               # largest input size accepted by the API
```

For public deployments, also run the API in a container with no credentials
mounted and a read-only file system.

## Limits of the method

* Matching outputs on generated inputs are evidence of equivalence, not proof.
* Timings depend on the machine and its load. Compare two versions measured
  together, not numbers from different runs.
* Functions that need other arguments, files, network or third-party packages
  cannot be benchmarked this way.

## C and C++ programs

```bash
uv run codeslop bench slow.c --against fast.c --sizes 1000,10000,100000
uv run codeslop bench prog.cpp --stdin small.txt --stdin large.txt --runs 10 --opt 2 --format json
```

A C or C++ file is benchmarked as a whole program reading standard input, the shape of most lab exercises
(`codeslop_bench.program`). The file is compiled once with the first compiler found (`cc`/`gcc`/`clang`, or
`c++`/`g++`/`clang++`) at `-O0` unless `--opt` says otherwise, with the file's own folder on the include path.

- **Input.** Generated: the count `n` on the first line, then the values on the second (`list[int]` values are in
  `0..n-1`, `sorted list[int]`, `list[str]` 8-letter words, `str` one string of `n` letters, `int` only `n`),
  deterministic for a given seed. Or the user's own files with `--stdin`, each one a "size"; the table then shows
  the file name and its size in bytes, and no growth is fitted.
- **Measurement.** A small launcher, compiled next to the program, forks it, waits for it and reports its wall
  time, exit status and peak resident set (`wait4`). Measuring from the launcher keeps the Python interpreter's
  memory out of the figure. Each size runs `--runs` times (default 5); the median time and the largest peak
  memory are reported.
- **Limits.** 10 s CPU and wall time per run, 512 MB address space (not enforceable on macOS), no core files,
  1 MB of output, and no network where `unshare -rn` is available. A crash, a timeout or a limit stops the
  benchmark with exit code 4 and says which.
- **Comparison.** With `--against`, both versions run on the same input files; outputs are compared on stdout
  plus the exit status.

Whole-program times include process start-up (about a millisecond), so differences show at sizes where the
program does real work.
