"""Central configuration: data source, schema, category maps and analysis thresholds."""
from pathlib import Path

# --- Data source -------------------------------------------------------------
# Local Law 18 Pay and Demographics Report - Agency Report Table (NYC Open Data)
# https://data.cityofnewyork.us/d/423i-ukqr
DATASET_ID = "423i-ukqr"
SOCRATA_URL = f"https://data.cityofnewyork.us/resource/{DATASET_ID}.json"
PAGE_SIZE = 50_000

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
RAW_FILE = RAW_DIR / "ll18_agency_report.csv"
OUTPUT_DIR = PROJECT_ROOT / "outputs"

# --- Schema ------------------------------------------------------------------
# API field names (left) and the display names used in the portal's CSV export (right).
FIELDS = {
    "data_year": "Data Year",
    "agency_name": "Agency Name",
    "eeo_4_job_category": "Equal Employment Opportunity (EEO)-4 Job Category",
    "pay_band": "Pay Band",
    "lower_pay_band_bound": "Lower Pay Band Bound",
    "upper_pay_band_bound": "Upper Pay Band Bound",
    "employee_status": "Employee Status",
    "race": "Race",
    "ethnicity": "Ethnicity",
    "gender": "Gender",
    "number_of_employees": "Number of Employees",
}
REQUIRED_FIELDS = list(FIELDS)

# --- Small-count suppression --------------------------------------------------
# Groups with fewer than five employees are published as "<5". Every metric is
# computed under three imputation scenarios so conclusions can be checked for
# sensitivity to the unknown true counts.
SUPPRESSED_TOKEN = "<5"
SUPPRESSION_SCENARIOS = {"low": 1.0, "mid": 2.5, "high": 4.0}
PRIMARY_SCENARIO = "mid"

# --- Categories ----------------------------------------------------------------
UNKNOWN = "Unknown or Choose Not to Disclose"

# Combined race/ethnicity, following the federal EEO convention: Hispanic or Latino
# of any race first, then non-Hispanic race groups.
RACE_SHORT = {
    "White": "White",
    "Black or African American": "Black",
    "Asian": "Asian",
    "Two or More Races": "Two or More Races",
    "American Indian or Alaska Native": "American Indian / Alaska Native",
    "Native Hawaiian or Pacific Islander": "Native Hawaiian / Pacific Islander",
}
RACE_ETH_ORDER = [
    "White",
    "Black",
    "Hispanic or Latino",
    "Asian",
    "Two or More Races",
    "American Indian / Alaska Native",
    "Native Hawaiian / Pacific Islander",
    "Unknown",
]
REFERENCE_RACE = "White"

EEO4_CANONICAL = {
    "OFFICIALS AND ADMINISTRATORS": "Officials and Administrators",
    "PROFESSIONALS": "Professionals",
    "TECHNICIANS": "Technicians",
    "PROTECTIVE SERVICE": "Protective Service",
    "PARA-PROFESSIONALS": "Paraprofessionals",
    "PARAPROFESSIONALS": "Paraprofessionals",
    "ADMINISTRATIVE SUPPORT": "Administrative Support",
    "SKILLED CRAFT": "Skilled Craft",
    "SERVICE AND MAINTENANCE": "Service and Maintenance",
}
LEADERSHIP_CATEGORY = "Officials and Administrators"

# --- Analysis thresholds ------------------------------------------------------------
HIGH_PAY_THRESHOLD = 100_000      # full-time annual pay counted as "high-paid"
FOUR_FIFTHS = 0.80                # EEOC Uniform Guidelines adverse-impact ratio
MIN_BENCHMARK_SHARE = 0.02        # smallest share of the pool a group needs to be the highest-rate benchmark
MIN_GROUP_SIZE = 30               # smallest group (est. employees) used in ratio tests
MIN_AGENCY_SIZE = 250             # smallest agency (est. employees) shown in agency tables
