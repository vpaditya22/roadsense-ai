import pandas as pd
import pytest

from roadsense.data import priority_sla_summary


def test_priority_sla_summary_uses_tier_age_targets_and_excludes_resolved():
    reports = pd.DataFrame({
        "status": ["New", "Assigned", "New", "New", "Resolved"],
        "priority": [90, 75, 45, 20, 95],
        "age_days": [4, 8, 15, 29, 40],
    })

    result = priority_sla_summary(reports)

    assert result["Open reports"].tolist() == [1, 1, 1, 1]
    assert result["Overdue reports"].tolist() == [1, 1, 1, 0]
    assert result["Age target (days)"].tolist() == [3, 7, 14, 30]


def test_priority_sla_summary_preserves_empty_tiers():
    result = priority_sla_summary(pd.DataFrame({
        "status": ["Resolved"], "priority": [80], "age_days": [10]
    }))

    assert result["Open reports"].tolist() == [0, 0, 0, 0]
    assert result["Overdue reports"].tolist() == [0, 0, 0, 0]


def test_priority_sla_summary_rejects_negative_age():
    with pytest.raises(ValueError, match="cannot be negative"):
        priority_sla_summary(pd.DataFrame({
            "status": ["New"], "priority": [80], "age_days": [-1]
        }))
