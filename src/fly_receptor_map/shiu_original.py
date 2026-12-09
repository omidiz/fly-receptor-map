"""Run the ORIGINAL Shiu et al. model code (data/raw/shiu_model/model.py), for equivalence checks.

Each call runs in a fresh process (spawn, one task per process). This is how the original code behaves
in its own parallel trials, and it keeps brian2 auto-names and the random-number stream comparable.
"""

from __future__ import annotations

import concurrent.futures as cf
import importlib.util
import multiprocessing as mp
import resource
import time
from pathlib import Path

import numpy as np


def load_original(shiu_dir: Path):
    spec = importlib.util.spec_from_file_location("shiu_original_model", Path(shiu_dir) / "model.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _one(args) -> dict:
    shiu_dir, path_comp, path_con, exc_idx, rate_hz, seed, target, t_run_ms = args
    import brian2
    from brian2 import Hz, ms, second

    brian2.prefs.codegen.target = target
    orig = load_original(shiu_dir)
    params = dict(orig.default_params)
    params["r_poi"] = rate_hz * Hz
    if t_run_ms is not None:
        params["t_run"] = t_run_ms * ms
    brian2.seed(seed)
    t0 = time.time()
    # original run_trial(): builds the network from the files, adds Poisson input, runs t_run
    neu, syn, spk = orig.create_model(path_comp, path_con, params)
    t_build = time.time() - t0
    pois, neu = orig.poi(neu, exc_idx, [], params)
    syn = orig.silence([], syn)
    net = brian2.Network(neu, syn, spk, *pois)
    t1 = time.time()
    net.run(duration=params["t_run"])
    return {
        "seed": seed,
        "i": np.asarray(spk.i[:], dtype=np.int64),
        "t": np.asarray(spk.t[:] / second, dtype=np.float64),
        "build_s": t_build,
        "run_s": time.time() - t1,
        "maxrss_gb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**2,
    }


def run_original_trials(shiu_dir, path_comp, path_con, exc_idx, rate_hz, seeds, n_jobs=4, target="cython", t_run_ms=None):
    """One fresh process per trial; returns a list of dicts (spike indices/times, timing, memory)."""
    ctx = mp.get_context("spawn")
    args = [(str(shiu_dir), str(path_comp), str(path_con), list(exc_idx), rate_hz, s, target, t_run_ms) for s in seeds]
    with cf.ProcessPoolExecutor(max_workers=n_jobs, mp_context=ctx, max_tasks_per_child=1) as ex:
        return list(ex.map(_one, args))
