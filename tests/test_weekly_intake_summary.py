import pandas as pd
import pytest

from roadsense.data import weekly_intake_summary


def test_weekly_intake_summary_groups_received_urgent_and_currently_open():
    reports = pd.DataFrame({
        "reported_at": ["2026-11-09", "2026-11-12", "2026-11-17", "invalid"],
        "status": ["New", "Resolved", "Assigned", "New"],
        "priority": [80, 90, 65, 95],
    })

    result = weekly_intake_summary(reports)

    assert result["Reports received"].tolist() == [2, 1]
    assert result["Urgent reports"].tolist() == [2, 0]
    assert result["Currently open reports"].tolist() == [1, 1]
    assert result["Week starting"].is_monotonic_increasing


def test_weekly_intake_summary_returns_empty_shape_if_no_valid_dates():
    result = weekly_intake_summary(pd.DataFrame({
        "reported_at": [None], "status": ["New"], "priority": [50]
    }))

    assert result.empty
    assert result.columns.tolist() == [
        "Week starting", "Reports received", "Urgent reports", "Currently open reports"
    ]


def test_weekly_intake_summary_requires_date_status_and_priority():
    with pytest.raises(ValueError, match="weekly intake fields"):
        weekly_intake_summary(pd.DataFrame({"reported_at": ["2026-11-09"]}))
