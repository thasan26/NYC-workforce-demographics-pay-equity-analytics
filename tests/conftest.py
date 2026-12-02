"""Test fixtures.

``make_fixture`` builds a SMALL SYNTHETIC table with the exact schema of the
NYC Open Data dataset, used only to unit-test the code. It is not real data and
no result in this repository is computed from it.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

RACES = ["White", "Black or African American", "Asian", "Two or More Races", "Unknown or Choose Not to Disclose"]
EEO4 = ["OFFICIALS AND ADMINISTRATORS", "PROFESSIONALS", "ADMINISTRATIVE SUPPORT", "PROTECTIVE SERVICE"]


def make_fixture(seed: int = 7, years=(2021, 2022)) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for year in years:
        for agency in ["DEPT A", "DEPT B", "DEPT C"]:
            for eeo in EEO4:
                base = {"OFFICIALS AND ADMINISTRATORS": 110_000, "PROFESSIONALS": 85_000,
                        "ADMINISTRATIVE SUPPORT": 50_000, "PROTECTIVE SERVICE": 70_000}[eeo]
                for race in RACES:
                    for eth in ["Hispanic or Latino", "Non-Hispanic or Latino"]:
                        for gender in ["Female", "Male"]:
                            lower = int((base + rng.integers(-3, 4) * 5000) // 5000 * 5000)
                            n = int(rng.integers(0, 40))
                            rows.append({
                                "data_year": str(year), "agency_name": agency, "eeo_4_job_category": eeo,
                                "pay_band": f"{lower}-{lower + 4999}", "lower_pay_band_bound": str(lower),
                                "upper_pay_band_bound": str(lower + 4999), "employee_status": "Full-Time",
                                "race": race, "ethnicity": eth, "gender": gender,
                                "number_of_employees": "<5" if n < 5 else str(n),
                            })
        rows.append({"data_year": str(year), "agency_name": "DEPT A", "eeo_4_job_category": "PROFESSIONALS",
                     "pay_band": "17.50-17.99", "lower_pay_band_bound": "17.5", "upper_pay_band_bound": "17.99",
                     "employee_status": "Part-Time", "race": "Asian", "ethnicity": "Non-Hispanic or Latino",
                     "gender": "Female", "number_of_employees": "12"})
    return pd.DataFrame(rows)


@pytest.fixture
def raw():
    return make_fixture()


@pytest.fixture
def cleaned(raw):
    from workforce_equity.clean import clean
    return clean(raw)
