"""Write the Excel workbook, interactive HTML dashboard, README charts and findings memo."""
from __future__ import annotations

import html
import json
import logging
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402

from . import config  # noqa: E402

log = logging.getLogger(__name__)

# Validated categorical palette (fixed order) + a neutral for "Unknown".
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
NEUTRAL = "#9c9c9c"
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
GROUP_COLOR = {g: SERIES[i] for i, g in enumerate(config.RACE_ETH_ORDER[:-1])}
GROUP_COLOR.update({"Unknown": NEUTRAL, "Female": SERIES[1], "Male": SERIES[0]})


def pct(x: float, digits: int = 1) -> str:
    return "n/a" if pd.isna(x) else f"{100 * x:.{digits}f}%"


def money(x: float) -> str:
    return "n/a" if pd.isna(x) else f"${x:,.0f}"


# ----------------------------------------------------------------------------- findings
def findings_markdown(res: dict) -> str:
    h, y = res["headline"], res["year"]
    dec = res["decomposition"].set_index("comparison")
    g = dec.loc["Female vs Male"]
    pipe = res["pipeline_race"].set_index("group")
    imp = res["impact"]
    flagged = imp[imp["flag_below_80pct"]]
    sens = res["sensitivity"].set_index("metric")
    lines = [
        f"# Findings - NYC government workforce, data year {y}",
        "",
        f"_Generated {date.today():%B %d, %Y} from the Local Law 18 Pay and Demographics Report "
        f"(NYC Open Data `{config.DATASET_ID}`). Pay figures are band midpoints for full-time staff; "
        "head counts use the mid suppression scenario (\"<5\" = 2.5)._",
        "",
        "## Headline",
        "",
        f"- **Workforce covered:** about {h['employees']:,.0f} employees across {h['agencies']} agencies.",
        f"- **Women** are {pct(h['female_share'])} of employees with a reported gender and "
        f"{pct(h['female_share_leadership'])} of Officials & Administrators.",
        f"- **Gender pay gap:** women's average full-time pay is {pct(abs(g['raw_gap_pct']))} "
        f"{'below' if g['raw_gap_pct'] >= 0 else 'above'} men's "
        f"({money(g['comparison_mean_pay'])} vs {money(g['reference_mean_pay'])}). "
        f"Job sorting (which agencies and EEO-4 job categories women and men work in) accounts for "
        f"{pct(g['sorting_gap_pct'])} of men's average pay; the gap between women and men in the same "
        f"agency and job category accounts for {pct(g['within_job_gap_pct'])}.",
        f"- **Four-fifths screen:** {len(flagged)} group-outcome pairs fall below the 80% impact ratio "
        "citywide (see table below).",
        "",
        "## Pay gaps by group (full-time)",
        "",
        "| Comparison | Raw gap | From job sorting | Within same job cell | Job cells compared |",
        "|---|---|---|---|---|",
    ]
    for comp, r in dec.iterrows():
        lines.append(f"| {comp} | {pct(r['raw_gap_pct'])} | {pct(r['sorting_gap_pct'])} | "
                     f"{pct(r['within_job_gap_pct'])} | {int(r['job_cells_compared'])} |")
    lines += ["", "All three gaps are shown as a share of the reference group's mean pay; positive means the "
              "comparison group is paid less. Sorting + within-job = the gap on common-support job cells, "
              "which can differ slightly from the raw gap.", "",
              "## Representation in leadership and high-paid roles", "",
              "| Group | Share of workforce | Share of leadership | Share of $100k+ roles | Leadership ratio |",
              "|---|---|---|---|---|"]
    for grp, r in pipe.iterrows():
        lines.append(f"| {grp} | {pct(r['share_of_workforce'])} | {pct(r['share_of_leadership'])} | "
                     f"{pct(r['share_of_high_paid'])} | {r['leadership_ratio']:.2f} |")
    lines += ["", "A ratio below 1.00 means the group is under-represented relative to its workforce share.", "",
              "## Four-fifths (80%) rule flags", ""]
    if flagged.empty:
        lines.append("No group falls below the 80% threshold citywide.")
    else:
        lines += ["| Outcome | Group | Rate | Highest group rate | Impact ratio |", "|---|---|---|---|---|"]
        for _, r in flagged.iterrows():
            lines.append(f"| {r['outcome']} | {r['group']} | {pct(r['rate'])} | {pct(r['highest_rate'])} | "
                         f"{r['impact_ratio']:.2f} |")
    lines += ["", "The four-fifths rule is a screening heuristic from the EEOC Uniform Guidelines, used here on "
              "workforce outcomes rather than a single selection procedure. A flag marks where to look "
              "closer; it is not a finding of discrimination.", "",
              "## How robust is this to suppressed counts?", "",
              f"About {res['quality'].set_index('data_year').loc[y, 'suppressed_rows_pct']:.0f}% of rows in {y} are published as "
              "\"<5\". Re-running every headline metric with those rows set to 1, 2.5 and 4 employees gives:", "",
              "| Metric | Low (1) | Mid (2.5) | High (4) |", "|---|---|---|---|"]
    for m, r in sens.iterrows():
        if m in ("employees", "agencies", "race_groups_below_80pct_high_pay"):
            fmt = (lambda v: f"{v:,.0f}")
        elif "ratio" in m:
            fmt = (lambda v: f"{v:.2f}")
        else:
            fmt = pct
        lines.append(f"| {m} | {fmt(r['low'])} | {fmt(r['mid'])} | {fmt(r['high'])} |")
    lines += ["", "## Limits", "",
              "- Pay is estimated from $5,000 bands, not exact salaries; part-time and seasonal staff are "
              "excluded from pay metrics because their pay is hourly.",
              "- Agency x EEO-4 category is a coarse definition of \"same job\"; civil service title, tenure "
              "and overtime are not in this table, so the within-job gap is an upper-bound screen.",
              "- Race, ethnicity and gender are self-reported; a large \"Unknown\" share in an agency weakens "
              "its comparisons.", ""]
    return "\n".join(lines)


