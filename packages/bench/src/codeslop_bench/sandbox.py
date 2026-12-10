"""Starts the sandbox process and enforces what the child cannot enforce on itself."""

from __future__ import annotations

import contextlib
import functools
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

CHILD = Path(__file__).with_name("_child.py")


@dataclass(frozen=True)
class Limits:
    memory_bytes: int = 512 * 1024 * 1024  # address space of the child
    cpu_seconds: int = 20
    wall_seconds: float = 30.0
    output_bytes: int = 1_000_000  # protocol output from the child

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class SandboxError(RuntimeError):
    """The sandbox could not run the job (timeout, killed by a limit, protocol failure)."""


@functools.cache
def network_isolation_available() -> bool:
    """True when an unprivileged network namespace can be created (Linux with user namespaces)."""
    if not sys.platform.startswith("linux") or shutil.which("unshare") is None:
        return False
    try:
        return subprocess.run(["unshare", "-rn", "true"], capture_output=True, timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def run_job(job: dict[str, Any], limits: Limits) -> tuple[dict[str, Any], bool]:
    """Run one job in a fresh process. Returns the child's result and whether network was isolated."""
    isolated = network_isolation_available()
    command = [sys.executable, "-I", "-S", "-B", str(CHILD)]
    if isolated:
        command = ["unshare", "-rn", *command]
    payload = json.dumps({**job, "memory_bytes": limits.memory_bytes, "cpu_seconds": limits.cpu_seconds})
    with tempfile.TemporaryDirectory(prefix="codeslop-bench-") as workdir:
        proc = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=workdir,
            env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
            start_new_session=True,  # its own process group, so the whole group can be killed
            close_fds=True,
        )
        try:
            out, err = proc.communicate(payload.encode(), timeout=limits.wall_seconds)
        except subprocess.TimeoutExpired:
            _kill(proc)
            raise SandboxError(f"The benchmark exceeded the {limits.wall_seconds:g} s time limit.") from None
        finally:
            if proc.poll() is None:
                _kill(proc)
    if proc.returncode != 0:
        raise SandboxError(_describe_exit(proc.returncode, err))
    if len(out) > limits.output_bytes:
        raise SandboxError("The benchmark process produced too much output.")
    try:
        return json.loads(out), isolated
    except json.JSONDecodeError:
        raise SandboxError("The benchmark process returned an unreadable result.") from None


def _kill(proc: subprocess.Popen) -> None:
    with contextlib.suppress(ProcessLookupError):
        os.killpg(proc.pid, signal.SIGKILL)
    proc.wait()


def _describe_exit(code: int, stderr: bytes) -> str:
    if code in (-signal.SIGXCPU, -signal.SIGKILL, 128 + signal.SIGXCPU):
        return "The benchmark was stopped by the CPU time limit."
    if b"MemoryError" in stderr:
        return "The benchmark ran out of its memory limit."
    if code < 0:
        return f"The benchmark process was killed by signal {-code}."
    return f"The benchmark process exited with status {code}."
