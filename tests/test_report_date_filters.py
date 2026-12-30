from datetime import date

import pandas as pd
import pytest

from roadsense.data import filter_reports_by_date


def test_filter_reports_by_date_includes_boundary_dates_and_excludes_invalid():
    reports = pd.DataFrame({
        "report_id": ["RS-1", "RS-2", "RS-3", "RS-4"],
        "reported_at": ["2026-12-01", "2026-12-15T23:00:00-05:00", "2026-12-16", "invalid"],
    })

    result = filter_reports_by_date(reports, date(2026, 12, 1), date(2026, 12, 15))

    assert result.report_id.tolist() == ["RS-1", "RS-2"]


def test_filter_reports_by_date_accepts_open_ended_ranges():
    reports = pd.DataFrame({"reported_at": ["2026-12-01", "2026-12-20"]})

    result = filter_reports_by_date(reports, start_date=date(2026, 12, 10))

    assert result.reported_at.tolist() == ["2026-12-20"]


def test_filter_reports_by_date_rejects_reversed_range():
    with pytest.raises(ValueError, match="cannot be after"):
        filter_reports_by_date(pd.DataFrame({"reported_at": []}), date(2026, 12, 2), date(2026, 12, 1))
