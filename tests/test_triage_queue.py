import pandas as pd
import pytest

from roadsense.data import build_triage_queue


def test_triage_queue_excludes_resolved_and_orders_open_reports():
    reports = pd.DataFrame(
        {
            "report_id": ["RS-A", "RS-B", "RS-C", "RS-D"],
            "status": ["New", "Assigned", "In progress", "Resolved"],
            "priority": [80, 80, 70, 100],
            "reported_at": pd.to_datetime(
                ["2026-11-26", "2026-11-25", "2026-11-24", "2026-11-23"]
            ),
        }
    )
    original = reports.copy(deep=True)

    queue = build_triage_queue(reports)

    assert queue["report_id"].tolist() == ["RS-B", "RS-A", "RS-C"]
    pd.testing.assert_frame_equal(reports, original)


def test_triage_queue_handles_empty_filtered_view():
    reports = pd.DataFrame(
        {"status": ["Resolved"], "priority": [90], "reported_at": ["2026-11-20"]}
    )

    assert build_triage_queue(reports).empty


def test_triage_queue_rejects_missing_queue_fields():
    with pytest.raises(ValueError, match="queue fields"):
        build_triage_queue(pd.DataFrame({"status": ["New"]}))
