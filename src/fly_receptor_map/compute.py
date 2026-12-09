"""Hardware detection and parallel execution helpers.

Strategy (see notes/decisions.md):
- CPU: parallelise over independent units (simulation trials, conditions, shuffles of a null
  model) with one *process* per core and one BLAS/OpenMP/numba thread per process, so 4 cores
  give ~4x and threads do not oversubscribe. `n_workers()` also caps the worker count by free RAM.
- GPU: use it only for work that is shown to be faster there (e.g. batched linear algebra in
  PyTorch) and only after the GPU code is validated against the CPU reference. `torch_device()`
  returns "cuda" when a GPU is usable, else "cpu", so the same code runs on both.
- Seeds: per-task seeds come from `task_seeds(base_seed, n)` (numpy SeedSequence), never from the clock.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Callable, Iterable, Sequence
from typing import Any

import numpy as np

_THREAD_VARS = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "NUMBA_NUM_THREADS",
)


# ----------------------------------------------------------------------------- CPU / RAM
def available_cpus() -> int:
    """Cores this process may use (respects cgroup/affinity limits). Override with FRM_N_JOBS."""
    if os.environ.get("FRM_N_JOBS"):
        return max(1, int(os.environ["FRM_N_JOBS"]))
    try:
        return len(os.sched_getaffinity(0))
    except AttributeError:  # non-Linux
        return os.cpu_count() or 1


def available_ram_gb() -> float | None:
    """MemAvailable from /proc/meminfo in GB, or None if unknown."""
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) / 1024**2
    except OSError:
        pass
    return None


def n_workers(mem_per_worker_gb: float | None = None, max_workers: int | None = None) -> int:
    """Number of parallel worker processes: all cores, reduced if RAM per worker would not fit."""
    n = available_cpus()
    if max_workers is not None:
        n = min(n, max_workers)
    ram = available_ram_gb()
    if mem_per_worker_gb and ram is not None:
        n = min(n, max(1, int(ram // mem_per_worker_gb)))
    return max(1, n)


def single_thread_env() -> dict[str, str]:
    """Environment variables that pin numeric libraries to one thread (for worker processes)."""
    return {v: "1" for v in _THREAD_VARS}


def set_single_thread() -> None:
    """Call at the start of a worker process (before importing numpy-heavy libraries if possible)."""
    os.environ.update(single_thread_env())


def task_seeds(base_seed: int, n: int) -> list[int]:
    """Independent, reproducible 32-bit seeds for n parallel tasks derived from base_seed."""
    children = np.random.SeedSequence(base_seed).spawn(n)
    return [int(c.generate_state(1, dtype=np.uint32)[0]) for c in children]


def parallel_map(
    func: Callable[..., Any],
    items: Iterable[Any] | Sequence[Any],
    n_jobs: int | None = None,
    mem_per_worker_gb: float | None = None,
    verbose: int = 5,
) -> list[Any]:
    """Run func(item) for each item in separate processes (joblib/loky), preserving order.

    Worker processes get one thread each for BLAS/OpenMP/numba to avoid oversubscription.
    """
    from joblib import Parallel, delayed, parallel_config

    items = list(items)
    if n_jobs is None:
        n_jobs = n_workers(mem_per_worker_gb)
    n_jobs = max(1, min(n_jobs, len(items) or 1))
    if n_jobs == 1:
        return [func(x) for x in items]
    with parallel_config(backend="loky", inner_max_num_threads=1):
        return Parallel(n_jobs=n_jobs, verbose=verbose)(delayed(func)(x) for x in items)


class MemSampler:
    """Context manager: samples system RAM in use (MemTotal - MemAvailable) every `interval` s; .peak_gb."""

    def __init__(self, interval: float = 2.0):
        import threading

        self.interval, self.peak_gb, self._stop = interval, 0.0, threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def _used(self) -> float:
        info = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, v = line.split(":", 1)
                info[k] = int(v.split()[0])
        return (info["MemTotal"] - info["MemAvailable"]) / 1024**2

    def _loop(self):
        while not self._stop.is_set():
            try:
                self.peak_gb = max(self.peak_gb, self._used())
            except OSError:
                return
            self._stop.wait(self.interval)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join()


# ----------------------------------------------------------------------------- GPU
def gpu_info() -> list[dict[str, str]]:
    """GPUs reported by nvidia-smi (empty list if none or nvidia-smi is missing)."""
    if not shutil.which("nvidia-smi"):
        return []
    try:
        out = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader",
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return []
    gpus = []
    for line in out.strip().splitlines():
        name, mem, driver = (s.strip() for s in line.split(","))
        gpus.append({"name": name, "memory_total": mem, "driver": driver})
    return gpus


def torch_device(prefer_gpu: bool = True) -> str:
    """'cuda' if PyTorch can use a GPU (and prefer_gpu), else 'cpu'. Never raises if torch is absent."""
    if not prefer_gpu:
        return "cpu"
    try:
        import torch
    except ImportError:
        return "cpu"
    return "cuda" if torch.cuda.is_available() else "cpu"


# ----------------------------------------------------------------------------- brian2
def configure_brian2(target: str = "cython", cache_dir: str | None = None) -> None:
    """Set brian2 code generation; 'cython' compiles once per process and then runs fast."""
    from brian2 import prefs

    prefs.codegen.target = target
    if cache_dir:
        prefs.codegen.runtime.cython.cache_dir = cache_dir


def hardware_summary() -> dict[str, Any]:
    """Short description of the machine, stored with every run."""
    import platform

    model = None
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.startswith("model name"):
                    model = line.split(":", 1)[1].strip()
                    break
    except OSError:
        pass
    total = None
    try:
        with open("/proc/meminfo") as f:
            total = int(f.readline().split()[1]) / 1024**2
    except (OSError, ValueError, IndexError):
        pass
    return {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpu_model": model,
        "cpus_usable": available_cpus(),
        "ram_total_gb": round(total, 1) if total else None,
        "ram_available_gb": round(available_ram_gb() or 0, 1),
        "gpus": gpu_info(),
        "torch_device": torch_device(),
        "on_kaggle": bool(os.environ.get("KAGGLE_KERNEL_RUN_TYPE")),
    }