# ----------------------------------------------------------------------------- excel
def write_excel(res: dict, path: Path, clean_df: pd.DataFrame) -> None:
    y = res["year"]
    with pd.ExcelWriter(path, engine="xlsxwriter") as xw:
        wb = xw.book
        hdr = wb.add_format({"bold": True, "bg_color": "#0e3d7e", "font_color": "#ffffff", "border": 1,
                             "text_wrap": True, "valign": "top"})
        pct_f = wb.add_format({"num_format": "0.0%"})
        money_f = wb.add_format({"num_format": "$#,##0"})
        num_f = wb.add_format({"num_format": "#,##0"})
        dec_f = wb.add_format({"num_format": "0.00"})
        title_f = wb.add_format({"bold": True, "font_size": 14})
        wrap_f = wb.add_format({"text_wrap": True, "valign": "top"})
        flag_f = wb.add_format({"bg_color": "#fde2e2", "font_color": "#9c0006"})

        def sheet(name: str, df: pd.DataFrame, note: str, formats: dict | None = None) -> None:
            df.to_excel(xw, sheet_name=name, index=False, startrow=2)
            ws = xw.sheets[name]
            ws.write(0, 0, note, title_f)
            for j, col in enumerate(df.columns):
                ws.write(2, j, str(col).replace("_", " "), hdr)
                fmt = None
                for key, f in (formats or {}).items():
                    if key in str(col):
                        fmt = f
                width = max(12, min(45, int(df[col].astype(str).str.len().quantile(0.9)) + 2 if len(df) else 12,
                                    len(str(col)) + 2))
                ws.set_column(j, j, width, fmt)
            ws.freeze_panes(3, 1)
            if len(df):
                ws.autofilter(2, 0, 2 + len(df), len(df.columns) - 1)

        notes = pd.DataFrame({"Item": [
            "Source", "Data year analyzed", "Rows", "Pay", "Suppression", "Four-fifths rule", "Decomposition",
            "Regression", "Generated"], "Detail": [
            f"NYC Open Data, Local Law 18 Pay and Demographics Report - Agency Report Table ({config.DATASET_ID})",
            str(y), f"{len(clean_df):,} grouped rows, years {res['years'][0]}-{res['years'][-1]}",
            "Midpoint of each $5,000 band, full-time employees only",
            "Rows published as '<5' counted as 2.5 (sensitivity tab re-runs with 1 and 4)",
            f"Rate of reaching pay >= ${config.HIGH_PAY_THRESHOLD:,} or leadership; ratio < 0.80 flagged; "
            f"groups under {config.MIN_GROUP_SIZE} excluded",
            "Gap split into job sorting (agency x EEO-4 category) and within-job pay difference",
            "WLS on log pay, agency-clustered SEs; model B adds agency and job-category fixed effects",
            f"{date.today():%Y-%m-%d}"]})
        sheet("About", notes, "NYC Government Workforce Demographics & Pay Equity Analysis")
        xw.sheets["About"].set_column(1, 1, 110, wrap_f)

        sheet("Data_Quality", res["quality"], "Data quality by year", {"pct": dec_f, "employees": num_f})

        trend = res["trend"]
        race_tr = trend[trend["dimension"] == "Race/Ethnicity"].pivot(index="data_year", columns="group",
                                                                     values="share").reset_index()
        race_tr = race_tr[["data_year"] + [g for g in config.RACE_ETH_ORDER if g in race_tr.columns]]
        sheet("Trend_Race", race_tr, "Workforce share by race/ethnicity, by year", {
            c: pct_f for c in race_tr.columns if c != "data_year"})
        ws = xw.sheets["Trend_Race"]
        chart = wb.add_chart({"type": "line"})
        for j, col in enumerate(race_tr.columns[1:], start=1):
            chart.add_series({"name": ["Trend_Race", 2, j],
                              "categories": ["Trend_Race", 3, 0, 2 + len(race_tr), 0],
                              "values": ["Trend_Race", 3, j, 2 + len(race_tr), j],
                              "line": {"color": GROUP_COLOR.get(col, NEUTRAL), "width": 2},
                              "marker": {"type": "circle", "size": 5,
                                         "fill": {"color": GROUP_COLOR.get(col, NEUTRAL)},
                                         "border": {"color": GROUP_COLOR.get(col, NEUTRAL)}}})
        chart.set_title({"name": "Share of City workforce by race/ethnicity"})
        chart.set_y_axis({"num_format": "0%", "major_gridlines": {"visible": True, "line": {"color": GRID}}})
        chart.set_size({"width": 760, "height": 380})
        ws.insert_chart(len(race_tr) + 5, 0, chart)

        for key, name, note in [("pipeline_race", "Pipeline_Race", "Race/ethnicity: workforce vs leadership vs $100k+"),
                                ("pipeline_gender", "Pipeline_Gender", "Gender: workforce vs leadership vs $100k+")]:
            sheet(name, res[key], note, {"share": pct_f, "ratio": dec_f, "workforce": num_f})

        imp = res["impact"]
        sheet("FourFifths_Citywide", imp, f"Four-fifths rule screen, citywide ({y})",
              {"rate": pct_f, "impact_ratio": dec_f, "employees": num_f})
        ws = xw.sheets["FourFifths_Citywide"]
        ci = list(imp.columns).index("impact_ratio")
        ws.conditional_format(3, ci, 2 + len(imp), ci, {"type": "cell", "criteria": "<", "value": 0.8,
                                                         "format": flag_f})
        iba = res["impact_by_agency"]
        sheet("FourFifths_Agency", iba, "Four-fifths screen by agency (pay >= $100k)",
              {"rate": pct_f, "impact_ratio": dec_f, "employees": num_f})
        ci = list(iba.columns).index("impact_ratio")
        xw.sheets["FourFifths_Agency"].conditional_format(3, ci, 2 + len(iba), ci, {
            "type": "cell", "criteria": "<", "value": 0.8, "format": flag_f})

        sheet("PayGap_Decomposition", res["decomposition"], "Pay gap: job sorting vs within-job",
              {"pct": pct_f, "share": pct_f, "dollars": money_f, "pay": money_f})
        sheet("PayGap_Trend", res["decomposition_trend"], "Gender pay gap decomposition by year",
              {"pct": pct_f, "share": pct_f, "dollars": money_f, "pay": money_f})
        sheet("Regression", res["regression"], "Adjusted pay differences (WLS, log pay)",
              {"pct_difference": pct_f, "ci_": pct_f, "p_value": wb.add_format({"num_format": "0.0000"}),
               "r_squared": dec_f})
        sheet("Pay_by_Group", pd.concat([res["pay_gender"].assign(dimension="Gender"),
                                         res["pay_race"].assign(dimension="Race/Ethnicity")]),
              "Full-time pay by group", {"pay": money_f, "employees": num_f})
        sheet("Agency_Scorecard", res["scorecard"], f"Agency scorecard ({y}, agencies with "
              f"{config.MIN_AGENCY_SIZE}+ employees)", {"share": pct_f, "pay": money_f, "gap": pct_f,
                                                         "employees": num_f, "pct": pct_f})
        ws = xw.sheets["Agency_Scorecard"]
        sc = res["scorecard"]
        for col in ["female_share", "female_share_leadership", "people_of_color_share"]:
            j = list(sc.columns).index(col)
            ws.conditional_format(3, j, 2 + len(sc), j, {"type": "3_color_scale", "min_color": "#cce3fd",
                                                         "mid_color": "#6aabf1", "max_color": "#1757ac"})
        sheet("Segregation_Index", res["dissimilarity"], "Occupational segregation (Duncan D across EEO-4 "
              "categories; 0 = integrated, 1 = segregated)", {"D_": dec_f, "employees": num_f})
        sheet("EEO4_Race", res["eeo4_race"], "Race/ethnicity mix within each EEO-4 job category",
              {c: pct_f for c in res["eeo4_race"].columns if c not in ("eeo4", "employees")} | {"employees": num_f})
        sheet("EEO4_Gender", res["eeo4_gender"], "Gender mix within each EEO-4 job category",
              {c: pct_f for c in res["eeo4_gender"].columns if c not in ("eeo4", "employees")} | {"employees": num_f})
        sheet("Sensitivity", res["sensitivity"], "Headline metrics under low / mid / high suppression imputation")

        # Flat table for building PivotTables in Excel (Insert > PivotTable).
        pivot_cols = ["data_year", "agency_name", "eeo4", "status", "race_eth", "race", "ethnicity", "gender",
                      "pay_band", "pay_mid", "high_paid", "suppressed", "employees"]
        flat = clean_df[pivot_cols]
        flat.to_excel(xw, sheet_name="Pivot_Data", index=False)
        ws = xw.sheets["Pivot_Data"]
        ws.add_table(0, 0, len(flat), len(pivot_cols) - 1, {
            "name": "WorkforceData", "style": "Table Style Light 9",
            "columns": [{"header": c} for c in pivot_cols]})
        ws.freeze_panes(1, 0)
    log.info("Wrote %s", path)


