"""Pay-gap measurement: raw gaps, a job-sorting decomposition and weighted regression.

Pay is the midpoint of each row's pay band for FULL-TIME employees (annual pay),
so all figures are estimates on banded data, not exact salaries.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from . import config
from .metrics import W, weighted_median


def _ft(df: pd.DataFrame, year: int | None) -> pd.DataFrame:
    d = df[df["full_time"] & df["pay_mid"].notna() & (df[W] > 0)]
    return d if year is None else d[d["data_year"] == year]


def pay_summary(df: pd.DataFrame, year: int, dim: str) -> pd.DataFrame:
    d = _ft(df, year)
    rows = []
    for grp, g in d.groupby(dim):
        rows.append({
            "group": grp,
            "full_time_employees": g[W].sum(),
            "mean_pay": np.average(g["pay_mid"], weights=g[W]),
            "median_pay": weighted_median(g["pay_mid"], g[W]),
        })
    out = pd.DataFrame(rows).sort_values("full_time_employees", ascending=False)
    return out.reset_index(drop=True)


def decompose_gap(df: pd.DataFrame, year: int, dim: str, reference: str, comparison: str,
                  cells: tuple[str, ...] = ("agency_name", "eeo4")) -> dict:
    """Split the mean pay gap into a job-sorting part and a within-job part.

    With p_g(c) the share of group g in cell c (agency x EEO-4 category) and
    m_g(c) its mean pay there:

        gap = sum_c [p_ref(c) - p_cmp(c)] * m_ref(c)    (sorting / between jobs)
            + sum_c p_cmp(c) * [m_ref(c) - m_cmp(c)]    (within the same job cell)

    Computed on cells where both groups are present ("common support");
    the share of each group outside common support is reported.
    """
    d = _ft(df, year)
    d = d[d[dim].isin([reference, comparison])]
    cells = list(cells)
    agg = d.assign(pw=d["pay_mid"] * d[W]).groupby(cells + [dim]).agg(n=(W, "sum"), pw=("pw", "sum"))
    agg["mean"] = agg["pw"] / agg["n"]
    wide = agg.unstack(dim)
    n_ref, n_cmp = wide[("n", reference)].fillna(0), wide[("n", comparison)].fillna(0)
    m_ref, m_cmp = wide[("mean", reference)], wide[("mean", comparison)]

    raw_ref = np.average(d.loc[d[dim] == reference, "pay_mid"], weights=d.loc[d[dim] == reference, W])
    raw_cmp = np.average(d.loc[d[dim] == comparison, "pay_mid"], weights=d.loc[d[dim] == comparison, W])

    common = (n_ref > 0) & (n_cmp > 0)
    p_ref = n_ref[common] / n_ref[common].sum()
    p_cmp = n_cmp[common] / n_cmp[common].sum()
    sorting = float(((p_ref - p_cmp) * m_ref[common]).sum())
    within = float((p_cmp * (m_ref[common] - m_cmp[common])).sum())
    cs_gap = sorting + within
    return {
        "year": year,
        "comparison": f"{comparison} vs {reference}",
        "reference_mean_pay": raw_ref,
        "comparison_mean_pay": raw_cmp,
        "raw_gap_dollars": raw_ref - raw_cmp,
        "raw_gap_pct": (raw_ref - raw_cmp) / raw_ref,
        "common_support_gap_dollars": cs_gap,
        "sorting_dollars": sorting,
        "within_job_dollars": within,
        "sorting_share_of_gap": sorting / cs_gap if cs_gap else np.nan,
        "sorting_gap_pct": sorting / raw_ref,
        "within_job_gap_pct": within / raw_ref,
        "reference_outside_support_pct": 1 - n_ref[common].sum() / n_ref.sum(),
        "comparison_outside_support_pct": 1 - n_cmp[common].sum() / n_cmp.sum(),
        "job_cells_compared": int(common.sum()),
    }


def all_decompositions(df: pd.DataFrame, year: int) -> pd.DataFrame:
    rows = [decompose_gap(df, year, "gender", "Male", "Female")]
    present = set(_ft(df, year)["race_eth"])
    for grp in config.RACE_ETH_ORDER:
        if grp in (config.REFERENCE_RACE, "Unknown") or grp not in present:
            continue
        if _ft(df, year).loc[lambda x: x["race_eth"] == grp, W].sum() < config.MIN_GROUP_SIZE:
            continue
        rows.append(decompose_gap(df, year, "race_eth", config.REFERENCE_RACE, grp))
    return pd.DataFrame(rows)


def regression(df: pd.DataFrame, year: int) -> pd.DataFrame:
    """Weighted least squares on log pay with agency-clustered standard errors.

    Model A: demographics only (raw differences).
    Model B: + agency and EEO-4 job category fixed effects (same agency, same job level).
    Coefficients are converted to % pay differences: exp(b) - 1.
    """
    d = _ft(df, year).copy()
    d = d[d["gender"].isin(["Female", "Male"])]
    d["log_pay"] = np.log(d["pay_mid"])
    d["agency_code"] = d["agency_name"].astype("category").cat.codes
    base = "log_pay ~ C(gender, Treatment('Male')) + C(race_eth, Treatment('White'))"
    models = {
        "A: demographics only": base,
        "B: + agency & job category": base + " + C(agency_name) + C(eeo4)",
    }
    rows = []
    for name, formula in models.items():
        fit = smf.wls(formula, data=d, weights=d[W]).fit(
            cov_type="cluster", cov_kwds={"groups": d["agency_code"]})
        ci = fit.conf_int()
        for term in fit.params.index:
            if not (term.startswith("C(gender") or term.startswith("C(race_eth")):
                continue
            label = term.split("[T.")[-1].rstrip("]")
            rows.append({
                "model": name,
                "group": label,
                "reference": "Male" if "gender" in term else "White",
                "pct_difference": np.exp(fit.params[term]) - 1,
                "ci_low": np.exp(ci.loc[term, 0]) - 1,
                "ci_high": np.exp(ci.loc[term, 1]) - 1,
                "p_value": fit.pvalues[term],
                "r_squared": fit.rsquared,
                "n_rows": int(fit.nobs),
            })
    return pd.DataFrame(rows)
