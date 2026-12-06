import pandas as pd
import pytest

from roadsense.data import filter_reports, triage_queue_csv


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


def test_triage_queue_csv_exports_only_open_reports_in_priority_order():
    reports = _reports().assign(
        latitude=[22.7, 22.8, 22.75],
        longitude=[75.8, 75.9, 75.85],
        reported_at=pd.to_datetime(["2026-01-03", "2026-01-02", "2026-01-01"]),
        age_days=[3, 4, 5],
        feedback=["Awaiting confirmation"] * 3,
        severity=[4, 3, 5],
        traffic=[3, 2, 4],
        safety_risk=[4, 3, 5],
        vulnerable_users=[False, False, True],
    )

    exported = pd.read_csv(pd.io.common.StringIO(triage_queue_csv(reports)))

    assert exported.report_id.tolist() == ["RS-1", "RS-2"]
    assert "description" not in exported.columns
    assert {"severity", "traffic", "safety_risk", "vulnerable_users", "top_priority_drivers"} <= set(exported.columns)


def test_triage_queue_csv_reports_missing_handoff_fields():
    with pytest.raises(ValueError, match="export fields"):
        triage_queue_csv(_reports())
