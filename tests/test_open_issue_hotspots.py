import pandas as pd
import pytest

from roadsense.data import open_issue_hotspots


def test_open_issue_hotspots_groups_nearby_open_reports_and_ranks_urgent():
    reports = pd.DataFrame({
        "issue_type": ["Pothole", "Pothole", "Cracking", "Pothole"],
        "status": ["New", "Assigned", "New", "Resolved"],
        "priority": [60, 80, 95, 100],
        "latitude": [22.72001, 22.72002, 22.72003, 22.72001],
        "longitude": [75.85001, 75.85002, 75.85003, 75.85001],
    })

    result = open_issue_hotspots(reports)

    assert result.issue_type.tolist() == ["Pothole", "Cracking"]
    assert result.open_reports.tolist() == [2, 1]
    assert result.urgent_reports.tolist() == [1, 1]
    assert result.loc[0, "average_priority"] == pytest.approx(70)


def test_open_issue_hotspots_returns_stable_empty_shape_without_open_reports():
    result = open_issue_hotspots(pd.DataFrame({
        "issue_type": ["Pothole"],
        "status": ["Resolved"],
        "priority": [90],
        "latitude": [22.7],
        "longitude": [75.8],
    }))

    assert result.empty
    assert "open_reports" in result.columns


@pytest.mark.parametrize("precision", [0, 6, True, 1.5])
def test_open_issue_hotspots_rejects_invalid_precision(precision):
    with pytest.raises(ValueError, match="precision must be an integer"):
        open_issue_hotspots(pd.DataFrame(columns=["issue_type", "status", "priority", "latitude", "longitude"]), precision)
