# CLAUDE.md — fly-receptor-map

## Project goal

Build a **neuromodulator receptor map on the FlyWire connectome** (v783) and use it to model
**hunger as a state-dependent modulation** of the whole-brain leaky integrate-and-fire (LIF) model
of Shiu et al. (Nature 2024; code: github.com/philshiu/Drosophila_brain_model).

### Research question

Can hunger, modelled as changes in gain and/or spike threshold restricted to neurons that are
predicted (from single-nucleus transcriptomics) to express dopamine, serotonin, octopamine and
feeding-related neuropeptide receptors, reproduce known hunger-dependent changes in taste and
feeding circuits of a connectome-constrained whole-brain model? And does it do this better than
matched null models (shuffled connectomes, shuffled receptor assignments, random neuron sets of
the same size)?

### Plan (three aims)

1. **Receptor map.** For cell types that can be matched between single-nucleus transcriptomes (main
   source: Allen et al. 2026 central-brain atlas, GEO GSE296540; secondary: Fly Cell Atlas head) and
   FlyWire cell type annotations (or, where type-level matching is not validated, hemilineages), estimate expression of receptors for dopamine, serotonin
   (5-HT), octopamine and feeding-related neuropeptides. Report match quality and uncertainty per
   cell type; unmatched types stay unassigned (no imputation unless decided in `notes/decisions.md`).
2. **Hunger model.** Implement hunger as gain/threshold changes in receptor-expressing neurons in
   the Shiu et al. LIF model.
3. **Test.** Check whether the modulated model reproduces hunger effects on taste and feeding
   circuits that are documented in the literature (each effect cited in `notes/lit_review.md`), against
   null models and on held-out observations.

## Rules (always follow)

1. **Never invent data, numbers, results or citations.** If a download fails or a host is blocked,
   stop and tell the user which host. Do not substitute synthetic data unless the user asks for it.
2. **Citations:** every cited paper must have a DOI or arXiv/bioRxiv link that was actually opened.
   Mark preprints as **[unreviewed preprint]**. Papers not yet opened are listed as "to verify" and
   are not cited as evidence.
3. **Reproducibility:** every result comes from a script in `scripts/` with a fixed random seed
   (`fly_receptor_map.config.SEED`, overridable with `--seed`), run as a job on Kaggle. Record the run id,
   the exact command, the seed and the git commit in `notes/research_log.md` (all are in run.json).
4. **Null models and held-out data:** compare every model against null models (e.g. shuffled
   connectomes, shuffled receptor labels, size-matched random neuron sets). Whenever parameters are
   added or fitted, evaluate on held-out data that played no part in fitting.
5. **End of each work phase:** update `notes/research_log.md` (what was done, results with numbers,
   open questions, next step), commit, and push.
6. **Language:** explain reasoning and results to the user in **Persian**. Code, comments, commit
   messages and everything in `notes/` and `paper/` are in **English**.

### Additional working conventions

- Record every non-trivial choice (thresholds, matching criteria, parameter ranges, pinned
  versions, data versions) with its reason in `notes/decisions.md`.
- Raw data are read-only. Derived data go to `data/processed/` and must be regenerable by a script.
- Negative and null results are reported like positive ones.
- Git: commits are authored by the repository owner (set by environment variables). No AI attribution
  (`Co-Authored-By`, "Generated with …") in commit messages or PRs. Never use `--no-verify`.
  Develop on the session's assigned branch; do not open a pull request unless asked.

## Folder layout

```
CLAUDE.md               this file
README.md               short public description
requirements.txt        pinned Python dependencies
pyproject.toml          makes src/ installable as the package `fly_receptor_map`
data/                   git-ignored; created by scripts/download_data.py
  raw/                  untouched downloads + MANIFEST.json (source, commit/checksum, date)
  processed/            derived data (regenerable)
scripts/                entry points; each result is produced by one script with --seed
  download_data.py      downloads all raw data (pinned versions)
  kaggle_run.py         runs a job, records run.json + log, commits and pushes results (Kaggle)
  check_environment.py  hardware / hosts / parallel speed-up check
jobs/                   job specs (<name>.yaml) and next_job.txt for the Kaggle runner
src/fly_receptor_map/   reusable library code (config.py: paths + seed; compute.py: cores, GPU, parallel_map)
notebooks/              kaggle_runner.ipynb (no research logic: it only runs jobs)
results/                small result tables (committed)
  runs/<run_id>/        one folder per Kaggle run: run.json, log.txt, outputs (committed)
  figures/              figures (committed)
  raw/, cache/          large outputs (git-ignored)
notes/
  lit_review.md         papers with opened DOI/arXiv/bioRxiv links; preprints marked
  research_log.md       dated log: what was done, commands, results with numbers, open questions, next step
  decisions.md          design decisions and their reasons
paper/                  manuscript drafts
tests/                  pytest tests for src/
```

