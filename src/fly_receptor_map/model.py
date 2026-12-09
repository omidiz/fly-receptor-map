"""Wrapper around the Shiu et al. (2024) whole-brain LIF model with per-neuron modulation.

The network, equations and constants are those of `model.py` in
github.com/philshiu/Drosophila_brain_model (commit 91bdd1e, downloaded to data/raw/shiu_model).
Two per-neuron multipliers are added, chosen so that with all multipliers equal to 1 the
simulation is arithmetically identical to the original code. This is tested by
scripts/reproduce_shiu_mn9.py (`equivalence` step) against the original implementation, using the same seeds.

gain[i]           Multiplies every synaptic input that neuron i receives (on_pre: g_post += w * gain_post)
                  and the weight of the Poisson stimulus that drives neuron i (if it is stimulated).
                  gain = 0 makes a neuron deaf to input; gain > 1 amplifies its input.
threshold_mult[i] Scales the distance from rest to threshold:
                  v_th_i = v_0 + threshold_mult[i] * (v_th - v_0).
                  1 gives the original -45 mV; < 1 lowers the threshold (more excitable).
                  Where threshold_mult == 1, v_th_i is set to exactly v_th (no rounding).

Performance: each worker process builds the network once per condition (stimulus set, rates,
silenced neurons, multipliers) and reuses it across trials with Network.store()/restore().
Each trial is seeded with brian2.seed(trial_seed) right before it runs.
"""

from __future__ import annotations

import gc
import hashlib
import json
import resource
import time
from dataclasses import dataclass, field
from pathlib import Path
from textwrap import dedent
from typing import Any

import numpy as np
import pandas as pd

from . import compute
from .config import RAW_DIR

SHIU_DIR = RAW_DIR / "shiu_model"
VERSIONS = {
    "630": ("2023_03_23_completeness_630_final.csv", "2023_03_23_connectivity_630_final.parquet"),
    "783": ("Completeness_783.csv", "Connectivity_783.parquet"),
}


def default_params() -> dict[str, Any]:
    """Constants and equations copied from model.py of the Shiu et al. repository (commit 91bdd1e)."""
    from brian2 import Hz, mV, ms

    return {
        "t_run": 1000 * ms,
        "n_run": 30,
        "v_0": -52 * mV,
        "v_rst": -52 * mV,
        "v_th": -45 * mV,
        "t_mbr": 20 * ms,
        "tau": 5 * ms,
        "t_rfc": 2.2 * ms,
        "t_dly": 1.8 * ms,
        "w_syn": 0.275 * mV,
        "r_poi": 150 * Hz,
        "r_poi2": 0 * Hz,
        "f_poi": 250,
        "eqs": dedent(
            """
            dv/dt = (v_0 - v + g) / t_mbr : volt (unless refractory)
            dg/dt = -g / tau               : volt (unless refractory)
            rfc                            : second
            """
        ),
        "eq_th": "v > v_th",
        "eq_rst": "v = v_rst; w = 0; g = 0 * mV",
    }


# Added to the original equations; parameters only, so the state update is unchanged.
_EXTRA_EQS = """
gain   : 1 (constant)
v_th_i : volt (constant)
"""


def data_paths(version: str, shiu_dir: Path | None = None) -> tuple[Path, Path]:
    d = Path(shiu_dir) if shiu_dir else SHIU_DIR
    comp, con = VERSIONS[version]
    return d / comp, d / con


@dataclass
class Condition:
    """One stimulation/perturbation condition (everything that requires rebuilding the network)."""

    exc: list[int]                       # FlyWire IDs driven by Poisson input at rate_hz
    rate_hz: float
    exc2: list[int] = field(default_factory=list)  # second stimulus set at rate2_hz
    rate2_hz: float = 0.0
    silence: list[int] = field(default_factory=list)  # outgoing synapses set to 0 (as in the original)
    gain: np.ndarray | None = None        # per neuron (model order), default 1
    threshold_mult: np.ndarray | None = None  # per neuron, default 1

    def key(self) -> str:
        h = hashlib.sha1()
        h.update(json.dumps([[int(x) for x in self.exc], [int(x) for x in self.exc2], [int(x) for x in self.silence],
                             float(self.rate_hz), float(self.rate2_hz)]).encode())
        for arr in (self.gain, self.threshold_mult):
            h.update(b"|none" if arr is None else b"|" + np.ascontiguousarray(arr, dtype=np.float64).tobytes())
        return h.hexdigest()


