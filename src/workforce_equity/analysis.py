"""Run every analysis and collect the results, including suppression sensitivity."""
from __future__ import annotations

import logging

import pandas as pd

from . import config, metrics, paygap
from .clean import quality_report

log = logging.getLogger(__name__)

DISSIMILARITY_PAIRS = [
    ("D_female_vs_male", "gender", ("Female", "Male")),
    ("D_black_vs_white", "race_eth", ("Black", "White")),
    ("D_hispanic_vs_white", "race_eth", ("Hispanic or Latino", "White")),
    ("D_asian_vs_white", "race_eth", ("Asian", "White")),
]


def with_scenario(df: pd.DataFrame, scenario: str) -> pd.DataFrame:
    out = df.copy()
    out["employees"] = out[f"emp_{scenario}"]
    return out


def headline(df: pd.DataFrame, year: int) -> dict:
    """The handful of numbers the report leads with."""
    d = df[df["data_year"] == year]
    known = d[d["gender"].isin(["Female", "Male"])]
    gender_gap = paygap.decompose_gap(df, year, "gender", "Male", "Female")
    ai = metrics.adverse_impact(df, year, "race_eth")
    ai_g = metrics.adverse_impact(df, year, "gender")
    lead = d[(d["eeo4"] == config.LEADERSHIP_CATEGORY) & d["gender"].isin(["Female", "Male"])]
    return {
        "employees": d["employees"].sum(),
        "agencies": d["agency_name"].nunique(),
        "female_share": known.loc[known["gender"] == "Female", "employees"].sum() / known["employees"].sum(),
        "female_share_leadership": lead.loc[lead["gender"] == "Female", "employees"].sum() / lead["employees"].sum()
        if lead["employees"].sum() else float("nan"),
        "gender_raw_gap_pct": gender_gap["raw_gap_pct"],
        "gender_within_job_gap_pct": gender_gap["within_job_gap_pct"],
        "gender_sorting_gap_pct": gender_gap["sorting_gap_pct"],
        "race_groups_below_80pct_high_pay": int(ai["flag_below_80pct"].sum()),
        "female_high_pay_impact_ratio": float(ai_g.set_index("group")["impact_ratio"].get("Female", float("nan"))),
    }


def sensitivity(df: pd.DataFrame, year: int) -> pd.DataFrame:
    rows = {}
    for scenario in config.SUPPRESSION_SCENARIOS:
        rows[scenario] = headline(with_scenario(df, scenario), year)
    out = pd.DataFrame(rows)
    out["range"] = out.max(axis=1) - out.min(axis=1)
    return out.reset_index().rename(columns={"index": "metric"})


def run(df: pd.DataFrame, year: int | None = None) -> dict:
    years = sorted(df["data_year"].unique())
    year = year or years[-1]
    if year not in years:
        raise ValueError(f"Year {year} not in data (available: {years})")
    log.info("Analyzing data year %s (%s years available)", year, len(years))
    d = with_scenario(df, config.PRIMARY_SCENARIO)
    res = {
        "year": year,
        "years": years,
        "quality": quality_report(df),
        "headline": headline(d, year),
        "trend": metrics.citywide_trend(d),
        "eeo4_race": metrics.eeo4_composition(d, year, "race_eth"),
        "eeo4_gender": metrics.eeo4_composition(d, year, "gender"),
        "pipeline_race": metrics.leadership_pipeline(d, year, "race_eth"),
        "pipeline_gender": metrics.leadership_pipeline(d, year, "gender"),
        "impact": pd.concat([
            metrics.adverse_impact(d, year, "race_eth", "high_paid"),
            metrics.adverse_impact(d, year, "gender", "high_paid"),
            metrics.adverse_impact(d, year, "race_eth", "leadership"),
            metrics.adverse_impact(d, year, "gender", "leadership"),
        ], ignore_index=True),
        "impact_by_agency": pd.concat([
            metrics.adverse_impact(d, year, "race_eth", "high_paid", by="agency_name"),
            metrics.adverse_impact(d, year, "gender", "high_paid", by="agency_name"),
        ], ignore_index=True),
        "dissimilarity": metrics.dissimilarity(d, year, DISSIMILARITY_PAIRS),
        "scorecard": metrics.agency_scorecard(d, year),
        "pay_race": paygap.pay_summary(d, year, "race_eth"),
        "pay_gender": paygap.pay_summary(d, year, "gender"),
        "decomposition": paygap.all_decompositions(d, year),
        "decomposition_trend": pd.DataFrame(
            [paygap.decompose_gap(d, y, "gender", "Male", "Female") for y in years]),
        "regression": paygap.regression(d, year),
        "sensitivity": sensitivity(df, year),
    }
    return res
