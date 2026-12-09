"""Wrapper vs. original Shiu et al. code on a small TOY network (test fixture only, not research data).

Requires the original model.py (data/raw/shiu_model, or FRM_SHIU_DIR); skipped otherwise.
"""

import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from fly_receptor_map import model as M
from fly_receptor_map.config import RAW_DIR
from fly_receptor_map.shiu_original import run_original_trials

SHIU_DIR = Path(os.environ.get("FRM_SHIU_DIR", RAW_DIR / "shiu_model"))
pytestmark = pytest.mark.skipif(not (SHIU_DIR / "model.py").exists(), reason="original Shiu model.py not downloaded")


@pytest.fixture(scope="module")
def toy(tmp_path_factory):
    rng = np.random.default_rng(0)
    n, m = 60, 900
    d = tmp_path_factory.mktemp("toy")
    ids = 720575940600000000 + np.arange(n)
    pd.DataFrame({"Completed": True}, index=pd.Index(ids)).to_csv(d / "comp.csv")
    pre, post = rng.integers(0, n, m), rng.integers(0, n, m)
    keep = pre != post
    w = rng.integers(1, 12, keep.sum()) * np.where(rng.random(keep.sum()) < 0.75, 1, -1)
    pd.DataFrame({"Presynaptic_Index": pre[keep], "Postsynaptic_Index": post[keep], "Excitatory x Connectivity": w}).to_parquet(d / "con.parquet")
    return d / "comp.csv", d / "con.parquet", ids


def _sorted(i, t):
    o = np.lexsort((i, t))
    return i[o], t[o]


def test_unit_multipliers_identical_to_original(toy):
    comp, con, ids = toy
    exc = list(ids[:5])
    seeds = [11, 12]
    orig = run_original_trials(SHIU_DIR, comp, con, list(range(5)), 150.0, seeds, n_jobs=2, t_run_ms=200)
    mdl = M.ShiuModel(comp, con)
    res = M.simulate(mdl, M.Condition(exc=exc, rate_hz=150.0), n_trials=2, seed=0, n_jobs=1, trial_seeds=seeds, t_run_ms=200)
    assert len(res.spikes) > 50
    for k, o in enumerate(orig):
        s = res.spikes[res.spikes.trial == k]
        a, b = _sorted(o["i"], o["t"]), _sorted(s.i.to_numpy(), s.t.to_numpy())
        assert np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1])


def test_multipliers_change_activity(toy):
    comp, con, ids = toy
    mdl = M.ShiuModel(comp, con)
    exc = list(ids[:5])
    base = M.simulate(mdl, M.Condition(exc=exc, rate_hz=150.0), 2, seed=3, n_jobs=1, t_run_ms=200)
    deaf = np.ones(mdl.n)
    deaf[5:] = 0.0  # all non-stimulated neurons ignore synaptic input
    r = M.simulate(mdl, M.Condition(exc=exc, rate_hz=150.0, gain=deaf), 2, seed=3, n_jobs=1, t_run_ms=200)
    assert set(r.spikes.i) <= set(range(5)) and len(base.spikes[base.spikes.i >= 5]) > 0
    hi = np.full(mdl.n, 3.0)  # threshold gap x3: less activity
    r2 = M.simulate(mdl, M.Condition(exc=exc, rate_hz=150.0, threshold_mult=hi), 2, seed=3, n_jobs=1, t_run_ms=200)
    assert len(r2.spikes) < len(base.spikes)
