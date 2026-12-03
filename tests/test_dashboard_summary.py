import pandas as pd
import pytest

from roadsense.data import dashboard_summary


def _reports():
    return pd.DataFrame(
        {
            "issue_type": ["Pothole", "Cracking", "Pothole", "Waterlogging"],
            "status": ["New", "Assigned", "Resolved", "New"],
            "priority": [80, 50, 95, "invalid"],
            "age_days": [10, 20, 5, None],
        }
    )


def test_dashboard_summary_calculates_counts_and_mean_open_age():
    assert dashboard_summary(_reports()) == {
        "open_reports": 3,
        "urgent_reports": 1,
        "resolved_reports": 1,
        "average_open_age_days": 15,
        "overdue_reports": 1,
    }


def test_dashboard_summary_respects_a_filtered_view():
    reports = _reports()
    potholes = reports[reports["issue_type"] == "Pothole"]

    assert dashboard_summary(potholes) == {
        "open_reports": 1,
        "urgent_reports": 1,
        "resolved_reports": 1,
        "average_open_age_days": 10,
        "overdue_reports": 0,
    }


def test_dashboard_summary_handles_empty_view():
    assert dashboard_summary(_reports().iloc[0:0]) == {
        "open_reports": 0,
        "urgent_reports": 0,
        "resolved_reports": 0,
        "average_open_age_days": 0,
        "overdue_reports": 0,
    }


def test_dashboard_summary_rejects_missing_summary_fields():
    with pytest.raises(ValueError, match="summary fields"):
        dashboard_summary(pd.DataFrame({"status": ["New"]}))


def test_dashboard_summary_uses_custom_overdue_threshold_and_open_reports_only():
    summary = dashboard_summary(_reports(), overdue_after_days=6)

    assert summary["overdue_reports"] == 2


def test_dashboard_summary_rejects_invalid_overdue_threshold():
    with pytest.raises(ValueError, match="Overdue threshold"):
        dashboard_summary(_reports(), overdue_after_days=True)
