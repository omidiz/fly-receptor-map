import numpy as np

from fly_receptor_map.config import SEED, set_seed


def test_set_seed_is_reproducible():
    a = set_seed(SEED).random(5)
    b = set_seed(SEED).random(5)
    assert np.array_equal(a, b)
