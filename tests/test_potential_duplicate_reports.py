import pandas as pd
import pytest

from roadsense.data import potential_duplicate_reports


def _reports():
    return pd.DataFrame({
        "report_id": ["RS-1", "RS-2", "RS-3", "RS-4"],
        "issue_type": ["Pothole", "pothole", "Cracking", "Pothole"],
        "latitude": [22.7200, 22.7201, 22.7200, 22.72005],
        "longitude": [75.8500, 75.8500, 75.8500, 75.8500],
        "status": ["New", "Assigned", "New", "Resolved"],
    })


def test_potential_duplicate_reports_returns_unique_open_same_issue_pairs():
    result = potential_duplicate_reports(_reports(), radius_m=30)

    assert result[["report_id", "nearby_report_id"]].values.tolist() == [["RS-1", "RS-2"]]
    assert result.loc[0, "issue_type"] == "Pothole"
    assert 0 < result.loc[0, "distance_m"] < 30


def test_potential_duplicate_reports_returns_empty_for_distant_reports():
    reports = _reports().iloc[:2].copy()
    reports.loc[1, "latitude"] = 22.73

    result = potential_duplicate_reports(reports, radius_m=30)

    assert result.empty
    assert result.columns.tolist() == ["report_id", "nearby_report_id", "issue_type", "distance_m"]


@pytest.mark.parametrize("radius", [0, -1, float("inf"), True])
def test_potential_duplicate_reports_rejects_invalid_radius(radius):
    with pytest.raises(ValueError, match="radius must be a finite positive number"):
        potential_duplicate_reports(_reports(), radius_m=radius)


def test_potential_duplicate_reports_rejects_duplicate_report_ids():
    reports = _reports()
    reports.loc[1, "report_id"] = "RS-1"

    with pytest.raises(ValueError, match="must be unique"):
        potential_duplicate_reports(reports)
