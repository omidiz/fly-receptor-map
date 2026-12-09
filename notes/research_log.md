# Research log

Each entry: date, phase, what was done, exact commands (with seed and git commit), results with
numbers, open questions, next step.

---

## 2026-12-09 — Phase 0: project setup

**Done**
- Created the repository layout, CLAUDE.md, .gitignore, pinned requirements.txt, and the
  `fly_receptor_map` package (paths + global seed).
- Wrote `scripts/download_data.py` with pinned sources (git commits for the Shiu model repo and the FlyWire
  annotations; Zenodo md5 checksums for the optional FlyWire v783 files).

**Checks (dev container, Python 3.13)**
- `pip install -r requirements.txt` then `pip check`: no broken requirements. The pinned set also resolves
  with binary wheels for Python 3.11 and 3.12 (pip dry-run).
- brian2 2.9.0 runs a 10-neuron test network with both numpy and cython code generation.
  It fails to import with numpy 2.4.6 (`np.ndarray.ptp` missing), so numpy is pinned to 2.3.5.
- `python scripts/download_data.py --raw-dir <scratch dir>` fetched `shiu_model` and `flywire_annotations`
  at the pinned commits (about 16 s). The download test for Zenodo `proofread_root_ids_783.npy` matched its md5.
  `fly_cell_atlas_head` exits with an error (no verified URL yet).
- `pytest`: 1 passed.

**Blocked hosts (from the dev container)**
- `flycellatlas.org`, `cloud.flycellatlas.org`, `scope.aertslab.org`: connection reset.
- `github.com/<owner>/<repo>/raw/...` (HTTP 403 via proxy); `git clone`/`git fetch` from github.com works.

**Open questions**
- Which Fly Cell Atlas head dataset/file (and annotation version) to use, and from which reachable host?
  Test reachability from Kaggle.
- Which Python version does the current Kaggle image use? The pins work on 3.11–3.13.

**Next step**
- Phase 1: literature review (verify the core papers listed in lit_review.md) and pin the Fly Cell Atlas source.

---

## 2026-12-09 — Phase 0b: Kaggle compute pipeline

**Done**
- `scripts/kaggle_run.py` (job runner + commit/push of `results/runs/<run_id>/`), `jobs/` (job specs,
  `next_job.txt`), `notebooks/kaggle_runner.ipynb`, `src/fly_receptor_map/compute.py` (cores, RAM, GPU,
  `parallel_map`, `task_seeds`), `scripts/check_environment.py`.

**Checks (dev container, 4 CPUs, no GPU)**
- Full runner test against a local bare repository:
  `GITHUB_TOKEN=<dummy> python scripts/kaggle_run.py --push` (job `check_environment`, seed 20261209).
  The run downloaded the pinned data (15.9 s), ran the check, committed 6 files authored by the repo owner,
  and pushed. The token string was found in none of the output files or `.git/config`.
- brian2 benchmark (8 tasks of a 5000-neuron LIF network, 1 s simulated): serial (one worker process) 39.14 s,
  4 workers 11.20 s, speed-up 3.49x.
- `pytest`: all tests pass.

**Next step**
- User: run `check_environment` on Kaggle, which answers the Kaggle Python version, GPU, speed-up, and whether
  the Fly Cell Atlas hosts are reachable from there.
