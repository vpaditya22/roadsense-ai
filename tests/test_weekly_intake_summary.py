import pandas as pd
import pytest

from roadsense.data import weekday_intake_summary, weekly_intake_summary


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


def test_weekday_intake_summary_returns_all_days_and_counts_urgent_reports():
    result = weekday_intake_summary(pd.DataFrame({
        "reported_at": ["2026-11-09", "2026-11-14", "bad-date"],
        "priority": [80, 65, 95],
    }))

    assert result["Day"].tolist() == [
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"
    ]
    assert result["reports_received"].tolist() == [1, 0, 0, 0, 0, 1, 0]
    assert result["urgent_reports"].tolist() == [1, 0, 0, 0, 0, 0, 0]


def test_weekday_intake_summary_requires_date_and_priority():
    with pytest.raises(ValueError, match="weekday intake fields"):
        weekday_intake_summary(pd.DataFrame({"reported_at": ["2026-11-09"]}))
