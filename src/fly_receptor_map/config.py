"""Project-wide paths and the global random seed.

Paths can be redirected with environment variables, e.g. on Kaggle:
    FRM_DATA_DIR=/kaggle/working/data FRM_RESULTS_DIR=/kaggle/working/results
"""

from __future__ import annotations

import os
import random
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = Path(os.environ.get("FRM_DATA_DIR", REPO_ROOT / "data"))
RAW_DIR = DATA_DIR / "raw"            # untouched downloads (scripts/download_data.py)
PROCESSED_DIR = DATA_DIR / "processed"  # derived data; regenerable by scripts/
RESULTS_DIR = Path(os.environ.get("FRM_RESULTS_DIR", REPO_ROOT / "results"))
FIGURES_DIR = RESULTS_DIR / "figures"

# Single global seed. Every script takes --seed with this default and logs the value it used.
SEED = 20261209


def set_seed(seed: int = SEED) -> np.random.Generator:
    """Seed python, numpy and (if installed) brian2; return a numpy Generator."""
    random.seed(seed)
    np.random.seed(seed)
    try:
        import brian2

        brian2.seed(seed)
    except ImportError:
        pass
    return np.random.default_rng(seed)
