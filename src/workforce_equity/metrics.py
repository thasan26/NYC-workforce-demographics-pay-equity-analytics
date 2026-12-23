"""Representation, occupational segregation and adverse-impact metrics.

All functions take the cleaned table and weight rows by the ``employees`` column
(the imputed head count for the active suppression scenario).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config

W = "employees"


def weighted_median(values: pd.Series, weights: pd.Series) -> float:
    mask = values.notna() & weights.gt(0)
    if not mask.any():
        return np.nan
    v, w = values[mask].to_numpy(), weights[mask].to_numpy()
    order = np.argsort(v)
    v, w = v[order], w[order]
    cum = np.cumsum(w)
    return float(v[np.searchsorted(cum, cum[-1] / 2)])


def shares(df: pd.DataFrame, by: list[str], group: str) -> pd.DataFrame:
    """Head count and share of each ``group`` value within each ``by`` cell."""
    t = df.groupby(by + [group], observed=True)[W].sum().rename("employees").reset_index()
    t["share"] = t["employees"] / t.groupby(by, observed=True)["employees"].transform("sum")
    return t


def citywide_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Workforce composition by year for race/ethnicity and gender (long format)."""
    out = []
    for dim in ["race_eth", "gender"]:
        t = shares(df, ["data_year"], dim).rename(columns={dim: "group"})
        t.insert(1, "dimension", "Race/Ethnicity" if dim == "race_eth" else "Gender")
        out.append(t)
    return pd.concat(out, ignore_index=True)


def eeo4_composition(df: pd.DataFrame, year: int, dim: str) -> pd.DataFrame:
    """Share of each group within each EEO-4 job category (wide)."""
    t = shares(df[df["data_year"] == year], ["eeo4"], dim)
    wide = t.pivot(index="eeo4", columns=dim, values="share").fillna(0)
    wide.insert(0, "employees", t.groupby("eeo4")["employees"].sum())
    return wide.sort_values("employees", ascending=False).reset_index()


def leadership_pipeline(df: pd.DataFrame, year: int, dim: str) -> pd.DataFrame:
    """Compare each group's share of the workforce, of leadership and of high-paid roles.

    A representation ratio below 1.0 means the group holds a smaller share of the
    outcome than of the workforce overall.
    """
    d = df[df["data_year"] == year]
    ft = d[d["full_time"]]
    total = d.groupby(dim)[W].sum()
    lead = d[d["eeo4"] == config.LEADERSHIP_CATEGORY].groupby(dim)[W].sum()
    high = ft[ft["high_paid"]].groupby(dim)[W].sum()
    out = pd.DataFrame({
        "workforce": total,
        "share_of_workforce": total / total.sum(),
        "share_of_leadership": lead / lead.sum(),
        "share_of_high_paid": high / high.sum(),
    }).fillna(0)
    out["leadership_ratio"] = out["share_of_leadership"] / out["share_of_workforce"]
    out["high_paid_ratio"] = out["share_of_high_paid"] / out["share_of_workforce"]
    return out.sort_values("workforce", ascending=False).reset_index().rename(columns={dim: "group"})


def adverse_impact(df: pd.DataFrame, year: int, dim: str, outcome: str = "high_paid",
                   by: str | None = None) -> pd.DataFrame:
    """Four-fifths (80%) rule screen.

    Rate = share of each group's full-time employees who reach ``outcome``
    (pay >= threshold, or leadership). Impact ratio = rate / highest group's rate.
    Ratios under 0.80 are flagged. Unknown groups and groups below
    ``MIN_GROUP_SIZE`` are excluded from the comparison. The highest rate is taken
    from groups that make up at least ``MIN_BENCHMARK_SHARE`` of the pool, so a very
    small group cannot set the benchmark; its own ratio can then exceed 1.
    """
    d = df[(df["data_year"] == year) & df["full_time"]].copy()
    if outcome == "leadership":
        d["hit"] = d["eeo4"].eq(config.LEADERSHIP_CATEGORY).fillna(False).astype(bool)
    else:
        d["hit"] = d["high_paid"]
    d = d[~d[dim].isin(["Unknown", config.UNKNOWN])]
    keys = ([by] if by else []) + [dim]
    t = d.assign(hit_w=d[W] * d["hit"]).groupby(keys, observed=True).agg(
        employees=(W, "sum"), outcome_employees=("hit_w", "sum")).reset_index()
    t = t[t["employees"] >= config.MIN_GROUP_SIZE]
    t["rate"] = t["outcome_employees"] / t["employees"]
    pool = t.groupby(by)["employees"].transform("sum") if by else t["employees"].sum()
    eligible = t["rate"].where(t["employees"] / pool >= config.MIN_BENCHMARK_SHARE)
    t["highest_rate"] = eligible.groupby(t[by]).transform("max") if by else eligible.max()
    t["impact_ratio"] = np.where(t["highest_rate"] > 0, t["rate"] / t["highest_rate"], np.nan)
    t["flag_below_80pct"] = t["impact_ratio"] < config.FOUR_FIFTHS
    t.insert(0, "outcome", "Pay >= $100k" if outcome == "high_paid" else "Officials & Administrators")
    return t.rename(columns={dim: "group"}).sort_values(keys[:-1] + ["impact_ratio"] if by else ["impact_ratio"])