## Data sources

Pinned in `scripts/download_data.py` (run `python scripts/download_data.py --list`):

| name | content | pinned to |
|---|---|---|
| `shiu_model` | Shiu et al. LIF model code, `Connectivity_783.parquet`, `Completeness_783.csv` | git commit `91bdd1e` |
| `flywire_annotations` | FlyWire v783 neuron annotations (`Supplemental_file1_neuron_annotations.tsv`) | git commit `a83b277` |
| `flywire_zenodo_783` (optional) | FlyWire v783 connections and neuropil counts, Zenodo doi:10.5281/zenodo.10676866 | md5 per file |
| `allen_central_brain` (planned, Phase 3) | Allen et al. 2026 central-brain snRNA-seq, GEO GSE296540 | **not yet added** |
| `fly_cell_atlas_head` (secondary) | Fly Cell Atlas head snRNA-seq | **not yet pinned**: FCA hosts were unreachable from the dev container on 2026-12-09 |

## How to run

### Division of labour: all computation runs on Kaggle

To save Claude Code usage, **every computation (downloads of large data, simulations, analyses,
null models, figures) runs in a Kaggle Notebook**, not in the Claude Code container. The container is
only for writing code, reading results, and tiny smoke tests (seconds, toy inputs).

The loop:
1. Claude writes/changes a script in `scripts/` (logic in `src/`), adds a job file `jobs/<name>.yaml`,
   writes the job name into `jobs/next_job.txt`, commits and pushes, and tells the user what to run.
2. The user opens the Kaggle notebook `notebooks/kaggle_runner.ipynb` and runs it
   (*Save Version → Save & Run All* runs it in the background). It clones `BRANCH`, installs
   `requirements.txt`, runs `scripts/kaggle_run.py`, and pushes `results/runs/<run_id>/`
   (run.json, log.txt, outputs) back to the same branch, even when the job fails.
3. Claude runs `git pull` (Kaggle pushes to the same branch, so always pull before working and
   before pushing), reads `results/runs/<run_id>/`, and updates `notes/research_log.md` with the
   run id, command, seed, commit and the numbers.

Kaggle setup (one-time): Internet **on**; secret `GITHUB_TOKEN` attached (fine-grained token, this
repository only, *Contents: Read and write*); accelerator GPU only for jobs with `accelerator: gpu`.
The token is used by git only through environment variables. It is never written to disk or logs,
and job steps do not see it.

### Jobs and run outputs

- Job format: see the docstring of `scripts/kaggle_run.py`. Steps may use `{seed}`, `{run_dir}`, `{n_jobs}`.
- Scripts write their outputs to `--out` (default `$FRM_RUN_DIR`), print progress to stdout, and exit
  non-zero on failure.
- Files > 50 MB are not committed. They go to `results/raw/<run_id>/` (git-ignored; they remain in the
  Kaggle notebook output) and are listed in run.json. Keep committed outputs small (CSV/JSON/PNG/SVG).
- To run a job locally (only tiny ones): `python scripts/kaggle_run.py --job <name>` (without `--push`).

### Using all 4 CPU cores and the GPU

Use `fly_receptor_map.compute`:
- `parallel_map(func, items)` runs independent units (simulation trials, stimulus conditions, null-model
  shuffles, cell types) in one process per core (`n_workers()`, which also caps by RAM via
  `mem_per_worker_gb`). Each worker runs one BLAS/OpenMP/numba thread to avoid oversubscription.
  This is the default way to use the 4 cores.
- Seeds for parallel tasks come from `task_seeds(seed, n)`, so results do not depend on the number of workers.
- brian2: `configure_brian2("cython")`; the compiled-code cache is shared between workers.
- GPU: `torch_device()` returns `"cuda"` or `"cpu"` (torch comes from the Kaggle image and is not pinned;
  run.json records its version). Use the GPU only where it is measured to be faster (e.g. batched
  matrix work, batched simulations in PyTorch), and only after validating GPU code against the CPU/brian2
  reference on the same inputs. Record the validation in `notes/decisions.md`.
- `scripts/check_environment.py` (job `check_environment`) reports cores, RAM, GPU and the measured
  parallel speed-up.

### Development container (writing code, tiny tests only)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e . --no-deps
pytest
```

### Seeds

`fly_receptor_map.config.set_seed(seed)` seeds `random`, `numpy` and `brian2`. Parallel
tasks derive their seeds from the run seed with `compute.task_seeds`, never from the clock.
