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
- Exact number of FlyWire types per matching tier (Phase 2, Kaggle job on annotations + atlas metadata).

**Next step**
- Phase 2 (after the decision): add the chosen transcriptomic source(s) to download_data.py; a Kaggle job that
  counts FlyWire types per tier and builds the cell-type/hemilineage matching table with confidence scores.
