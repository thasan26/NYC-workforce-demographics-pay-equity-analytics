# Methodology

## 1. Source and grain

The Local Law 18 Agency Report Table (`423i-ukqr`) is an annual December 31 snapshot of City agency employees
(plus seasonal employees active on June 30). Each row is a *group* of employees sharing agency, EEO-4 job
category, pay band, employment status, race, ethnicity and gender, with a head count. This project never sees
individual records.

## 2. Cleaning

| Step | Rule |
|---|---|
| Schema | Accepts API field names or the portal's CSV display names; fails loudly if a required column is missing. |
| Counts | `"<5"` marks a suppressed group. Three scenarios are kept: low = 1, mid = 2.5 (default), high = 4. |
| Race/ethnicity | Hispanic or Latino (any race) first; otherwise the reported race; "Unknown" if race is unknown and ethnicity is not Hispanic. |
| EEO-4 | Upper-case labels mapped to canonical names (e.g. `PARA-PROFESSIONALS` -> Paraprofessionals). |
| Pay | Midpoint of the band's lower and upper bounds; falls back to parsing the band label; an open-ended top band uses its lower bound. |
| High pay | Full-time and lower bound >= $100,000. |

## 3. Metrics

**Representation ratio** = group's share of an outcome / group's share of the workforce. Values below 1 mean
under-representation.

**Four-fifths screen** (EEOC Uniform Guidelines, 29 CFR 1607.4(D)). For each group *g* among full-time staff:
rate(g) = employees reaching the outcome / employees. Impact ratio = rate(g) / max over groups of rate.
Ratios under 0.80 are flagged. "Unknown" groups and groups under 30 employees are excluded.
The benchmark (highest rate) comes only from groups with at least 2% of the pool, so a very small group cannot set it. The rule was
written for selection procedures; applying it to workforce outcomes is a screening convention, not a legal test.

**Duncan index of dissimilarity** for groups *a* and *b* across EEO-4 categories *c* within an agency:

    D = 0.5 * sum_c | a_c / A - b_c / B |

D is the share of either group that would have to change job category for both to be distributed identically.

**Pay-gap decomposition.** With p_g(c) the share of group g in job cell c (agency x EEO-4 category) and m_g(c)
its mean pay:

    gap = sum_c [p_ref(c) - p_cmp(c)] * m_ref(c)   +   sum_c p_cmp(c) * [m_ref(c) - m_cmp(c)]
          (job sorting)                                (within the same job cell)

Both terms are computed on job cells where both groups are present ("common support"). The share of each
group outside common support is reported. Results are expressed as a share of the reference group's mean pay.

**Regression.** Weighted least squares on log(pay midpoint), weights = head count, standard errors clustered by
agency. Coefficients are converted to percentage differences, exp(b) - 1, with 95% confidence intervals.
Reference groups: Male, White.

## 4. Sensitivity to suppression

Every headline metric is recomputed with suppressed groups set to 1, 2.5 and 4 employees. If a conclusion
holds across all three, it does not depend on the unknown true counts.

## 5. Limitations

- Pay is banded ($5,000), so means and gaps are estimates with up to about $2,500 of rounding per group.
- Agency x EEO-4 category is a coarse definition of "same job"; civil service title, tenure, overtime and
  location are not available, so the within-job gap should be read as an upper-bound screen.
- Demographics are voluntarily self-reported; agencies with high "Unknown" shares support weaker comparisons.
- Part-time and seasonal employees are included in representation metrics but excluded from pay metrics.
