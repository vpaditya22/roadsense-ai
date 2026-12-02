import pandas as pd
import pytest

from roadsense.data import filter_reports


def _reports():
    return pd.DataFrame(
        {
            "report_id": ["RS-1", "RS-2", "RS-3"],
            "road_name": ["Main Street", "River Road", "MAIN avenue"],
            "description": ["large pothole", "cracked pavement", "flooded crossing"],
            "issue_type": ["Pothole", "Cracking", "Waterlogging"],
            "status": ["New", "Assigned", "Resolved"],
            "priority": [75, 45, 95],
        }
    )


def test_filter_reports_applies_priority_and_case_insensitive_text_search():
    result = filter_reports(_reports(), ["New", "Assigned"], ["Pothole", "Cracking"], "MAIN", 50)

    assert result.report_id.tolist() == ["RS-1"]


def test_filter_reports_returns_empty_for_empty_filter_selection():
    result = filter_reports(_reports(), [], ["Pothole"])

    assert result.empty


@pytest.mark.parametrize("minimum_priority", [-1, 101, True, 1.5])
def test_filter_reports_rejects_invalid_priority_threshold(minimum_priority):
    with pytest.raises(ValueError, match="Minimum priority"):
        filter_reports(_reports(), ["New"], ["Pothole"], minimum_priority=minimum_priority)
