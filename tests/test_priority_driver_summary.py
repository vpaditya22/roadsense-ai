import pandas as pd
import pytest

from roadsense.data import priority_driver_summary


def test_priority_driver_summary_counts_open_report_factors():
    reports = pd.DataFrame({
        "status": ["New", "Assigned", "Resolved"],
        "severity": [5, 4, 5],
        "traffic": [5, 2, 5],
        "safety_risk": [5, 3, 5],
        "age_days": [30, 10, 30],
        "vulnerable_users": [True, False, True],
    })

    result = priority_driver_summary(reports)

    assert result.loc[result["Priority driver"].eq("Severity"), "Reports with driver"].iloc[0] == 2
    assert result.loc[result["Priority driver"].eq("Severity"), "Share of open reports"].iloc[0] == 1.0
    assert "Vulnerable users" in result["Priority driver"].tolist()


def test_priority_driver_summary_returns_empty_for_no_open_reports():
    result = priority_driver_summary(pd.DataFrame({
        "status": ["Resolved"],
        "severity": [5], "traffic": [5], "safety_risk": [5],
        "age_days": [10], "vulnerable_users": [True],
    }))

    assert result.empty
    assert result.columns.tolist() == [
        "Priority driver", "Reports with driver", "Share of open reports"
    ]


def test_priority_driver_summary_requires_scoring_fields():
    with pytest.raises(ValueError, match="priority driver fields"):
        priority_driver_summary(pd.DataFrame({"status": ["New"]}))