def dissimilarity(df: pd.DataFrame, year: int, pairs: list[tuple[str, str, str]]) -> pd.DataFrame:
    """Duncan index of dissimilarity across EEO-4 categories, per agency.

    D = 0.5 * sum_c |a_c/A - b_c/B|: the share of one group that would have to
    change job category for both groups to be distributed identically
    (0 = fully integrated, 1 = fully segregated).
    """
    d = df[df["data_year"] == year]
    sizes = d.groupby("agency_name")[W].sum()
    keep = sizes[sizes >= config.MIN_AGENCY_SIZE].index
    rows = []
    for agency, g in d[d["agency_name"].isin(keep)].groupby("agency_name"):
        row = {"agency_name": agency, "employees": sizes[agency]}
        for label, dim_col, (a, b) in [(p[0], p[1], p[2]) for p in pairs]:
            ca = g[g[dim_col] == a].groupby("eeo4")[W].sum()
            cb = g[g[dim_col] == b].groupby("eeo4")[W].sum()
            if ca.sum() < config.MIN_GROUP_SIZE or cb.sum() < config.MIN_GROUP_SIZE:
                row[label] = np.nan
                continue
            idx = ca.index.union(cb.index)
            pa = ca.reindex(idx, fill_value=0) / ca.sum()
            pb = cb.reindex(idx, fill_value=0) / cb.sum()
            row[label] = 0.5 * float((pa - pb).abs().sum())
        rows.append(row)
    return pd.DataFrame(rows).sort_values("employees", ascending=False)


def agency_scorecard(df: pd.DataFrame, year: int) -> pd.DataFrame:
    """One row per agency: size, composition, leadership and pay indicators."""
    d = df[df["data_year"] == year]
    rows = []
    for agency, g in d.groupby("agency_name"):
        n = g[W].sum()
        if n < config.MIN_AGENCY_SIZE:
            continue
        ft = g[g["full_time"]]
        lead = g[g["eeo4"] == config.LEADERSHIP_CATEGORY]
        known_gender = g[g["gender"].isin(["Female", "Male"])]
        row = {
            "agency_name": agency,
            "employees": n,
            "female_share": g.loc[g["gender"] == "Female", W].sum() / known_gender[W].sum()
            if known_gender[W].sum() else np.nan,
            "female_share_leadership": lead.loc[lead["gender"] == "Female", W].sum()
            / lead.loc[lead["gender"].isin(["Female", "Male"]), W].sum()
            if lead.loc[lead["gender"].isin(["Female", "Male"]), W].sum() else np.nan,
            "people_of_color_share": g.loc[~g["race_eth"].isin(["White", "Unknown"]), W].sum()
            / g.loc[g["race_eth"] != "Unknown", W].sum() if g.loc[g["race_eth"] != "Unknown", W].sum() else np.nan,
            "unknown_race_share": g.loc[g["race_eth"] == "Unknown", W].sum() / n,
            "median_ft_pay": weighted_median(ft["pay_mid"], ft[W]),
            "suppressed_rows_pct": g["suppressed"].mean(),
        }
        for grp in ["Female", "Male"]:
            sub = ft[ft["gender"] == grp]
            row[f"median_ft_pay_{grp.lower()}"] = weighted_median(sub["pay_mid"], sub[W])
        row["gender_median_gap_pct"] = (
            (row["median_ft_pay_male"] - row["median_ft_pay_female"]) / row["median_ft_pay_male"]
            if row["median_ft_pay_male"] else np.nan)
        rows.append(row)
    return pd.DataFrame(rows).sort_values("employees", ascending=False).reset_index(drop=True)
