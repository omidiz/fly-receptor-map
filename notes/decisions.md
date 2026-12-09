# Decisions

Format: date — decision — reason — alternatives considered.

- 2026-12-09 — Use FlyWire **v783** connectivity from the Shiu et al. repository (`Connectivity_783.parquet`,
  `Completeness_783.csv`), pinned to commit 91bdd1e7. — This is the public release the user specified, and
  the files are in the format the model code reads. — The v630 files in the same repo were used in the paper but
  are not the public release.
- 2026-12-09 — Use FlyWire annotations from `flyconnectome/flywire_annotations`, pinned to commit a83b2776. —
  The annotations are updated over time (the repo README notes later extensions), so a fixed commit is needed
  for reproducibility.
- 2026-12-09 — Pin numpy 2.3.5 and brian2 2.9.0. — brian2 2.9.0 is the latest release that supports
  Python 3.11, and it does not import with numpy 2.4. Newer brian2 (2.10 and later) needs Python ≥3.12
  (2.11 needs ≥3.13), and the Kaggle Python version is not yet confirmed.
- 2026-12-09 — Pin pandas 2.3.3, not 3.x. — The Shiu model code was written for pandas 1.x; pandas 3 changes
  copy and string semantics.
- 2026-12-09 — Global seed `SEED = 20261209` in `src/fly_receptor_map/config.py`; every script exposes `--seed`.
- 2026-12-09 — All computation runs on Kaggle; results come back to GitHub. — The user wants to save Claude Code
  usage. `notebooks/kaggle_runner.ipynb` runs `scripts/kaggle_run.py`, which writes `results/runs/<run_id>/`
  and pushes it to the working branch with a token from Kaggle Secrets. — Alternatives: Kaggle's own
  "save to GitHub" (saves only the notebook, not outputs); a separate results branch (rejected: we would have to
  merge it every time).
- 2026-12-09 — Use multiple cores by process-level parallelism over independent units (trials, conditions,
  shuffles), one thread per worker (`compute.parallel_map`). — Brian2 runtime (cython) simulations are
  single-threaded, and independent trials parallelise without communication. Measured in the dev container
  (4 cores): 8 brian2 test tasks, serial 39.1 s vs 4 workers 11.2 s (3.5x). The Kaggle figure will come from the
  `check_environment` job.
- 2026-12-09 — GPU: no GPU code yet. torch is taken from the Kaggle image (not pinned, to avoid re-downloading a
  CUDA build); its version is recorded in each run.json. Any GPU implementation (e.g. a batched PyTorch LIF) must first
  be validated against the brian2 reference.
- 2026-12-09 — **PROPOSED, awaiting user decision:** use the Allen et al. 2026 central-brain atlas (GEO GSE296540,
  329,466 central-brain neurons) as the main transcriptomic source for Aim 1, with the Fly Cell Atlas head data as a
  secondary source (optic lobe, sensory and other types FCA resolves). Assign receptors at two resolutions: cell type
  where matching is validated, hemilineage elsewhere, with uncertainty. — Reason: per Li et al. 2022 (full text) FCA
  head annotates 81 mostly neuronal types and leaves most central-brain neurons unannotated. Per Allen et al. 2026,
  FCA central-brain neurons are 3.8% of their atlas. Per Cachero et al. 2026, ≥20–30 cells are needed per type,
  while most central types have ~2 neurons per hemisphere. See notes/lit_review.md (b).
