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

1. **Receptor map.** For cell types that can be matched between the Fly Cell Atlas head snRNA-seq
   and FlyWire cell type annotations, estimate expression of receptors for dopamine, serotonin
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
   (`fly_receptor_map.config.SEED`, overridable with `--seed`). Record the exact command, the seed and
   the git commit in `notes/research_log.md`.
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
src/fly_receptor_map/   reusable library code (config.py: paths + SEED + set_seed)
notebooks/              exploration and Kaggle runner notebooks (no unique logic: they call src/ or scripts/)
results/                small result tables (committed); results/raw/ and results/cache/ are ignored
  figures/              figures (committed)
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
| `fly_cell_atlas_head` | Fly Cell Atlas head snRNA-seq | **not yet pinned**: FCA hosts were unreachable from the dev container on 2026-12-09 |

## How to run

### Development container (code, tests, small checks)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e . --no-deps
python scripts/download_data.py
pytest
```

### Kaggle Notebooks (full simulations)

In the notebook settings, turn **Internet on**. Then in the first cells:

```bash
!git clone https://github.com/omidiz/fly-receptor-map.git
%cd fly-receptor-map
!pip install -q -r requirements.txt && pip install -q -e . --no-deps
!python scripts/download_data.py
```

Restart the kernel after the install so the pinned versions are loaded. Run analyses as scripts
(`!python scripts/<name>.py --seed <seed> ...`) rather than as notebook-only code. Put large
outputs under `results/raw/`. Copy the summary tables and figures back into the repository, and
log the command in `notes/research_log.md`. Use `FRM_DATA_DIR` / `FRM_RESULTS_DIR` to redirect paths
if needed.

### Seeds

`fly_receptor_map.config.set_seed(seed)` seeds `random`, `numpy` and `brian2`. Parallel
simulation trials (joblib) must derive per-trial seeds from the run seed, never from the clock.
