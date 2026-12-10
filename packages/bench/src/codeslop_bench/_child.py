"""Runs inside the sandbox process. Started as ``python -I -S _child.py``; reads one JSON job on stdin and
writes one JSON result on stdout. Only the standard library is available.

Order matters: resource limits and the audit hook are installed before any submitted code is compiled.
This file must not import anything from codeslop_bench, because the package is not on the child's path.
"""

import hashlib
import io
import json
import os
import random
import resource
import string
import sys
import sysconfig
import time
import tracemalloc

_OUT = sys.stdout
_BLOCKED_PREFIXES = (
    "socket.", "subprocess.", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork", "os.forkpty",
    "os.kill", "os.killpg", "os.remove", "os.unlink", "os.rename", "os.rmdir", "os.mkdir", "os.chmod", "os.chown",
    "os.truncate", "os.symlink", "os.link", "os.putenv", "os.unsetenv", "os.chdir", "os.listdir", "os.scandir",
    "os.walk", "glob.", "shutil.", "ctypes.", "pty.",
    "sys.setrecursionlimit", "urllib.", "http.", "ftplib.", "smtplib.", "webbrowser.", "winreg.", "mmap.",
)
_BLOCKED_MODULES = {"ctypes", "_ctypes", "socket", "_socket", "subprocess", "_posixsubprocess", "multiprocessing",
                    "signal", "mmap", "pty", "fcntl", "resource"}
_READABLE = tuple({sysconfig.get_path("stdlib"), sysconfig.get_path("platstdlib")})


class Blocked(Exception):
    pass


def _hook(event, args):
    if event.startswith(_BLOCKED_PREFIXES):
        raise Blocked(f"blocked in the benchmark sandbox: {event}")
    if event == "import" and args[0].split(".")[0] in _BLOCKED_MODULES:
        raise Blocked(f"blocked in the benchmark sandbox: import {args[0]}")
    if event == "open":
        path, mode = args[0], args[1]
        writing = isinstance(mode, str) and any(c in mode for c in "wax+")
        if isinstance(mode, int) or mode is None:  # os.open: flags
            writing = bool(args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT)) if len(args) > 2 and args[2] else False
        if writing or not isinstance(path, str) or not os.path.abspath(path).startswith(_READABLE):
            raise Blocked(f"blocked in the benchmark sandbox: open {path!r}")


def _limits(job):
    mem = job["memory_bytes"]
    resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
    cpu = job["cpu_seconds"]
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (16, 16))


def make_input(kind, n, seed):
    rng = random.Random(seed * 1_000_003 + n)
    if kind == "list[int]":
        return [rng.randrange(n or 1) for _ in range(n)]
    if kind == "sorted list[int]":
        return sorted(rng.randrange(n or 1) for _ in range(n))
    if kind == "list[str]":
        return ["".join(rng.choices(string.ascii_lowercase, k=8)) for _ in range(n)]
    if kind == "str":
        return "".join(rng.choices(string.ascii_lowercase + " ", k=n))
    if kind == "int":
        return n
    raise ValueError(kind)


def _fresh(value):
    return list(value) if isinstance(value, list) else value  # elements are immutable; a shallow copy suffices


def _canonical(value, depth=0):
    if depth > 50:
        return "…"
    if isinstance(value, (set, frozenset)):
        return "{" + ",".join(sorted(_canonical(v, depth + 1) for v in value)) + "}"
    if isinstance(value, dict):
        items = sorted((_canonical(k, depth + 1), _canonical(v, depth + 1)) for k, v in value.items())
        return "{" + ",".join(f"{k}:{v}" for k, v in items) + "}"
    if isinstance(value, (list, tuple)):
        inner = ",".join(_canonical(v, depth + 1) for v in value)
        return ("[%s]" if isinstance(value, list) else "(%s)") % inner
    if hasattr(value, "__next__"):
        return "<iterator>"
    return f"{type(value).__name__}:{value!r}"


def _describe(value):
    """What the result was, without echoing its contents."""
    size = len(value) if hasattr(value, "__len__") else None
    return {"type": type(value).__name__, "length": size}


def _measure(fn, kind, n, seed, budget_ns):
    data = make_input(kind, n, seed)
    tracemalloc.start()
    out = fn(_fresh(data))
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    if hasattr(out, "__next__"):
        out = list(out)  # generators: consume, so both versions are compared on what they produce
    digest = hashlib.sha256(_canonical(out).encode()).hexdigest()[:16]

    loops, samples, spent = 1, [], 0
    while True:  # calibrate: grow the loop count until one sample takes at least 2 ms
        args = [_fresh(data) for _ in range(loops)]
        t0 = time.perf_counter_ns()
        for a in args:
            fn(a)
        elapsed = time.perf_counter_ns() - t0
        spent += elapsed
        if elapsed >= 2_000_000 or loops >= 1_000_000 or spent > budget_ns:
            samples.append(elapsed / loops)
            break
        loops *= 4
    while len(samples) < 7 and spent < budget_ns:
        args = [_fresh(data) for _ in range(loops)]
        t0 = time.perf_counter_ns()
        for a in args:
            fn(a)
        elapsed = time.perf_counter_ns() - t0
        spent += elapsed
        samples.append(elapsed / loops)
    samples.sort()
    return {
        "n": n,
        "median_ns": samples[len(samples) // 2],
        "min_ns": samples[0],
        "max_ns": samples[-1],
        "samples": len(samples),
        "loops": loops,
        "peak_memory_bytes": peak,
        "output_digest": digest,
        "output": _describe(out),
    }


def _error(stage, exc):
    tb = exc.__traceback__
    line = None
    while tb is not None:
        if tb.tb_frame.f_code.co_filename == "<benchmarked>":
            line = tb.tb_lineno
        tb = tb.tb_next
    return {"ok": False, "stage": stage, "error": type(exc).__name__, "message": str(exc)[:300], "line": line}


def main():
    job = json.loads(sys.stdin.read())
    sys.stdin.close()
    _limits(job)
    sys.stdout = io.StringIO()  # submitted code's prints must not corrupt the protocol
    sys.addaudithook(_hook)

    namespace = {"__name__": "benchmarked"}
    try:
        exec(compile(job["source"], "<benchmarked>", "exec"), namespace)
        fn = namespace[job["function"]]
        if not callable(fn):
            raise TypeError(f"{job['function']} is not callable")
    except BaseException as exc:
        result = _error("load", exc)
    else:
        results = []
        result = {"ok": True, "results": results}
        for n in job["sizes"]:
            try:
                results.append(_measure(fn, job["input_kind"], n, job["seed"], job["budget_ns_per_size"]))
            except BaseException as exc:
                result = {**_error("run", exc), "n": n, "results": results}
                break
    _OUT.write(json.dumps(result))
    _OUT.flush()


if __name__ == "__main__":
    main()
