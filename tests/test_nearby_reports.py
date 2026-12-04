import pandas as pd
import pytest

from roadsense.data import find_nearby_reports


def _reports():
    return pd.DataFrame(
        {
            "report_id": ["RS-1", "RS-2", "RS-3"],
            "issue_type": ["Pothole", "Pothole", "Cracking"],
            "latitude": [22.7200, 22.7300, 22.7201],
            "longitude": [75.8500, 75.8500, 75.8500],
        }
    )


def test_find_nearby_reports_filters_by_issue_and_distance():
    result = find_nearby_reports(_reports(), 22.7200, 75.8500, radius_m=100, issue_type="Pothole")

    assert result.report_id.tolist() == ["RS-1"]


def test_find_nearby_reports_orders_matches_by_distance():
    result = find_nearby_reports(_reports(), 22.7200, 75.8500, radius_m=2_000)

    assert result.report_id.tolist() == ["RS-1", "RS-3", "RS-2"]
    assert result.distance_m.is_monotonic_increasing


@pytest.mark.parametrize(
    "args",
    [(91, 0, 100), (0, 181, 100), (0, 0, 0), (float("nan"), 0, 100)],
)
def test_find_nearby_reports_rejects_invalid_location_or_radius(args):
    with pytest.raises(ValueError):
        find_nearby_reports(_reports(), *args)