class ShiuModel:
    """Loads one connectome version and builds modulated brian2 networks."""

    def __init__(self, path_comp: Path, path_con: Path, params: dict | None = None):
        self.path_comp, self.path_con = Path(path_comp), Path(path_con)
        self.params = params or default_params()
        df_comp = pd.read_csv(self.path_comp, index_col=0)
        df_con = pd.read_parquet(self.path_con)
        self.flyids = df_comp.index.to_numpy()
        self.flyid2i = {f: i for i, f in enumerate(self.flyids)}
        self.pre = df_con["Presynaptic_Index"].to_numpy()
        self.post = df_con["Postsynaptic_Index"].to_numpy()
        self.weights = df_con["Excitatory x Connectivity"].to_numpy()
        self.n = len(self.flyids)

    @classmethod
    def from_version(cls, version: str, shiu_dir: Path | None = None, params: dict | None = None) -> "ShiuModel":
        return cls(*data_paths(version, shiu_dir), params=params)

    def idx(self, flyids) -> list[int]:
        missing = [f for f in flyids if f not in self.flyid2i]
        if missing:
            raise KeyError(f"FlyWire IDs not in {self.path_comp.name}: {missing}")
        return [self.flyid2i[f] for f in flyids]

    # ------------------------------------------------------------------ network
    def build(self, cond: Condition):
        """Return (Network, NeuronGroup, Synapses, SpikeMonitor) for a condition."""
        from brian2 import Hz, Network, NeuronGroup, PoissonInput, SpikeMonitor, Synapses, ms, volt

        p = self.params
        gain = np.ones(self.n) if cond.gain is None else np.asarray(cond.gain, dtype=float)
        tm = np.ones(self.n) if cond.threshold_mult is None else np.asarray(cond.threshold_mult, dtype=float)
        if gain.shape != (self.n,) or tm.shape != (self.n,):
            raise ValueError("gain and threshold_mult need one value per neuron")
        v0, vth = float(p["v_0"] / volt), float(p["v_th"] / volt)
        vth_i = np.where(tm == 1.0, vth, v0 + tm * (vth - v0))

        neu = NeuronGroup(
            N=self.n,
            model=p["eqs"] + _EXTRA_EQS,
            method="linear",
            threshold="v > v_th_i",
            reset=p["eq_rst"],
            refractory="rfc",
            name="default_neurons",
            namespace=p,
        )
        neu.v = p["v_0"]
        neu.g = 0
        neu.rfc = p["t_rfc"]
        neu.gain = gain
        neu.v_th_i = vth_i * volt

        syn = Synapses(neu, neu, "w : volt", on_pre="g += w * gain_post", delay=p["t_dly"], name="default_synapses")
        syn.connect(i=self.pre, j=self.post)
        syn.w = self.weights * p["w_syn"]  # same expression as the original create_model()
        if cond.silence:  # as the original silence(): zero all outgoing synapses of these neurons
            w = np.asarray(syn.w[:] / volt).copy()
            w[np.isin(self.pre, self.idx(cond.silence))] = 0.0
            syn.w = w * volt

        # Same creation order and auto-names as the original poi(), so the random-number stream matches.
        pois = []
        for ids, rate in ((cond.exc, cond.rate_hz), (cond.exc2, cond.rate2_hz)):
            for i in self.idx(ids):
                weight = p["w_syn"] * p["f_poi"]
                if gain[i] != 1.0:
                    weight = weight * gain[i]
                pois.append(PoissonInput(target=neu[i], target_var="v", N=1, rate=rate * Hz, weight=weight))
                neu[i].rfc = 0 * ms
        spk = SpikeMonitor(neu)
        net = Network(neu, syn, spk, *pois)
        return net, neu, syn, spk


# ---------------------------------------------------------------------- parallel trials
_WORKER: dict[str, Any] = {}


def _get_model(path_comp: str, path_con: str) -> ShiuModel:
    key = (path_comp, path_con)
    if _WORKER.get("model_key") != key:
        _WORKER.clear()
        _WORKER["model"] = ShiuModel(Path(path_comp), Path(path_con))
        _WORKER["model_key"] = key
    return _WORKER["model"]


def _run_chunk(task: dict) -> list[dict]:
    """Worker: run several trials of one condition, reusing one network."""
    compute.set_single_thread()
    import brian2
    from brian2 import ms, second

    brian2.prefs.codegen.target = task.get("target", "cython")
    t0 = time.time()
    model = _get_model(task["path_comp"], task["path_con"])
    cond: Condition = task["cond"]
    built = False
    if _WORKER.get("cond_key") != cond.key():
        for k in ("net", "neu", "syn", "spk"):
            _WORKER.pop(k, None)
        gc.collect()  # free old brian2 objects so auto-names (and the random stream order) match a fresh build
        net, neu, syn, spk = model.build(cond)
        net.store("init")
        _WORKER.update(net=net, neu=neu, syn=syn, spk=spk, cond_key=cond.key())
        built = True
    t_build = time.time() - t0
    net, syn, spk = _WORKER["net"], _WORKER["syn"], _WORKER["spk"]

    out = []
    for trial, seed in task["trials"]:
        t1 = time.time()
        net.restore("init")
        if task.get("shuffle_seed") is not None:
            rng = np.random.default_rng(task["shuffle_seed"])
            syn.w = rng.permutation(model.weights) * model.params["w_syn"]
        brian2.seed(seed)
        net.run(model.params["t_run"] if task.get("t_run_ms") is None else task["t_run_ms"] * ms)
        i_arr = np.asarray(spk.i[:], dtype=np.int64)
        if task.get("counts_only"):  # e.g. shuffled networks, which can be very active
            counts = np.bincount(i_arr, minlength=model.n)
            i_arr = np.flatnonzero(counts)
            t_arr = counts[i_arr].astype(float)
        else:
            t_arr = np.asarray(spk.t[:] / second, dtype=np.float64)
        out.append(
            {
                "trial": trial,
                "seed": seed,
                "shuffle_seed": task.get("shuffle_seed"),
                "i": i_arr,
                "t": t_arr,  # spike times, or spike counts per neuron if counts_only
                "run_s": time.time() - t1,
                "build_s": t_build if built else 0.0,
                "maxrss_gb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**2,
            }
        )
        built, t_build = False, 0.0
    return out