# ----------------------------------------------------------------------------- charts (PNG)
def _style(ax) -> None:
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color(GRID)
    ax.spines["bottom"].set_color(MUTED)
    ax.tick_params(colors=MUTED)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def write_pngs(res: dict, outdir: Path) -> list[Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    paths = []
    # 1. Leadership pipeline by race/ethnicity
    p = res["pipeline_race"]
    p = p[p["group"] != "Unknown"]
    fig, ax = plt.subplots(figsize=(10, 4.6), dpi=150)
    x = range(len(p))
    width = 0.27
    for i, (col, label) in enumerate([("share_of_workforce", "Workforce"),
                                      ("share_of_leadership", "Officials & Administrators"),
                                      ("share_of_high_paid", "Paid $100k+")]):
        ax.bar([k + (i - 1) * width for k in x], p[col], width=width - 0.03, color=SERIES[i], label=label)
    ax.set_xticks(list(x), [g.replace(" / ", "/\n").replace(" or ", " or\n") for g in p["group"]], fontsize=8)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_title(f"Who reaches leadership and $100k+ pay? (data year {res['year']})", loc="left", color=TEXT)
    ax.legend(frameon=False, ncol=3, loc="upper right")
    _style(ax)
    fig.tight_layout()
    paths.append(outdir / "pipeline_race.png")
    fig.savefig(paths[-1])
    plt.close(fig)

    # 2. Gender pay gap decomposition over time
    t = res["decomposition_trend"]
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=150)
    x = list(range(len(t)))
    ax.bar([k - 0.2 for k in x], t["sorting_dollars"], width=0.37, color=SERIES[0], label="Job sorting")
    ax.bar([k + 0.2 for k in x], t["within_job_dollars"], width=0.37, color=SERIES[1], label="Within same job cell")
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.set_xticks(x, t["year"].astype(str))
    ax.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("${x:,.0f}"))
    ax.set_title("Gender pay gap (men minus women, full-time mean): where it comes from", loc="left", color=TEXT)
    ax.set_ylim(top=ax.get_ylim()[1] * 1.15)
    ax.legend(frameon=False, ncol=2, loc="upper right")
    _style(ax)
    fig.tight_layout()
    paths.append(outdir / "gender_gap_decomposition.png")
    fig.savefig(paths[-1])
    plt.close(fig)

    # 3. Four-fifths impact ratios (high pay, race/ethnicity)
    imp = res["impact"]
    imp = imp[(imp["outcome"] == "Pay >= $100k")].sort_values("impact_ratio")
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=150)
    colors = [SERIES[7] if f else SERIES[0] for f in imp["flag_below_80pct"]]
    ax.barh(imp["group"], imp["impact_ratio"], color=colors, height=0.6)
    ax.axvline(config.FOUR_FIFTHS, color=TEXT, linestyle="--", linewidth=1)
    ax.text(config.FOUR_FIFTHS + 0.01, len(imp) - 0.45, "80% threshold", color=TEXT, fontsize=8, va="bottom")
    ax.set_ylim(-0.6, len(imp) + 0.1)
    for i, v in enumerate(imp["impact_ratio"]):
        ax.text(v + 0.01, i, f"{v:.2f}", va="center", fontsize=8, color=TEXT)
    ax.set_xlim(0, max(1.12, imp["impact_ratio"].max() + 0.12))
    ax.set_title("Four-fifths screen: rate of reaching $100k+ pay vs the highest-rate group (2%+ of staff)", loc="left", color=TEXT)
    _style(ax)
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=GRID)
    fig.tight_layout()
    paths.append(outdir / "four_fifths.png")
    fig.savefig(paths[-1])
    plt.close(fig)
    return paths


