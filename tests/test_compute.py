from fly_receptor_map import compute


def _square(x):
    return x * x


def test_task_seeds_reproducible_and_distinct():
    a = compute.task_seeds(1, 8)
    assert a == compute.task_seeds(1, 8)
    assert len(set(a)) == 8


def test_parallel_map_preserves_order():
    assert compute.parallel_map(_square, range(10), n_jobs=2, verbose=0) == [x * x for x in range(10)]


def test_n_workers_bounds(monkeypatch):
    monkeypatch.setenv("FRM_N_JOBS", "3")
    assert compute.n_workers() == 3
    assert compute.n_workers(max_workers=2) == 2
