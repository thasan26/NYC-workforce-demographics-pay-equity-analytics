import numpy as np
import pandas as pd
import pytest

from workforce_equity import metrics, paygap


def test_weighted_median():
    assert metrics.weighted_median(pd.Series([1, 2, 3]), pd.Series([1, 1, 10])) == 3
    assert metrics.weighted_median(pd.Series([10, 20]), pd.Series([3, 1])) == 10


def test_shares_sum_to_one(cleaned):
    t = metrics.shares(cleaned, ["data_year"], "race_eth")
    assert np.allclose(t.groupby("data_year")["share"].sum(), 1)


def _toy(cells):
    """cells: list of (agency, eeo4, gender, pay, n) full-time rows."""
    return pd.DataFrame([{"data_year": 2022, "agency_name": a, "eeo4": e, "gender": g, "race_eth": "White",
                          "pay_mid": p, "employees": n, "full_time": True, "high_paid": p >= 100_000,
                          "suppressed": False} for a, e, g, p, n in cells])


def test_dissimilarity_extremes():
    seg = _toy([("A", "X", "Female", 50, 100), ("A", "Y", "Male", 50, 100)])
    same = _toy([("A", "X", "Female", 50, 50), ("A", "Y", "Female", 50, 50),
                 ("A", "X", "Male", 50, 50), ("A", "Y", "Male", 50, 50)])
    pairs = [("D", "gender", ("Female", "Male"))]
    import workforce_equity.config as cfg
    old = cfg.MIN_AGENCY_SIZE
    cfg.MIN_AGENCY_SIZE = 0
    try:
        assert metrics.dissimilarity(seg, 2022, pairs)["D"].iloc[0] == pytest.approx(1.0)
        assert metrics.dissimilarity(same, 2022, pairs)["D"].iloc[0] == pytest.approx(0.0)
    finally:
        cfg.MIN_AGENCY_SIZE = old


def test_adverse_impact_flags():
    df = _toy([("A", "X", "Male", 120_000, 60), ("A", "X", "Male", 50_000, 40),
               ("A", "X", "Female", 120_000, 30), ("A", "X", "Female", 50_000, 70)])
    t = metrics.adverse_impact(df, 2022, "gender").set_index("group")
    assert t.loc["Female", "rate"] == pytest.approx(0.3)
    assert t.loc["Female", "impact_ratio"] == pytest.approx(0.5)
    assert bool(t.loc["Female", "flag_below_80pct"]) and not bool(t.loc["Male", "flag_below_80pct"])
    # A group under 2% of the pool is reported but never sets the benchmark.
    big = _toy([("A", "X", "Male", 120_000, 1200), ("A", "X", "Male", 50_000, 800),
                ("A", "X", "Female", 120_000, 1100), ("A", "X", "Female", 50_000, 900),
                ("A", "X", "Other Gender", 120_000, 40)])
    for by in (None, "agency_name"):
        t = metrics.adverse_impact(big, 2022, "gender", by=by).set_index("group")
        assert t.loc["Male", "impact_ratio"] == pytest.approx(1.0)
        assert t.loc["Female", "impact_ratio"] == pytest.approx(0.55 / 0.6)
        assert t.loc["Other Gender", "impact_ratio"] > 1


def test_decomposition_pure_sorting():
    # Same pay within each job; women concentrated in the lower-paid job -> gap is all sorting.
    df = _toy([("A", "Hi", "Male", 100, 80), ("A", "Lo", "Male", 50, 20),
               ("A", "Hi", "Female", 100, 20), ("A", "Lo", "Female", 50, 80)])
    r = paygap.decompose_gap(df, 2022, "gender", "Male", "Female")
    assert r["raw_gap_dollars"] == pytest.approx(30)
    assert r["within_job_dollars"] == pytest.approx(0)
    assert r["sorting_dollars"] == pytest.approx(30)


def test_decomposition_pure_within():
    df = _toy([("A", "J", "Male", 100, 50), ("A", "J", "Female", 90, 50)])
    r = paygap.decompose_gap(df, 2022, "gender", "Male", "Female")
    assert r["sorting_dollars"] == pytest.approx(0)
    assert r["within_job_dollars"] == pytest.approx(10)
    assert r["sorting_dollars"] + r["within_job_dollars"] == pytest.approx(r["common_support_gap_dollars"])


def test_regression_runs(cleaned):
    from workforce_equity.analysis import with_scenario
    reg = paygap.regression(with_scenario(cleaned, "mid"), 2022)
    assert set(reg["model"]) == {"A: demographics only", "B: + agency & job category"}
    assert (reg["ci_low"] <= reg["pct_difference"]).all() and (reg["pct_difference"] <= reg["ci_high"]).all()
