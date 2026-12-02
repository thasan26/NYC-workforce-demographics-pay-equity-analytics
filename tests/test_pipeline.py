import openpyxl

from workforce_equity import analysis, report


def test_end_to_end(cleaned, tmp_path):
    res = analysis.run(cleaned)
    assert res["year"] == 2022
    assert set(res["sensitivity"].columns) >= {"metric", "low", "mid", "high"}
    paths = report.write_all(res, cleaned, tmp_path)
    wb = openpyxl.load_workbook(paths["excel"])
    for sheet in ["About", "FourFifths_Citywide", "PayGap_Decomposition", "Regression", "Pivot_Data", "Sensitivity"]:
        assert sheet in wb.sheetnames
    html = paths["dashboard"].read_text()
    assert "Agency scorecard" in html and html.count("plotly-graph-div") == 5
    assert "# Findings" in paths["findings"].read_text()
