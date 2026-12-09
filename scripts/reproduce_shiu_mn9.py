#!/usr/bin/env python3
"""Phase 2: reproduce Shiu et al. (2024) Fig. 1: sugar GRN activation drives MN9.

Subcommands (each writes to --out, default $FRM_RUN_DIR):

  equivalence  Original Shiu code vs. our wrapper (src/fly_receptor_map/model.py) with all multipliers = 1,
               same seeds -> spike trains must be identical. Also a positive control (gain 0 on MN9).
  sweep        Stimulate the paper's sugar GRNs at given rates, n trials each: MN9 rates (contra/ipsi),
               fraction of trials with MN9 firing, number of active neurons; per-neuron rates CSV.
               For v630 at 100 Hz, also compares with the authors' reference output shipped in the repo.
  shuffle      Null model: weights permuted across connections (as in the paper's shuffled-connectome
               control), one trial per permutation; fraction of permutations in which MN9 fires.

Paper values to compare against (Shiu et al. 2024, Nature, doi:10.1038/s41586-024-07763-9, full text):
  - "robust activation of MN9 in 100% of simulations when sugar-sensing neurons are activated at 100 Hz,
    only 1 of 100 shuffled simulations did"
  - "Of the 127,400 neurons modelled, ... 45 are predicted to respond to 10 Hz sugar GRN activation, and 455 to
    200 Hz"; activated = "greater than 0 Hz firing"
  - unilateral sugar GRN activation drives the contralateral MN9 more strongly than the ipsilateral MN9.

Examples:
  python scripts/reproduce_shiu_mn9.py equivalence --version 783 --rate 100 --n-seeds 4 --seed 20261209
  python scripts/reproduce_shiu_mn9.py sweep --version 630 --rates 10 100 200 --n-trials 30 --seed 20261209
  python scripts/reproduce_shiu_mn9.py shuffle --version 630 --rate 100 --n-shuffles 100 --seed 20261209
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from fly_receptor_map import compute  # noqa: E402
from fly_receptor_map import model as M  # noqa: E402
from fly_receptor_map.config import SEED  # noqa: E402
from fly_receptor_map.shiu_original import run_original_trials  # noqa: E402
from fly_receptor_map.shiu_ref import MN9, REFERENCE_100HZ, SUGAR_GRNS_630  # noqa: E402


def log(*a):
    print(*a, flush=True)


def sugar_ids(mdl: M.ShiuModel, version: str) -> tuple[list[int], list[int]]:
    present = [f for f in SUGAR_GRNS_630 if f in mdl.flyid2i]
    missing = [f for f in SUGAR_GRNS_630 if f not in mdl.flyid2i]
    return present, missing


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o)) + "\n")


def summarize_timing(t: pd.DataFrame) -> dict:
    return {
        "n_trials": int(len(t)),
        "run_s_mean": round(float(t.run_s.mean()), 2),
        "run_s_max": round(float(t.run_s.max()), 2),
        "build_s_total": round(float(t.build_s.sum()), 2),
        "builds": int((t.build_s > 0).sum()),
        "worker_peak_rss_gb_max": round(float(t.maxrss_gb.max()), 2),
    }


# ----------------------------------------------------------------------------- equivalence
def cmd_equivalence(a) -> int:
    path_comp, path_con = M.data_paths(a.version)
    mdl = M.ShiuModel(path_comp, path_con)
    exc, missing = sugar_ids(mdl, a.version)
    seeds = compute.task_seeds(a.seed, a.n_seeds)
    n_jobs = min(a.n_seeds, compute.n_workers(a.mem_per_worker_gb))
    log(f"equivalence: v{a.version}, {len(exc)} sugar GRNs (missing {missing}), {a.rate} Hz, seeds {seeds}, {n_jobs} workers")

    with compute.MemSampler() as mem_o:
        t0 = time.time()
        orig = run_original_trials(M.SHIU_DIR, path_comp, path_con, mdl.idx(exc), a.rate, seeds, n_jobs=n_jobs)
        wall_o = time.time() - t0
    log(f"  original: {wall_o:.1f} s wall")
    with compute.MemSampler() as mem_w:
        t0 = time.time()
        wr = M.simulate(mdl, M.Condition(exc=exc, rate_hz=a.rate), a.n_seeds, a.seed, n_jobs=n_jobs, trial_seeds=seeds)
        wall_w = time.time() - t0
    log(f"  wrapper : {wall_w:.1f} s wall")

    rows = []
    for k, o in enumerate(orig):
        s = wr.spikes[wr.spikes.trial == k]
        oo, ww = np.lexsort((o["i"], o["t"])), np.lexsort((s.i.to_numpy(), s.t.to_numpy()))
        same = np.array_equal(o["i"][oo], s.i.to_numpy()[ww]) and np.array_equal(o["t"][oo], s.t.to_numpy()[ww])
        mn9 = mdl.flyid2i[MN9[a.version]["contra"]]
        rows.append({
            "seed": seeds[k], "identical": bool(same),
            "n_spikes_original": int(len(o["i"])), "n_spikes_wrapper": int(len(s)),
            "mn9_contra_spikes_original": int((o["i"] == mn9).sum()), "mn9_contra_spikes_wrapper": int((s.i == mn9).sum()),
            "original_build_s": round(o["build_s"], 1), "original_run_s": round(o["run_s"], 1),
            "original_peak_rss_gb": round(o["maxrss_gb"], 2),
        })
        log(f"  seed {seeds[k]}: identical={same}  spikes {len(o['i'])} vs {len(s)}")

    # Positive control: gain 0 on the contralateral MN9 must silence it (same seeds).
    gain = np.ones(mdl.n)
    gain[mdl.flyid2i[MN9[a.version]["contra"]]] = 0.0
    pc = M.simulate(mdl, M.Condition(exc=exc, rate_hz=a.rate, gain=gain), a.n_seeds, a.seed, n_jobs=n_jobs, trial_seeds=seeds)
    pc_rate = pc.rate_of(MN9[a.version]["contra"])

    out = {
        "version": a.version, "rate_hz": a.rate, "seeds": seeds, "sugar_grns_used": len(exc), "sugar_grns_missing": missing,
        "all_identical": all(r["identical"] for r in rows), "trials": rows,
        "original": {"wall_s": round(wall_o, 1), "system_peak_ram_gb": round(mem_o.peak_gb, 2)},
        "wrapper": {"wall_s": round(wall_w, 1), "system_peak_ram_gb": round(mem_w.peak_gb, 2), **summarize_timing(wr.timing)},
        "positive_control_gain0_mn9_contra_rate_hz": pc_rate.tolist(),
    }
    write_json(a.out / f"equivalence_v{a.version}_{int(a.rate)}Hz.json", out)
    log(f"  all_identical={out['all_identical']}; positive control MN9 rates {pc_rate.tolist()}")
    return 0 if out["all_identical"] else 1


# ----------------------------------------------------------------------------- sweep
def reference_comparison(ours: M.SimResult, mdl: M.ShiuModel, out: Path) -> dict:
    ref_path = M.SHIU_DIR / REFERENCE_100HZ
    df = pd.read_parquet(ref_path)
    n_ref = int(df.trial.max()) + 1
    c = df.groupby(["flywire_id", "trial"]).size().unstack(fill_value=0).reindex(columns=range(n_ref), fill_value=0)
    ref_rate = c.mean(axis=1)  # 1 s trials -> Hz
    our = ours.rates()["rate_hz"]
    union = sorted(set(ref_rate.index) | set(our.index))
    a_, b_ = ref_rate.reindex(union, fill_value=0), our.reindex(union, fill_value=0)
    from scipy.stats import mannwhitneyu, pearsonr, spearmanr

    contra = MN9["630"]["contra"]
    ref_mn9 = c.loc[contra].to_numpy() if contra in c.index else np.zeros(n_ref)
    our_mn9 = ours.rate_of(contra)
    res = {
        "reference_file": REFERENCE_100HZ, "reference_trials": n_ref,
        "n_active_reference": int((ref_rate > 0).sum()), "n_active_ours": int((our > 0).sum()),
        "n_active_both": int(len(set(ref_rate[ref_rate > 0].index) & set(our[our > 0].index))),
        "jaccard_active": round(len(set(ref_rate.index) & set(our.index)) / len(union), 3),
        "pearson_r_rates": round(float(pearsonr(a_, b_)[0]), 4), "spearman_rho_rates": round(float(spearmanr(a_, b_)[0]), 4),
        "mn9_contra_reference_mean_sd": [round(float(ref_mn9.mean()), 2), round(float(ref_mn9.std()), 2)],
        "mn9_contra_ours_mean_sd": [round(float(our_mn9.mean()), 2), round(float(our_mn9.std()), 2)],
        "mn9_contra_mannwhitney_p": round(float(mannwhitneyu(ref_mn9, our_mn9).pvalue), 4),
    }
    pd.DataFrame({"reference_hz": a_, "ours_hz": b_}).to_csv(out / "reference_vs_ours_v630_100Hz.csv")
    return res


def cmd_sweep(a) -> int:
    mdl = M.ShiuModel.from_version(a.version)
    exc, missing = sugar_ids(mdl, a.version)
    ids = MN9[a.version]
    mdl.idx(list(ids.values()))  # fail early if an MN9 ID is absent
    log(f"sweep: v{a.version}, {mdl.n} neurons, {len(mdl.pre)} connections, {len(exc)} sugar GRNs (missing {missing})")
    summary_path = a.out / "mn9_summary.csv"
    rows = pd.read_csv(summary_path).to_dict("records") if summary_path.exists() else []
    timing_all = {}
    for rate in a.rates:
        with compute.MemSampler() as mem:
            t0 = time.time()
            r = M.simulate(mdl, M.Condition(exc=exc, rate_hz=rate), a.n_trials, a.seed, mem_per_worker_gb=a.mem_per_worker_gb)
            wall = time.time() - t0
        rates = r.rates()
        rates.to_csv(a.out / f"rates_v{a.version}_{int(rate)}Hz.csv")
        contra, ipsi = r.rate_of(ids["contra"]), r.rate_of(ids["ipsi"])
        stim = set(exc)
        active = set(rates.index[rates.rate_hz > 0])
        row = {
            "version": a.version, "rate_hz": rate, "n_trials": a.n_trials, "seed": a.seed, "n_sugar_grns": len(exc),
            "mn9_contra_mean_hz": round(float(contra.mean()), 2), "mn9_contra_sd_hz": round(float(contra.std()), 2),
            "mn9_ipsi_mean_hz": round(float(ipsi.mean()), 2), "mn9_ipsi_sd_hz": round(float(ipsi.std()), 2),
            "frac_trials_mn9_contra_active": round(float((contra > 0).mean()), 3),
            "n_active_incl_stimulated": len(active), "n_active_excl_stimulated": len(active - stim),
            "wall_s": round(wall, 1), "system_peak_ram_gb": round(mem.peak_gb, 2),
        }
        rows.append(row)
        timing_all[f"{int(rate)}Hz"] = summarize_timing(r.timing)
        r.timing.to_csv(a.out / f"timing_v{a.version}_{int(rate)}Hz.csv", index=False)
        log(f"  {rate} Hz: MN9 contra {row['mn9_contra_mean_hz']}±{row['mn9_contra_sd_hz']} Hz, ipsi {row['mn9_ipsi_mean_hz']} Hz, "
            f"active {row['n_active_incl_stimulated']} ({row['n_active_excl_stimulated']} excl. stim), {wall:.0f} s, peak RAM {mem.peak_gb:.1f} GB")
        pd.DataFrame(rows).to_csv(summary_path, index=False)
        if a.version == "630" and rate == 100:
            cmp_ = reference_comparison(r, mdl, a.out)
            write_json(a.out / "reference_comparison_v630_100Hz.json", cmp_)
            log(f"  reference comparison: {cmp_}")
    write_json(a.out / f"timing_v{a.version}.json", timing_all)
    return 0


# ----------------------------------------------------------------------------- shuffle
def cmd_shuffle(a) -> int:
    mdl = M.ShiuModel.from_version(a.version)
    exc, missing = sugar_ids(mdl, a.version)
    contra = mdl.flyid2i[MN9[a.version]["contra"]]
    seeds = compute.task_seeds(a.seed, 2 * a.n_shuffles)
    sh_seeds, tr_seeds = seeds[: a.n_shuffles], seeds[a.n_shuffles:]
    cond = M.Condition(exc=exc, rate_hz=a.rate)
    path = a.out / f"shuffle_v{a.version}_{int(a.rate)}Hz.csv"
    rows, batch = [], max(1, a.batch)
    log(f"shuffle: v{a.version}, {a.rate} Hz, {a.n_shuffles} permutations, batches of {batch}")
    with compute.MemSampler() as mem:
        t0 = time.time()
        for b in range(0, a.n_shuffles, batch):
            res = M.simulate_shuffles(mdl, cond, sh_seeds[b:b + batch], tr_seeds[b:b + batch], mem_per_worker_gb=a.mem_per_worker_gb)
            for r in res:
                counts = dict(zip(r["i"].tolist(), r["t"].tolist()))
                rows.append({"shuffle_seed": r["shuffle_seed"], "trial_seed": r["seed"], "mn9_contra_hz": counts.get(contra, 0.0),
                             "n_active": len(counts), "total_spikes": int(sum(counts.values())), "run_s": round(r["run_s"], 1),
                             "worker_peak_rss_gb": round(r["maxrss_gb"], 2)})
            pd.DataFrame(rows).to_csv(path, index=False)
            done = len(rows)
            log(f"  {done}/{a.n_shuffles} done, MN9 active in {sum(x['mn9_contra_hz'] > 0 for x in rows)}, {time.time() - t0:.0f} s")
    df = pd.DataFrame(rows)
    out = {"version": a.version, "rate_hz": a.rate, "n_shuffles": len(df), "sugar_grns_missing": missing,
           "n_mn9_contra_active": int((df.mn9_contra_hz > 0).sum()), "frac_mn9_contra_active": round(float((df.mn9_contra_hz > 0).mean()), 3),
           "median_n_active": float(df.n_active.median()), "wall_s": round(time.time() - t0, 1), "system_peak_ram_gb": round(mem.peak_gb, 2)}
    write_json(a.out / f"shuffle_summary_v{a.version}_{int(a.rate)}Hz.json", out)
    log(f"  {out}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("equivalence", "sweep", "shuffle"):
        p = sub.add_parser(name)
        p.add_argument("--version", choices=["630", "783"], required=True)
        p.add_argument("--seed", type=int, default=SEED)
        p.add_argument("--out", type=Path, default=Path(os.environ.get("FRM_RUN_DIR", REPO / "results" / "raw" / "phase2")))
        p.add_argument("--mem-per-worker-gb", type=float, default=5.0)
    sub.choices["equivalence"].add_argument("--rate", type=float, default=100.0)
    sub.choices["equivalence"].add_argument("--n-seeds", type=int, default=4)
    sub.choices["sweep"].add_argument("--rates", type=float, nargs="+", default=[100.0])
    sub.choices["sweep"].add_argument("--n-trials", type=int, default=30)
    sub.choices["shuffle"].add_argument("--rate", type=float, default=100.0)
    sub.choices["shuffle"].add_argument("--n-shuffles", type=int, default=100)
    sub.choices["shuffle"].add_argument("--batch", type=int, default=8)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    log(f"hardware: {json.dumps(compute.hardware_summary())}")
    return {"equivalence": cmd_equivalence, "sweep": cmd_sweep, "shuffle": cmd_shuffle}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
