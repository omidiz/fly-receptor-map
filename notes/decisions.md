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
