import pandas as pd
import pytest

from workforce_equity import config
from workforce_equity.clean import SchemaError, clean, combine_race_ethnicity, standardize_columns


def test_portal_display_names_are_accepted(raw):
    renamed = raw.rename(columns=config.FIELDS)
    assert list(standardize_columns(renamed).columns) == config.REQUIRED_FIELDS


def test_missing_column_raises(raw):
    with pytest.raises(SchemaError):
        standardize_columns(raw.drop(columns=["gender"]))


def test_suppression_scenarios(cleaned):
    sup = cleaned[cleaned["suppressed"]]
    assert len(sup) > 0
    assert (sup["emp_low"] == 1).all() and (sup["emp_mid"] == 2.5).all() and (sup["emp_high"] == 4).all()
    rep = cleaned[~cleaned["suppressed"]]
    assert (rep["emp_low"] == rep["emp_high"]).all()


@pytest.mark.parametrize("race,eth,expected", [
    ("White", "Hispanic or Latino", "Hispanic or Latino"),
    ("Black or African American", "Non-Hispanic or Latino", "Black"),
    ("Asian", "Unknown or Choose Not to Disclose", "Asian"),
    ("Unknown or Choose Not to Disclose", "Non-Hispanic or Latino", "Unknown"),
])
def test_race_ethnicity(race, eth, expected):
    assert combine_race_ethnicity(race, eth) == expected


def test_pay_midpoint_and_flags(cleaned):
    ft = cleaned[cleaned["full_time"]]
    assert ((ft["pay_mid"] - ft["pay_lower"]) == 2499.5).all()
    assert (cleaned.loc[cleaned["high_paid"], "pay_lower"] >= config.HIGH_PAY_THRESHOLD).all()
    assert not cleaned.loc[~cleaned["full_time"], "high_paid"].any()


def test_band_label_fallback():
    raw = pd.DataFrame([{**{k: "x" for k in config.FIELDS}, "data_year": "2022", "pay_band": "60000-64999",
                         "lower_pay_band_bound": None, "upper_pay_band_bound": None,
                         "employee_status": "Full-Time", "number_of_employees": "7"}])
    out = clean(raw)
    assert out.loc[0, "pay_mid"] == pytest.approx(62499.5)
