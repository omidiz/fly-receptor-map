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

---

## 2026-12-09 — Phase 1: novelty check / literature review

**Done**
- Searched OpenAlex, PubMed/PMC and the web for (a) receptor maps on connectome cell types, (b) transcriptome ↔
  connectome cell-type matching, (c) connectome models with internal state, (d) hunger effects on taste/feeding.
- Verified 50 papers/preprints (DOI resolved via Crossref, abstract read); key ones read in full text via PMC.
  Written to `notes/lit_review.md`; metadata in `notes/lit_verified.jsonl`. No computation was run.

**Results**
- (a) Only subsystem-level receptor/peptide maps exist on FlyWire: clock (Reinhard 2024), neurosecretory cells
  (McKim 2026), IPCs (Held 2025), central complex (Wolff 2025), optic lobe (Davis 2020: 67 types). No brain-wide
  DA/5-HT/OA/feeding-peptide receptor map on FlyWire cell types was found → open.
- (b) FCA head: 81 annotated, mostly neuronal types; central brain largely unannotated (Li 2022, full text).
  Allen 2026: 329,466 central-brain neurons, 246 broad types (≈ hemilineages; 8/8 genetic intersections), 4,167
  subtypes; FCA central neurons = 3.8% of that atlas. Cachero 2026 (VNC, 38× coverage): hemilineage assigned for >95%
  of secondary neurons, each hemilineage ≈ 153 neurons / 60 connectome types; ≥20–30 cells needed per type. FlyWire
  has 8,453 types (Schlegel 2024). → Type-level matching is realistic only for the optic lobe, KCs, PNs, clock, NSCs,
  GRNs and a few genetically accessed central types; the rest only at hemilineage level.
- (c) No whole-brain model with receptor-informed hunger modulation was found (Shiu 2024 has no internal state;
  2025–2026 preprints model resting state, escape-vs-feeding, takeoff) → open.
- (d) Mechanisms: sugar ↑ via DA/DopEcR on Gr5a with dNPF upstream; bitter ↓ via sNPF→sNPFR in GABAergic neurons
  + AKHR (Inagaki 2014) and reduced OA-VL output (LeDue 2016). Independent test targets: Shiu 2022 node pattern
  (hunger acts at GRNs, G2N-1, Clavicle; not MN9 or other pathway neurons), sGPN and IN1 responses, ordering of the
  sugar vs bitter changes by hunger level, and Pool 2014 restraint neurons as a negative control.
- GEO (GSE296540, Allen atlas) is reachable from the dev container; FCA hosts are not.

**Open questions**
- User decision: switch the main transcriptomic source to the Allen 2026 atlas (proposal in decisions.md)?
  → Accepted by the user on 2026-12-09 (see decisions.md).
- Exact number of FlyWire types per matching tier (Phase 2, Kaggle job on annotations + atlas metadata).

**Next step**
- Phase 2 (after the decision): add the chosen transcriptomic source(s) to download_data.py; a Kaggle job that
  counts FlyWire types per tier and builds the cell-type/hemilineage matching table with confidence scores.

---

## 2026-12-09 — Phase 2 (preparation): baseline Shiu et al. model, wrapper with per-neuron multipliers

**Target experiment (Shiu et al. 2024, doi:10.1038/s41586-024-07763-9, full text via PMC)**
- Fig. 1: Poisson activation of the 21 labellar sugar GRNs of one hemisphere (v630 IDs from the authors'
  `figures.ipynb`) for 1 s, 30 trials; readout = MN9 (proboscis extension motor neuron) firing rate.
- Paper numbers to reproduce: MN9 activated in 100% of simulations at 100 Hz; 1 of 100 shuffled-connectome
  simulations; 45 of 127,400 neurons respond (> 0 Hz) at 10 Hz and 455 at 200 Hz; contralateral MN9 > ipsilateral;
  runtime ~5 min per 1-s trial per CPU thread (paper's hardware).
- The authors' own 100 Hz output (`results/example/sugarR_100Hz.parquet`, v630, 30 trials) is in the pinned repo and
  is used as a second reference.

**Done (code only; no full-size computation in the dev container)**
- `src/fly_receptor_map/model.py`: Brian2 wrapper of the Shiu LIF model with per-neuron `gain` and
  `threshold_mult` (definitions in decisions.md), parallel trials (`simulate`), shuffled-weight null
  (`simulate_shuffles`), timing and per-worker peak RSS.
- `src/fly_receptor_map/shiu_original.py`: runs the *original* `model.py` (pinned commit 91bdd1e) trial by trial in fresh
  processes, for the equivalence check. `shiu_ref.py`: stimulus/readout IDs with provenance, v630 → v783 mapping.
- `scripts/reproduce_shiu_mn9.py` with subcommands `equivalence`, `sweep`, `shuffle`; `compute.MemSampler` records
  system peak RAM.
- `scripts/kaggle_run.py`: now commits and pushes partial results after each successful step (run.json
  `status: running`), so a timeout in a later step does not lose earlier results.
- Job `jobs/baseline_mn9.yaml` (next_job.txt): (1) equivalence v630 100 Hz, 4 seeds; (2) sweep v630 at 100/10/200 Hz,
  30 trials each, plus the comparison with the authors' output; (3) shuffle v630, 100 permutations; (4) sweep v783 100 Hz.

**Results (dev container, tests only)**
- `pytest`: 6 passed. `tests/test_model.py` on a 60-neuron toy network: the original code and the wrapper with all
  multipliers = 1 give **identical spike trains** (2 of 2 seeds, 200 ms); gain 0 / threshold multiplier 3 change activity
  as intended. A toy run of all three subcommands produced all output files. These toy runs say nothing about the
  paper's result; the full-size numbers (MN9 rates, active-neuron counts, runtime, memory) come from the Kaggle job.

**Open questions**
- Some of the paper's 21 sugar GRNs are labelled as other gustatory subclasses in the current annotations (a83b277);
  relevant for which neurons count as "sugar GRNs" in Aim 3 tests.
- One of the 21 GRNs (`720575940620900446`) is missing in v783, so the v783 run stimulates 20.

**Next step**
- User: run job `baseline_mn9` on Kaggle (CPU). Then read `results/runs/<run_id>/` and log the numbers here.
