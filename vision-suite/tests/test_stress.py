from evals.stress_benchmark import stress


def test_degraded_benchmark():
    rows = stress()
    assert len(rows) == 12
    assert len({(r[0],r[1]) for r in rows}) == 12
    assert all(r[2] > 0 and r[3] >= 0 for r in rows)
    assert sum(r[5] for r in rows) >= 11
    assert any(r[6] != "pass" for r in rows)
