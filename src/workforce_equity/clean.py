"""Validate, standardize and enrich the raw Local Law 18 table."""
from __future__ import annotations

import logging
import re

import numpy as np
import pandas as pd

from . import config

log = logging.getLogger(__name__)

DISPLAY_TO_FIELD = {v.lower(): k for k, v in config.FIELDS.items()}


class SchemaError(ValueError):
    """Raised when the source data no longer matches the expected schema."""


def standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Accept either API field names or the portal's CSV display names."""
    renamed = {}
    for col in df.columns:
        key = col.strip()
        if key in config.FIELDS:
            renamed[col] = key
        elif key.lower() in DISPLAY_TO_FIELD:
            renamed[col] = DISPLAY_TO_FIELD[key.lower()]
    df = df.rename(columns=renamed)
    missing = [c for c in config.REQUIRED_FIELDS if c not in df.columns]
    if missing:
        raise SchemaError(f"Missing required columns: {missing}")
    return df[config.REQUIRED_FIELDS].copy()


def _parse_band(text: str) -> tuple[float, float]:
    nums = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*\.?\d*", str(text))]
    if len(nums) >= 2:
        return nums[0], nums[1]
    if len(nums) == 1:
        return nums[0], np.nan
    return np.nan, np.nan


def _pay_midpoint(df: pd.DataFrame) -> pd.Series:
    lower = pd.to_numeric(df["lower_pay_band_bound"], errors="coerce")
    upper = pd.to_numeric(df["upper_pay_band_bound"], errors="coerce")
    need = lower.isna()
    if need.any():  # fall back to parsing the band label, e.g. "60000-64999"
        parsed = df.loc[need, "pay_band"].map(_parse_band)
        lower.loc[need] = [p[0] for p in parsed]
        upper.loc[need] = upper.loc[need].fillna(pd.Series([p[1] for p in parsed], index=parsed.index))
    # Open-ended top band: use the lower bound (a conservative estimate).
    upper = upper.where(upper.notna(), lower)
    df["pay_lower"] = lower
    df["pay_upper"] = upper
    return (lower + upper) / 2


def combine_race_ethnicity(race: str, ethnicity: str) -> str:
    """Hispanic or Latino of any race; otherwise the (non-Hispanic) race group."""
    if ethnicity == "Hispanic or Latino":
        return "Hispanic or Latino"
    if race in config.RACE_SHORT:
        return config.RACE_SHORT[race]
    return "Unknown"


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    df = standardize_columns(raw)
    for col in ["agency_name", "eeo_4_job_category", "pay_band", "employee_status",
                "race", "ethnicity", "gender", "number_of_employees"]:
        df[col] = df[col].astype("string").str.strip()

    n0 = len(df)
    df["data_year"] = pd.to_numeric(df["data_year"], errors="coerce")
    df = df.dropna(subset=["data_year", "agency_name"])
    df["data_year"] = df["data_year"].astype(int)

    # Counts: "<5" is suppressed; everything else must be a whole number.
    df["suppressed"] = df["number_of_employees"].eq(config.SUPPRESSED_TOKEN).fillna(False).astype(bool)
    df["reported_count"] = pd.to_numeric(
        df["number_of_employees"].where(~df["suppressed"]).astype(object), errors="coerce").astype(float)
    bad = ~df["suppressed"] & df["reported_count"].isna()
    if bad.any():
        log.warning("Dropping %s rows with unreadable employee counts", int(bad.sum()))
        df = df[~bad]
    for name, value in config.SUPPRESSION_SCENARIOS.items():
        df[f"emp_{name}"] = df["reported_count"].fillna(value).astype(float)
    df["employees"] = df[f"emp_{config.PRIMARY_SCENARIO}"]

    # Categories
    df["eeo4"] = (df["eeo_4_job_category"].str.upper().map(config.EEO4_CANONICAL)
                  .fillna(df["eeo_4_job_category"].str.title()))
    df["race_eth"] = [combine_race_ethnicity(r, e) for r, e in zip(df["race"], df["ethnicity"])]
    df["gender"] = df["gender"].fillna(config.UNKNOWN)
    df["status"] = df["employee_status"].str.replace("-", " ").str.title().str.replace(" ", "-")

    # Pay: annual for full-time, hourly for part-time/seasonal (never mixed in pay metrics).
    df["pay_mid"] = _pay_midpoint(df)
    df["full_time"] = df["status"].eq("Full-Time").fillna(False).astype(bool)
    df["high_paid"] = df["full_time"] & (df["pay_lower"] >= config.HIGH_PAY_THRESHOLD)

    log.info("Cleaned %s of %s rows; %.1f%% of rows suppressed (<5)", len(df), n0, 100 * df["suppressed"].mean())
    return df.reset_index(drop=True)


def quality_report(df: pd.DataFrame) -> pd.DataFrame:
    """Per-year data-quality summary for the methodology tab."""
    g = df.groupby("data_year")
    out = pd.DataFrame({
        "rows": g.size(),
        "agencies": g["agency_name"].nunique(),
        "suppressed_rows_pct": g["suppressed"].mean().mul(100).round(1),
        "employees_low": g["emp_low"].sum().round(0),
        "employees_mid": g["emp_mid"].sum().round(0),
        "employees_high": g["emp_high"].sum().round(0),
        "reported_employees": g["reported_count"].sum().round(0),
    })
    out["share_in_suppressed_cells_pct"] = (100 * (out["employees_mid"] - out["reported_employees"])
                                            / out["employees_mid"]).round(1)
    return out.reset_index()
