#!/usr/bin/env python3
"""Run one job (jobs/<name>.yaml) and, with --push, commit its outputs back to GitHub.

Designed for Kaggle Notebooks (see notebooks/kaggle_runner.ipynb) but runs anywhere.

    python scripts/kaggle_run.py --job check_environment             # run only
    python scripts/kaggle_run.py --job check_environment --push      # run + commit + push
    python scripts/kaggle_run.py                                     # job named in jobs/next_job.txt

Job file format (jobs/<name>.yaml):

    name: check_environment
    description: one line
    data: [shiu_model, flywire_annotations]   # sources from scripts/download_data.py, fetched first
    accelerator: cpu                          # cpu | gpu (warns if gpu requested but none found)
    timeout_min: 60                           # per step
    seed: 20261209                            # optional; default fly_receptor_map.config.SEED
    steps:
      - python scripts/foo.py --seed {seed} --out {run_dir} --n-jobs {n_jobs}

Placeholders: {run_dir} {seed} {n_jobs} {repo}. Every run writes results/runs/<run_id>/ with
run.json (command, seed, git commit, hardware, package versions, exit codes, timings) and log.txt.
Files larger than --max-file-mb are not committed; they are moved to results/raw/<run_id>/
(git-ignored; on Kaggle they stay in the notebook's output) and listed in run.json.

Authentication for --push: the GITHUB_TOKEN environment variable (a fine-grained token with
"Contents: read and write" on this repository). It is passed to git as an HTTP header via
environment variables only: it is never written to .git/config, logs or run.json, and it is removed
from the environment of the job's own steps.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import time
from importlib import metadata
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
JOBS_DIR = REPO / "jobs"
RUNS_DIR = REPO / "results" / "runs"
RAW_DIR = REPO / "results" / "raw"


# ----------------------------------------------------------------------------- helpers
class Tee:
    """Write to the console and to a log file."""

    def __init__(self, path: Path):
        self.f = path.open("a", buffering=1)

    def __call__(self, msg: str = "") -> None:
        print(msg, flush=True)
        self.f.write(msg + "\n")


def git(*args: str, env: dict | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, env=env, check=check)


def git_auth_env(token: str | None) -> dict:
    """Environment for git with the token as an HTTP header (appended to any existing GIT_CONFIG_*)."""
    env = os.environ.copy()
    if not token:
        return env
    n = int(env.get("GIT_CONFIG_COUNT", "0") or 0)
    basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    env[f"GIT_CONFIG_KEY_{n}"] = "http.https://github.com/.extraheader"
    env[f"GIT_CONFIG_VALUE_{n}"] = f"AUTHORIZATION: basic {basic}"
    env["GIT_CONFIG_COUNT"] = str(n + 1)
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def redact(text: str, token: str | None) -> str:
    if token:
        text = text.replace(token, "***")
        text = text.replace(base64.b64encode(f"x-access-token:{token}".encode()).decode(), "***")
    return text


def pinned_versions() -> dict:
    """Installed version of every package pinned in requirements.txt, plus torch if present."""
    out = {}
    req = REPO / "requirements.txt"
    names = []
    for line in req.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if "==" in line:
            name, pin = line.split("==", 1)
            names.append((name.strip(), pin.strip()))
    for name, pin in names + [("torch", None)]:
        try:
            v = metadata.version(name)
        except metadata.PackageNotFoundError:
            v = None
        out[name] = {"installed": v, "pinned": pin, "ok": pin is None or v == pin}
    return out


def hardware() -> dict:
    try:
        sys.path.insert(0, str(REPO / "src"))
        from fly_receptor_map.compute import hardware_summary

        return hardware_summary()
    except Exception as e:  # never let reporting break the run
        return {"error": repr(e), "python": platform.python_version(), "cpus": os.cpu_count()}


def default_seed() -> int:
    try:
        sys.path.insert(0, str(REPO / "src"))
        from fly_receptor_map.config import SEED

        return SEED
    except Exception:
        return 20261209


def load_job(name: str) -> dict:
    import yaml

    path = JOBS_DIR / f"{name}.yaml"
    if not path.exists():
        sys.exit(f"job file not found: {path}")
    job = yaml.safe_load(path.read_text())
    job.setdefault("name", name)
    job.setdefault("steps", [])
    job.setdefault("data", [])
    job.setdefault("accelerator", "cpu")
    job.setdefault("timeout_min", 60)
    return job


def run_step(cmd: list[str], env: dict, log: Tee, timeout_s: float) -> int:
    """Run one command, streaming merged stdout/stderr to console + log. Returns exit code."""
    t0 = time.time()
    proc = subprocess.Popen(cmd, cwd=REPO, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    assert proc.stdout is not None
    try:
        for line in proc.stdout:
            log(line.rstrip("\n"))
            if time.time() - t0 > timeout_s:
                proc.kill()
                log(f"!! step exceeded timeout of {timeout_s / 60:.0f} min; killed")
                return 124
        return proc.wait()
    except KeyboardInterrupt:
        proc.kill()
        raise


# ----------------------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", default="", help="job name (jobs/<name>.yaml); default: jobs/next_job.txt")
    ap.add_argument("--push", action="store_true", help="commit results/runs/<run_id> and push")
    ap.add_argument("--branch", default=None, help="branch to push to (default: current branch)")
    ap.add_argument("--max-file-mb", type=float, default=50.0, help="larger files are not committed")
    ap.add_argument("--seed", type=int, default=None, help="override the job's seed")
    args = ap.parse_args(argv)

    job_name = args.job.strip() or (JOBS_DIR / "next_job.txt").read_text().split()[0]
    job = load_job(job_name)
    seed = args.seed if args.seed is not None else int(job.get("seed", default_seed()))

    token = os.environ.get("GITHUB_TOKEN") or None
    if args.push and not token:
        sys.exit("--push needs the GITHUB_TOKEN environment variable (Kaggle: Add-ons > Secrets).")

    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + re.sub(r"\W+", "-", job["name"])
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    log = Tee(run_dir / "log.txt")

    commit = git("rev-parse", "HEAD").stdout.strip()
    branch = args.branch or git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    dirty = git("status", "--porcelain", "--untracked-files=no").stdout.strip()

    hw = hardware()
    n_jobs = hw.get("cpus_usable") or os.cpu_count() or 1
    log(f"== run {run_id}  job={job['name']}  commit={commit[:10]}  branch={branch}  seed={seed}")
    log(f"== hardware: {json.dumps(hw)}")
    if job["accelerator"] == "gpu" and not hw.get("gpus"):
        log("!! job asks for a GPU but none was found (Kaggle: Settings > Accelerator)")

    # Environment for the job's steps: no token, unbuffered output, run metadata.
    step_env = {k: v for k, v in os.environ.items() if k != "GITHUB_TOKEN"}
    step_env.update(
        {
            "PYTHONUNBUFFERED": "1",
            "PYTHONHASHSEED": "0",
            "FRM_RUN_DIR": str(run_dir),
            "FRM_RUN_ID": run_id,
            "FRM_SEED": str(seed),
            "FRM_N_JOBS": str(n_jobs),
        }
    )
    subs = {"run_dir": str(run_dir), "seed": str(seed), "n_jobs": str(n_jobs), "repo": str(REPO)}

    steps = []
    if job["data"]:
        steps.append([sys.executable, "scripts/download_data.py", "--only", *job["data"]])
    for s in job["steps"]:
        cmd = shlex.split(s.format(**subs))
        if cmd and cmd[0] == "python":
            cmd[0] = sys.executable
        steps.append(cmd)

    record = {
        "run_id": run_id,
        "job": job,
        "seed": seed,
        "git_commit": commit,
        "git_branch": branch,
        "git_dirty_tracked_files": dirty.splitlines(),
        "started_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "hardware": hw,
        "packages": pinned_versions(),
        "steps": [],
    }
    bad = {k: v for k, v in record["packages"].items() if not v["ok"]}
    if bad:
        log(f"!! packages differ from requirements.txt pins: {bad}")

    exit_code = 0
    t_run = time.time()
    limit = args.max_file_mb * 1024**2
    record["not_committed_large_files"] = []

    def finalize(final: bool) -> None:
        """Move large files out of the run dir and write run.json (partial until final)."""
        for p in sorted(run_dir.rglob("*")):
            if p.is_file() and p.stat().st_size > limit:
                dest = RAW_DIR / run_id / p.relative_to(run_dir)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(p), dest)
                record["not_committed_large_files"].append(
                    {"file": str(p.relative_to(REPO)), "moved_to": str(dest.relative_to(REPO)), "mb": round(dest.stat().st_size / 1024**2, 1)}
                )
        record["status"] = "finished" if final else "running"
        record["seconds_total"] = round(time.time() - t_run, 1)
        (run_dir / "run.json").write_text(json.dumps(record, indent=2, default=str) + "\n")

    for k, cmd in enumerate(steps, 1):
        shown = " ".join(shlex.quote(c) for c in cmd).replace(sys.executable, "python")
        log(f"\n== step {k}/{len(steps)}: {shown}")
        t0 = time.time()
        rc = run_step(cmd, step_env, log, job["timeout_min"] * 60)
        dur = time.time() - t0
        record["steps"].append({"command": shown, "exit_code": rc, "seconds": round(dur, 1)})
        log(f"== step finished: exit={rc}  {dur:.1f}s")
        if rc != 0:
            exit_code = rc
            log("!! step failed; later steps skipped")
            break
        if args.push and k < len(steps):  # push partial results so a later timeout loses nothing
            finalize(final=False)
            push_results(run_dir, run_id, f"{job['name']} step {k}/{len(steps)}", 0, branch, token, log)
    record["finished_utc"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    record["exit_code"] = exit_code
    finalize(final=True)
    log(f"\n== run finished: exit={exit_code}  total {record['seconds_total']}s  outputs in {run_dir.relative_to(REPO)}")

    if args.push:
        push_ok = push_results(run_dir, run_id, job["name"], exit_code, branch, token, log)
        if not push_ok:
            return exit_code or 3
    return exit_code


def push_results(run_dir: Path, run_id: str, job_name: str, exit_code: int, branch: str, token: str | None, log: Tee) -> bool:
    env = git_auth_env(token)
    files = [str(p.relative_to(REPO)) for p in run_dir.rglob("*") if p.is_file()]
    git("add", "-f", "--", *files)
    if git("diff", "--cached", "--quiet", check=False).returncode == 0:
        log("== nothing new to commit")
        return True
    status = "ok" if exit_code == 0 else f"FAILED exit {exit_code}"
    msg = f"Kaggle run {run_id}: {job_name} ({status})"
    c = git("commit", "-q", "-m", msg, check=False)
    if c.returncode != 0:
        log(f"!! git commit failed: {c.stderr.strip()}")
        return False
    for attempt in range(5):
        pull = git("pull", "-q", "--rebase", "--autostash", "origin", branch, env=env, check=False)
        if pull.returncode != 0:
            log(f"!! git pull --rebase failed: {redact(pull.stderr.strip(), token)}")
            git("rebase", "--abort", check=False)
        push = git("push", "-q", "origin", f"HEAD:{branch}", env=env, check=False)
        if push.returncode == 0:
            log(f"== pushed {run_id} to {branch}")
            return True
        log(f"!! push attempt {attempt + 1} failed: {redact(push.stderr.strip(), token)}")
        time.sleep(2 ** (attempt + 1))
    log("!! could not push; outputs remain in the notebook's working directory")
    return False


if __name__ == "__main__":
    sys.exit(main())