@dataclass
class SimResult:
    flyids: np.ndarray            # model order
    n_trials: int
    t_run_s: float
    spikes: pd.DataFrame          # columns: trial, i, flywire_id, t
    timing: pd.DataFrame          # per trial: run_s, build_s, maxrss_gb, seed

    def rates(self) -> pd.DataFrame:
        """Mean and std (over trials, zeros included) of the firing rate of every neuron that spiked."""
        c = self.spikes.groupby(["flywire_id", "trial"]).size().unstack(fill_value=0)
        c = c.reindex(columns=range(self.n_trials), fill_value=0) / self.t_run_s
        return pd.DataFrame({"rate_hz": c.mean(axis=1), "std_hz": c.std(axis=1, ddof=0), "frac_trials_active": (c > 0).mean(axis=1)})

    def rate_of(self, flyid: int) -> np.ndarray:
        per = self.spikes[self.spikes.flywire_id == flyid].groupby("trial").size()
        return per.reindex(range(self.n_trials), fill_value=0).to_numpy() / self.t_run_s


def simulate(
    model: ShiuModel,
    cond: Condition,
    n_trials: int,
    seed: int,
    n_jobs: int | None = None,
    mem_per_worker_gb: float = 5.0,
    shuffle_seed: int | None = None,
    target: str = "cython",
    t_run_ms: float | None = None,
    trial_seeds: list[int] | None = None,
) -> SimResult:
    """Run n_trials of one condition in parallel.

    Trial k uses task_seeds(seed, n_trials)[k], or trial_seeds[k] if given.
    """
    seeds = list(trial_seeds) if trial_seeds is not None else compute.task_seeds(seed, n_trials)
    if len(seeds) != n_trials:
        raise ValueError("trial_seeds must have n_trials entries")
    n_jobs = n_jobs or compute.n_workers(mem_per_worker_gb)
    n_jobs = max(1, min(n_jobs, n_trials))
    trials = list(enumerate(seeds))
    chunks = [trials[k::n_jobs] for k in range(n_jobs)]
    tasks = [
        {"path_comp": str(model.path_comp), "path_con": str(model.path_con), "cond": cond, "trials": ch,
         "shuffle_seed": shuffle_seed, "target": target, "t_run_ms": t_run_ms}
        for ch in chunks if ch
    ]
    res = [r for chunk in compute.parallel_map(_run_chunk, tasks, n_jobs=n_jobs, verbose=0) for r in chunk]
    res.sort(key=lambda r: r["trial"])
    rows_i = np.concatenate([r["i"] for r in res]) if res else np.array([], dtype=np.int64)
    rows_trial = np.concatenate([np.full(len(r["i"]), r["trial"]) for r in res]) if res else np.array([], dtype=int)
    rows_t = np.concatenate([r["t"] for r in res]) if res else np.array([])
    spikes = pd.DataFrame({"trial": rows_trial, "i": rows_i, "flywire_id": model.flyids[rows_i], "t": rows_t})
    timing = pd.DataFrame([{k: r[k] for k in ("trial", "seed", "run_s", "build_s", "maxrss_gb")} for r in res])
    from brian2 import second

    t_run = t_run_ms / 1000 if t_run_ms is not None else float(model.params["t_run"] / second)
    return SimResult(model.flyids, n_trials, t_run, spikes, timing)


def simulate_shuffles(
    model: ShiuModel,
    cond: Condition,
    shuffle_seeds: list[int],
    trial_seeds: list[int],
    n_jobs: int | None = None,
    mem_per_worker_gb: float = 5.0,
    target: str = "cython",
) -> list[dict]:
    """Null model: one trial per weight permutation (connections kept, signed weights permuted).

    Returns per shuffle: shuffle_seed, seed, spike counts per active neuron (model index -> count), timing.
    """
    n_jobs = n_jobs or compute.n_workers(mem_per_worker_gb)
    tasks = [
        {"path_comp": str(model.path_comp), "path_con": str(model.path_con), "cond": cond, "trials": [(k, ts)],
         "shuffle_seed": ss, "target": target, "counts_only": True}
        for k, (ss, ts) in enumerate(zip(shuffle_seeds, trial_seeds))
    ]
    return [r for chunk in compute.parallel_map(_run_chunk, tasks, n_jobs=n_jobs, verbose=0) for r in chunk]
