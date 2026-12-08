import pandas as pd
import pytest

from roadsense.data import age_bucket_summary


def test_age_bucket_summary_groups_open_and_urgent_reports():
    reports = pd.DataFrame({
        "status": ["New", "Assigned", "In progress", "New", "Resolved"],
        "age_days": [2, 10, 21, 35, 50],
        "priority": [50, 80, 75, 90, 100],
    })

    result = age_bucket_summary(reports)

    assert result["Open reports"].tolist() == [1, 1, 1, 1]
    assert result["Urgent reports"].tolist() == [0, 1, 1, 1]


def test_age_bucket_summary_returns_empty_bands_when_no_reports_are_open():
    result = age_bucket_summary(pd.DataFrame({
        "status": ["Resolved"],
        "age_days": [5],
        "priority": [90],
    }))

    assert result["Open reports"].tolist() == [0, 0, 0, 0]


def test_age_bucket_summary_rejects_negative_ages():
    reports = pd.DataFrame({"status": ["New"], "age_days": [-1], "priority": [50]})

    with pytest.raises(ValueError, match="cannot be negative"):
        age_bucket_summary(reports)
