# Findings - NYC government workforce, data year 2022

_Generated December 23, 2026 from the Local Law 18 Pay and Demographics Report (NYC Open Data `423i-ukqr`). Pay figures are band midpoints for full-time staff; head counts use the mid suppression scenario ("<5" = 2.5)._

## Headline

- **Workforce covered:** about 174,123 employees across 36 agencies.
- **Women** are 41.6% of employees with a reported gender and 32.9% of Officials & Administrators.
- **Gender pay gap:** women's average full-time pay is 14.1% below men's ($75,545 vs $87,901). Job sorting (which agencies and EEO-4 job categories women and men work in) accounts for 8.8% of men's average pay; the gap between women and men in the same agency and job category accounts for 5.3%.
- **Four-fifths screen:** 17 group-outcome pairs fall below the 80% impact ratio citywide (see table below).

## Pay gaps by group (full-time)

| Comparison | Raw gap | From job sorting | Within same job cell | Job cells compared |
|---|---|---|---|---|
| Female vs Male | 14.1% | 8.8% | 5.3% | 198 |
| Black vs White | 22.1% | 12.5% | 9.6% | 195 |
| Hispanic or Latino vs White | 16.6% | 9.1% | 7.4% | 195 |
| Asian vs White | 10.1% | 2.4% | 7.7% | 190 |
| Two or More Races vs White | 16.4% | 8.3% | 7.9% | 144 |
| American Indian / Alaska Native vs White | 17.6% | 5.6% | 9.6% | 82 |
| Native Hawaiian / Pacific Islander vs White | 15.1% | 4.4% | 9.5% | 52 |

All three gaps are shown as a share of the reference group's mean pay; positive means the comparison group is paid less. Sorting + within-job = the gap on common-support job cells, which can differ slightly from the raw gap.

## Representation in leadership and high-paid roles

| Group | Share of workforce | Share of leadership | Share of $100k+ roles | Leadership ratio |
|---|---|---|---|---|
| White | 28.2% | 39.7% | 42.3% | 1.41 |
| Black | 27.0% | 17.7% | 14.6% | 0.66 |
| Hispanic or Latino | 21.1% | 17.5% | 19.0% | 0.83 |
| Unknown | 11.7% | 12.2% | 12.6% | 1.04 |
| Asian | 9.6% | 10.7% | 9.8% | 1.12 |
| Two or More Races | 1.6% | 1.6% | 1.2% | 0.96 |
| American Indian / Alaska Native | 0.5% | 0.5% | 0.4% | 0.90 |
| Native Hawaiian / Pacific Islander | 0.2% | 0.1% | 0.1% | 0.75 |

A ratio below 1.00 means the group is under-represented relative to its workforce share.

## Four-fifths (80%) rule flags

| Outcome | Group | Rate | Highest group rate | Impact ratio |
|---|---|---|---|---|
| Pay >= $100k | Black | 17.8% | 48.2% | 0.37 |
| Pay >= $100k | Two or More Races | 23.7% | 48.2% | 0.49 |
| Pay >= $100k | American Indian / Alaska Native | 23.9% | 48.2% | 0.50 |
| Pay >= $100k | Native Hawaiian / Pacific Islander | 27.3% | 48.2% | 0.57 |
| Pay >= $100k | Hispanic or Latino | 29.5% | 48.2% | 0.61 |
| Pay >= $100k | Asian | 32.9% | 48.2% | 0.68 |
| Pay >= $100k | Female | 19.1% | 48.5% | 0.39 |
| Pay >= $100k | Non-binary | 19.4% | 48.5% | 0.40 |
| Officials & Administrators | Black | 8.4% | 17.5% | 0.48 |
| Officials & Administrators | Native Hawaiian / Pacific Islander | 9.8% | 17.5% | 0.56 |
| Officials & Administrators | Hispanic or Latino | 10.5% | 17.5% | 0.60 |
| Officials & Administrators | American Indian / Alaska Native | 11.6% | 17.5% | 0.66 |
| Officials & Administrators | Two or More Races | 12.5% | 17.5% | 0.71 |
| Officials & Administrators | Asian | 13.9% | 17.5% | 0.80 |
| Officials & Administrators | Non-binary | 5.8% | 21.2% | 0.27 |
| Officials & Administrators | Female | 10.2% | 21.2% | 0.48 |
| Officials & Administrators | Male | 14.2% | 21.2% | 0.67 |

The four-fifths rule is a screening heuristic from the EEOC Uniform Guidelines, used here on workforce outcomes rather than a single selection procedure. A flag marks where to look closer; it is not a finding of discrimination.

## How robust is this to suppressed counts?

About 79% of rows in 2022 are published as "<5". Re-running every headline metric with those rows set to 1, 2.5 and 4 employees gives:

| Metric | Low (1) | Mid (2.5) | High (4) |
|---|---|---|---|
| employees | 150,324 | 174,123 | 197,922 |
| agencies | 36 | 36 | 36 |
| female_share | 40.6% | 41.6% | 42.4% |
| female_share_leadership | 27.3% | 32.9% | 36.2% |
| gender_raw_gap_pct | 16.4% | 14.1% | 12.4% |
| gender_within_job_gap_pct | 5.7% | 5.3% | 4.9% |
| gender_sorting_gap_pct | 10.7% | 8.8% | 7.6% |
| race_groups_below_80pct_high_pay | 6 | 6 | 6 |
| female_high_pay_impact_ratio | 0.35 | 0.39 | 0.43 |

## Limits

- Pay is estimated from $5,000 bands, not exact salaries; part-time and seasonal staff are excluded from pay metrics because their pay is hourly.
- Agency x EEO-4 category is a coarse definition of "same job"; civil service title, tenure and overtime are not in this table, so the within-job gap is an upper-bound screen.
- Race, ethnicity and gender are self-reported; a large "Unknown" share in an agency weakens its comparisons.