# ----------------------------------------------------------------------------- dashboard (HTML)
def _layout(fig: go.Figure, title: str, yfmt: str | None = None, height: int = 420) -> go.Figure:
    fig.update_layout(title={"text": title, "x": 0, "font": {"size": 15, "color": TEXT}},
                      template="plotly_white", height=height, margin={"l": 60, "r": 20, "t": 60, "b": 50},
                      font={"family": "Inter, system-ui, sans-serif", "color": TEXT},
                      legend={"orientation": "h", "y": -0.18}, hovermode="closest")
    fig.update_xaxes(showgrid=False, linecolor=MUTED)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    if yfmt:
        fig.update_yaxes(tickformat=yfmt)
    return fig


def dashboard_html(res: dict) -> str:
    y, h = res["year"], res["headline"]
    figs = []

    tr = res["trend"]
    fig = go.Figure()
    race = tr[tr["dimension"] == "Race/Ethnicity"]
    for grp in config.RACE_ETH_ORDER:
        s = race[race["group"] == grp]
        if s.empty:
            continue
        fig.add_trace(go.Scatter(x=s["data_year"], y=s["share"], name=grp, mode="lines+markers",
                                 line={"color": GROUP_COLOR[grp], "width": 2}, marker={"size": 8},
                                 hovertemplate="%{x}: %{y:.1%}<extra>" + grp + "</extra>"))
    fig.update_xaxes(dtick=1)
    figs.append(_layout(fig, "Workforce share by race/ethnicity", ".0%"))

    p = res["pipeline_race"]
    p = p[p["group"] != "Unknown"]
    fig = go.Figure()
    for i, (col, label) in enumerate([("share_of_workforce", "Workforce"),
                                      ("share_of_leadership", "Officials & Administrators"),
                                      ("share_of_high_paid", "Paid $100k+")]):
        fig.add_trace(go.Bar(x=[g.replace(" or ", " or<br>").replace(" / ", " /<br>").replace("Two or More", "Two or<br>More")
                                if len(g) > 10 else g for g in p["group"]], y=p[col], name=label, marker_color=SERIES[i],
                             hovertemplate="%{x}<br>" + label + ": %{y:.1%}<extra></extra>"))
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.05)
    figs.append(_layout(fig, f"Leadership and high-pay pipeline by race/ethnicity ({y})", ".0%"))

    t = res["decomposition_trend"]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=t["year"], y=t["sorting_dollars"], name="Job sorting", marker_color=SERIES[0],
                         hovertemplate="%{x}: $%{y:,.0f}<extra>Job sorting</extra>"))
    fig.add_trace(go.Bar(x=t["year"], y=t["within_job_dollars"], name="Within same job cell",
                         marker_color=SERIES[1], hovertemplate="%{x}: $%{y:,.0f}<extra>Within job</extra>"))
    fig.update_layout(barmode="group")
    fig.update_xaxes(dtick=1)
    figs.append(_layout(fig, "Gender pay gap (men minus women): job sorting vs within-job", "$,.0f"))

    imp = res["impact"]
    fig = go.Figure()
    for i, outcome in enumerate(imp["outcome"].unique()):
        s = imp[imp["outcome"] == outcome]
        fig.add_trace(go.Scatter(x=s["impact_ratio"], y=s["group"], mode="markers", name=outcome,
                                 marker={"size": 11, "color": SERIES[i], "line": {"color": "#fff", "width": 2}},
                                 customdata=s[["rate", "highest_rate"]],
                                 hovertemplate="%{y}<br>Impact ratio %{x:.2f}<br>Rate %{customdata[0]:.1%} vs "
                                               "highest %{customdata[1]:.1%}<extra>" + outcome + "</extra>"))
    fig.add_vline(x=config.FOUR_FIFTHS, line_dash="dash", line_color=TEXT,
                  annotation_text="80% threshold", annotation_position="top")
    fig.update_xaxes(range=[0, 1.1], gridcolor=GRID, showgrid=True)
    figs.append(_layout(fig, "Four-fifths (80%) rule screen, citywide", None, 460))

    reg = res["regression"]
    fig = go.Figure()
    for i, model in enumerate(reg["model"].unique()):
        s = reg[reg["model"] == model]
        fig.add_trace(go.Scatter(
            x=s["pct_difference"], y=s["group"], mode="markers", name=model,
            marker={"size": 10, "color": SERIES[i]},
            error_x={"type": "data", "symmetric": False, "array": s["ci_high"] - s["pct_difference"],
                     "arrayminus": s["pct_difference"] - s["ci_low"], "color": SERIES[i]},
            hovertemplate="%{y}: %{x:.1%}<extra>" + model + "</extra>"))
    fig.add_vline(x=0, line_color=MUTED)
    fig.update_xaxes(tickformat=".0%", showgrid=True, gridcolor=GRID)
    figs.append(_layout(fig, "Pay difference vs reference group (Male / White), with 95% CI", None, 460))

    chart_divs = [f.to_html(full_html=False, include_plotlyjs=False, config={"displayModeBar": False})
                  for f in figs]

    sc = res["scorecard"].copy()
    cols = [("agency_name", "Agency", str), ("employees", "Employees", lambda v: f"{v:,.0f}"),
            ("female_share", "Women", pct), ("female_share_leadership", "Women in leadership", pct),
            ("people_of_color_share", "People of color", pct), ("median_ft_pay", "Median FT pay", money),
            ("gender_median_gap_pct", "Gender median gap", pct), ("unknown_race_share", "Race unknown", pct)]
    head = "".join(f"<th data-col='{i}'>{html.escape(lbl)}</th>" for i, (_, lbl, _) in enumerate(cols))
    body = []
    for _, r in sc.iterrows():
        cells = []
        for c, _, f in cols:
            v = r[c]
            sort = "" if pd.isna(v) else (v if isinstance(v, str) else f"{float(v):.6f}")
            cells.append(f"<td data-sort='{html.escape(str(sort))}'>{html.escape(f(v))}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")

    kpis = [("Employees covered", f"{h['employees']:,.0f}"), ("Agencies", f"{h['agencies']}"),
            ("Women in workforce", pct(h["female_share"])),
            ("Women in leadership", pct(h["female_share_leadership"])),
            ("Gender pay gap (raw)", pct(h["gender_raw_gap_pct"])),
            ("Gap within same job cell", pct(h["gender_within_job_gap_pct"]))]
    kpi_html = "".join(f"<div class='kpi'><div class='v'>{v}</div><div class='l'>{html.escape(l)}</div></div>"
                       for l, v in kpis)
    meta = json.dumps({"year": int(y), "years": [int(v) for v in res["years"]]})
    from plotly.offline import get_plotlyjs
    PLOTLY_JS = get_plotlyjs()  # embedded so the dashboard works offline
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>NYC Government Workforce Equity Dashboard</title>
<script>{PLOTLY_JS}</script>
<style>
 :root{{--text:{TEXT};--muted:{MUTED};--grid:{GRID};--accent:#0e3d7e}}
 body{{font-family:Inter,system-ui,-apple-system,Segoe UI,sans-serif;color:var(--text);margin:0;background:#fafafa}}
 header{{background:var(--accent);color:#fff;padding:28px 40px}} header h1{{margin:0 0 6px;font-size:24px}}
 header p{{margin:0;opacity:.85;font-size:14px}} main{{max-width:1180px;margin:0 auto;padding:24px 40px 60px}}
 .kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:8px 0 24px}}
 .kpi{{background:#fff;border:1px solid var(--grid);border-radius:10px;padding:16px}}
 .kpi .v{{font-size:26px;font-weight:700}} .kpi .l{{color:var(--muted);font-size:13px;margin-top:4px}}
 .card{{background:#fff;border:1px solid var(--grid);border-radius:10px;padding:12px 16px;margin-bottom:18px}}
 .grid2{{display:grid;grid-template-columns:1fr 1fr;gap:18px}} @media(max-width:900px){{.grid2{{grid-template-columns:1fr}}}}
 table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{padding:7px 9px;border-bottom:1px solid var(--grid);text-align:right}}
 th:first-child,td:first-child{{text-align:left}} th{{cursor:pointer;background:#f3f6fb;position:sticky;top:0}}
 .scroll{{max-height:520px;overflow:auto}} input{{padding:8px 10px;border:1px solid #ccc;border-radius:6px;width:280px;margin:6px 0 10px}}
 .note{{color:var(--muted);font-size:13px;line-height:1.5}}
</style></head><body>
<header><h1>NYC Government Workforce Demographics &amp; Pay Equity</h1>
<p>Local Law 18 Pay and Demographics Report (NYC Open Data {config.DATASET_ID}) &middot; data year {y} &middot;
generated {date.today():%B %d, %Y}</p></header>
<main>
<div class="kpis">{kpi_html}</div>
<div class="grid2"><div class="card">{chart_divs[0]}</div><div class="card">{chart_divs[1]}</div></div>
<div class="grid2"><div class="card">{chart_divs[2]}</div><div class="card">{chart_divs[3]}</div></div>
<div class="card">{chart_divs[4]}</div>
<div class="card"><h3>Agency scorecard ({y})</h3>
<input id="q" placeholder="Filter agencies..." oninput="filt()">
<div class="scroll"><table id="t"><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table></div>
<p class="note">Click a column to sort. Agencies with {config.MIN_AGENCY_SIZE}+ employees. Pay = midpoint of $5,000
bands, full-time staff. Counts published as "&lt;5" are imputed as 2.5; see the Sensitivity tab in the workbook.</p></div>
<p class="note">The four-fifths rule is a screening heuristic (EEOC Uniform Guidelines), not a finding of
discrimination. "Same job cell" means same agency and EEO-4 job category.</p>
</main>
<script>
const META={meta};
function filt(){{const q=document.getElementById('q').value.toLowerCase();
 document.querySelectorAll('#t tbody tr').forEach(r=>r.style.display=r.cells[0].textContent.toLowerCase().includes(q)?'':'none');}}
document.querySelectorAll('#t th').forEach(th=>th.addEventListener('click',()=>{{
 const i=+th.dataset.col,tb=document.querySelector('#t tbody'),rows=[...tb.rows];
 const asc=th.dataset.dir!=='asc';th.dataset.dir=asc?'asc':'desc';
 rows.sort((a,b)=>{{const x=a.cells[i].dataset.sort,y=b.cells[i].dataset.sort;
  const nx=parseFloat(x),ny=parseFloat(y);const c=(isNaN(nx)||isNaN(ny))?x.localeCompare(y):nx-ny;return asc?c:-c;}});
 rows.forEach(r=>tb.appendChild(r));}}));
</script></body></html>"""


def write_all(res: dict, clean_df: pd.DataFrame, outdir: Path) -> dict[str, Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    paths = {
        "excel": outdir / f"workforce_equity_{res['year']}.xlsx",
        "dashboard": outdir / "dashboard.html",
        "findings": outdir / "FINDINGS.md",
    }
    write_excel(res, paths["excel"], clean_df)
    paths["dashboard"].write_text(dashboard_html(res), encoding="utf-8")
    paths["findings"].write_text(findings_markdown(res), encoding="utf-8")
    for i, p in enumerate(write_pngs(res, outdir / "charts")):
        paths[f"chart_{i}"] = p
    for name in ["quality", "scorecard", "decomposition", "regression", "impact", "dissimilarity"]:
        res[name].to_csv(outdir / f"{name}.csv", index=False)
    log.info("Outputs written to %s", outdir)
    return paths
