import pandas as pd
import pytest

from roadsense.data import issue_type_summary


def test_issue_type_summary_orders_open_and_urgent_backlog():
    reports = pd.DataFrame({
        "issue_type": ["Pothole", "Pothole", "Cracking", "Waterlogging"],
        "status": ["New", "Resolved", "Assigned", "New"],
        "priority": [80, 95, 55, 85],
    })

    result = issue_type_summary(reports)

    assert result.issue_type.tolist() == ["Pothole", "Waterlogging", "Cracking"]
    assert result.loc[result.issue_type.eq("Pothole"), "total_reports"].iloc[0] == 2
    assert result.loc[result.issue_type.eq("Pothole"), "open_reports"].iloc[0] == 1
    assert result.loc[result.issue_type.eq("Pothole"), "urgent_reports"].iloc[0] == 1


def test_issue_type_summary_returns_columns_for_empty_input():
    result = issue_type_summary(pd.DataFrame(columns=["issue_type", "status", "priority"]))

    assert result.empty
    assert result.columns.tolist() == [
        "issue_type",
        "total_reports",
        "open_reports",
        "urgent_reports",
        "average_priority",
    ]


def test_issue_type_summary_rejects_missing_fields():
    with pytest.raises(ValueError, match="issue summary fields"):
        issue_type_summary(pd.DataFrame({"issue_type": ["Pothole"]}))
