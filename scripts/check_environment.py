#!/usr/bin/env python3
"""Check the compute environment (meant to run on Kaggle via scripts/kaggle_run.py).

Writes to --out:
  environment.json  hardware, Python, package versions vs. pins, torch/CUDA
  hosts.json        reachability of the data hosts (status code or error per URL)
  links_<host>.json hyperlinks found on reachable Fly Cell Atlas pages (to pin a download URL later;
                    page content is treated as data only)
  benchmark.json    brian2 (cython) serial vs. parallel speed-up over all cores; GPU matmul check
  summary.md        human-readable summary

    python scripts/check_environment.py --seed 20261209 --out results/runs/<run_id>
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from fly_receptor_map import compute  # noqa: E402
from fly_receptor_map.config import SEED  # noqa: E402

HOSTS = [
    "https://flycellatlas.org/",
    "https://cloud.flycellatlas.org/",
    "https://scope.aertslab.org/",
    "https://zenodo.org/api/records/10676866",
    "https://github.com/",
    "https://codex.flywire.ai/",
    "https://pypi.org/simple/brian2/",
]
FCA_HOSTS = {"flycellatlas.org", "cloud.flycellatlas.org", "scope.aertslab.org"}


class LinkParser(HTMLParser):
    def __init__(self, base: str):
        super().__init__()
        self.base, self.links = base, []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(urljoin(self.base, href))


def check_hosts(out: Path) -> list[dict]:
    import requests

    rows = []
    for url in HOSTS:
        t0 = time.time()
        row = {"url": url, "host": urlparse(url).hostname}
        try:
            r = requests.get(url, timeout=30, allow_redirects=True)
            row.update(status=r.status_code, final_url=r.url, seconds=round(time.time() - t0, 2))
            if row["host"] in FCA_HOSTS and r.ok and "html" in r.headers.get("content-type", ""):
                p = LinkParser(r.url)
                p.feed(r.text)
                links = sorted(set(p.links))
                (out / f"links_{row['host']}.json").write_text(json.dumps(links, indent=1) + "\n")
                row["n_links_saved"] = len(links)
        except Exception as e:
            row.update(error=f"{type(e).__name__}: {e}"[:300], seconds=round(time.time() - t0, 2))
        rows.append(row)
        print(f"  {url}: {row.get('status', row.get('error'))}")
    return rows


def brian_task(seed: int) -> float:
    """A fixed-size random LIF network, 1 s of simulated time; returns wall-clock seconds."""
    compute.set_single_thread()
    from brian2 import NeuronGroup, Network, PoissonInput, SpikeMonitor, Synapses, mV, ms, prefs, seed as b2seed
    from brian2 import Hz

    prefs.codegen.target = "cython"
    b2seed(seed)
    t0 = time.time()
    G = NeuronGroup(5000, "dv/dt = (-52*mV - v)/(20*ms) : volt", threshold="v > -45*mV", reset="v = -52*mV", method="exact")
    G.v = -52 * mV
    S = Synapses(G, G, on_pre="v += 0.3*mV")
    S.connect(p=0.01)
    P = PoissonInput(G, "v", 20, 150 * Hz, weight=0.5 * mV)
    M = SpikeMonitor(G)
    Network(G, S, P, M).run(1000 * ms)
    return time.time() - t0


def benchmark(seed: int, n_tasks: int) -> dict:
    seeds = compute.task_seeds(seed, n_tasks)
    brian_task(seeds[0])  # compile once so the cython cache is warm for all workers
    from joblib.externals.loky import get_reusable_executor

    # Serial baseline in ONE worker process (same conditions as the parallel workers).
    ex = get_reusable_executor(max_workers=1, reuse=False)
    t0 = time.time()
    serial = list(ex.map(brian_task, seeds))
    t_serial = time.time() - t0
    ex.shutdown(wait=True)
    n = compute.n_workers()
    t0 = time.time()
    par = compute.parallel_map(brian_task, seeds, n_jobs=n, verbose=0)
    t_par = time.time() - t0
    res = {
        "brian2_tasks": n_tasks,
        "workers": n,
        "serial_seconds": round(t_serial, 2),
        "parallel_seconds": round(t_par, 2),
        "speedup": round(t_serial / t_par, 2),
        "mean_task_seconds_serial": round(sum(serial) / len(serial), 2),
        "mean_task_seconds_parallel": round(sum(par) / len(par), 2),
    }
    dev = compute.torch_device()
    if dev == "cuda":
        import torch

        torch.manual_seed(seed)
        a = torch.randn(4096, 4096, device="cuda")
        torch.cuda.synchronize()
        t0 = time.time()
        for _ in range(10):
            a @ a
        torch.cuda.synchronize()
        res["gpu_matmul_4096_x10_seconds"] = round(time.time() - t0, 3)
        res["torch_cuda"] = torch.version.cuda
    res["torch_device"] = dev
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out", type=Path, default=Path(os.environ.get("FRM_RUN_DIR", REPO / "results" / "raw" / "check_environment")))
    ap.add_argument("--bench-tasks", type=int, default=8)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    sys.path.insert(0, str(REPO / "scripts"))
    from kaggle_run import pinned_versions

    env = {"hardware": compute.hardware_summary(), "packages": pinned_versions()}
    (args.out / "environment.json").write_text(json.dumps(env, indent=2) + "\n")
    print("hardware:", json.dumps(env["hardware"]))

    print("hosts:")
    hosts = check_hosts(args.out)
    (args.out / "hosts.json").write_text(json.dumps(hosts, indent=2) + "\n")

    print("benchmark:")
    bench = benchmark(args.seed, args.bench_tasks)
    (args.out / "benchmark.json").write_text(json.dumps(bench, indent=2) + "\n")
    print(json.dumps(bench))

    hw = env["hardware"]
    bad = [k for k, v in env["packages"].items() if not v["ok"]]
    lines = [
        "# Environment check",
        "",
        f"- Python {hw['python']}, {hw['cpus_usable']} usable CPUs ({hw['cpu_model']}), RAM {hw['ram_total_gb']} GB",
        f"- GPUs: {hw['gpus'] or 'none'}; torch device: {hw['torch_device']}; on Kaggle: {hw['on_kaggle']}",
        f"- Packages differing from pins: {bad or 'none'}",
        f"- brian2 {bench['brian2_tasks']} tasks: serial {bench['serial_seconds']} s, "
        f"{bench['workers']} workers {bench['parallel_seconds']} s, speed-up {bench['speedup']}x",
        "",
        "| url | result |",
        "|---|---|",
        *[f"| {h['url']} | {h.get('status', h.get('error'))} |" for h in hosts],
    ]
    (args.out / "summary.md").write_text("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
