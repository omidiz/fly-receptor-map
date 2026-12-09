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
- 2026-12-09 — **ACCEPTED by the user (2026-12-09):** use the Allen et al. 2026 central-brain atlas (GEO GSE296540,
  329,466 central-brain neurons) as the main transcriptomic source for Aim 1, with the Fly Cell Atlas head data as a
  secondary source (optic lobe, sensory and other types FCA resolves). Assign receptors at two resolutions: cell type
  where matching is validated, hemilineage elsewhere, with uncertainty. — Reason: per Li et al. 2022 (full text) FCA
  head annotates 81 mostly neuronal types and leaves most central-brain neurons unannotated. Per Allen et al. 2026,
  FCA central-brain neurons are 3.8% of their atlas. Per Cachero et al. 2026, ≥20–30 cells are needed per type,
  while most central types have ~2 neurons per hemisphere. See notes/lit_review.md (b).

## Phase 2: baseline model and wrapper

- 2026-12-09 — Model wrapper `src/fly_receptor_map/model.py` (Brian2) re-implements the Shiu et al. LIF model
  (code pinned at commit `91bdd1e`, all constants copied from its `model.py`) with two per-neuron multipliers:
  - **gain multiplier** `gain_i`: scales every input a neuron receives, i.e. synaptic input (`on_pre: g += w * gain_post`)
    and the Poisson stimulus weight. Interpreted as a change in input gain (input resistance / postsynaptic sensitivity).
  - **threshold multiplier** `m_i`: scales the distance from rest to threshold,
    `v_th_i = v_0 + m_i * (v_th - v_0)` (default 7 mV above rest). `m_i > 1` = less excitable. Where `m_i == 1`
    the threshold is set to exactly `v_th` (no floating-point round-trip).
  Both are stored as constant per-neuron parameters, so the integration step is unchanged. — Reason: these are the
  two minimal, interpretable knobs for a neuromodulatory change in excitability requested for Aim 2; scaling the
  threshold relative to rest keeps it meaningful (a multiplier on -45 mV itself would make sign/size unintuitive).
- 2026-12-09 — Equivalence criterion: with all multipliers = 1 the wrapper must give **bit-identical spike trains**
  to the original code for the same seed (same object creation order → same random-number stream). Tested in
  `tests/test_model.py` (toy network) and on the full model in job `baseline_mn9` step 1. — Reason: a statistical
  match would hide small implementation differences that later get attributed to "hunger".
- 2026-12-09 — Data versions: the reproduction of the paper is done on **v630** (127,400 neurons, the paper's data,
  shipped in the Shiu repo); the same experiment is also run on **v783** (138,639 neurons), which later phases use.
  — Reason: the paper's numbers are from v630; v783 matches the current FlyWire annotations.
- 2026-12-09 — v630 → v783 ID mapping for the stimulus/readout neurons (`shiu_ref.py`): 20 of the 21 sugar GRNs of
  the paper exist unchanged in v783 (`720575940620900446` is missing and dropped for v783); contralateral MN9
  `720575940660219265` exists; the ipsilateral MN9 of v630 (`720575940645521262`) is not in v783 and is replaced by
  the other neuron annotated `CB0701` (`720575940618238523`). — Reason: keeps the stimulus set as close as possible
  to the paper without guessing. Open issue for Aim 3: the current annotations (commit `a83b277`) label some of the
  21 GRNs as other gustatory subclasses; the paper's set is used unchanged for the baseline.
- 2026-12-09 — Shuffled-connectome null for the baseline: synaptic weights permuted across existing connections
  (connectivity graph kept, global weight distribution kept), one 1-s trial per permutation, 100 permutations, as in
  the paper's control. — Reason: same null as the paper, so the "1 of 100" figure can be compared directly.
- 2026-12-09 — Parallelism: trials are split into one chunk per worker; each worker builds the network once per
  condition and reuses it with `store`/`restore` and `brian2.seed(trial_seed)` per trial. Worker count is capped by RAM
  (`--mem-per-worker-gb`, default 5 GB). Trial seeds come from `compute.task_seeds`, so results do not depend on the
  number of workers.
