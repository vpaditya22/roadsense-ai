import pandas as pd
import pytest

from roadsense.data import issue_resolution_summary


def test_issue_resolution_summary_calculates_and_orders_rates():
    reports = pd.DataFrame({
        "issue_type": ["Pothole", "Pothole", "Cracking", "Waterlogging", "Waterlogging"],
        "status": ["New", "Resolved", "Resolved", "Resolved", "Assigned"],
    })

    result = issue_resolution_summary(reports)

    assert result.issue_type.tolist() == ["Cracking", "Pothole", "Waterlogging"]
    assert result.resolution_rate.tolist() == pytest.approx([1.0, 0.5, 0.5])
    assert result.resolved_reports.tolist() == [1, 1, 1]


def test_issue_resolution_summary_normalizes_missing_issue_names():
    result = issue_resolution_summary(pd.DataFrame({
        "issue_type": [None, " "],
        "status": ["Resolved", "New"],
    }))

    assert result.issue_type.tolist() == ["Unknown"]
    assert result.loc[0, "resolution_rate"] == pytest.approx(0.5)


def test_issue_resolution_summary_handles_empty_reports():
    result = issue_resolution_summary(pd.DataFrame(columns=["issue_type", "status"]))

    assert result.empty
    assert result.columns.tolist() == [
        "issue_type", "total_reports", "resolved_reports", "resolution_rate"
    ]


def test_issue_resolution_summary_requires_both_fields():
    with pytest.raises(ValueError, match="resolution summary fields"):
        issue_resolution_summary(pd.DataFrame({"issue_type": ["Pothole"]}))
