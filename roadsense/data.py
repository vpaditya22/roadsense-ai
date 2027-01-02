"""Synthetic report data and local report-store helpers."""

from __future__ import annotations

import math
from datetime import date
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "sample_reports.csv"
REPORT_STATUSES = {"New", "Assigned", "In progress", "Resolved"}
DEMO_COORDINATE_BOUNDS = {"latitude": (22.60, 22.85), "longitude": (75.75, 75.95)}
COMMUNITY_FEEDBACK = {
    "Awaiting confirmation",
    "Confirmed resolved",
    "Still present",
    "Needs follow-up",
}
ALLOWED_STATUS_TRANSITIONS = {
    "New": {"New", "Assigned", "In progress", "Resolved"},
    "Assigned": {"Assigned", "In progress", "Resolved"},
    "In progress": {"Assigned", "In progress", "Resolved"},
    "Resolved": {"In progress", "Resolved"},
}
OPEN_REPORT_FEEDBACK = ("Awaiting confirmation", "Still present", "Needs follow-up")


def new_report_id() -> str:
    """Create a session-local display identifier with protection from collisions."""
    return f"RS-{uuid4().hex[:12].upper()}"


def load_reports(path: Path = DATA_PATH) -> pd.DataFrame:
    """Load the clearly labeled synthetic dataset used by the demo."""
    frame = pd.read_csv(path, parse_dates=["reported_at"])
    frame["priority"] = frame.apply(
        lambda row: _score_row(row), axis=1
    )
    return frame


def _score_row(row: pd.Series) -> int:
    from roadsense.scoring import score_priority

    return score_priority(
        row.severity, row.traffic, row.safety_risk, row.age_days, row.vulnerable_users,
    ).score


def add_report(reports: pd.DataFrame, report: dict) -> pd.DataFrame:
    """Append an in-session report; production persistence needs a backend."""
    required_fields = {
        "report_id", "issue_type", "road_name", "latitude", "longitude", "severity",
        "traffic", "safety_risk", "age_days", "vulnerable_users", "status", "feedback",
        "reported_at", "description",
    }
    if not isinstance(report, dict):
        raise ValueError("Report must be provided as a dictionary.")
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Existing reports must be provided as a pandas DataFrame.")
    missing = required_fields - set(report)
    if missing:
        raise ValueError(f"Report is missing required fields: {', '.join(sorted(missing))}")

    normalized_report = dict(report)
    for field in ("issue_type", "road_name", "description"):
        value = report[field]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field} must be a non-empty string.")
        normalized_report[field] = value.strip()
    if len(normalized_report["description"]) > 300:
        raise ValueError("description must be 300 characters or fewer.")
    for field, allowed in (
        ("status", REPORT_STATUSES),
        ("feedback", COMMUNITY_FEEDBACK),
    ):
        value = report[field]
        if not isinstance(value, str) or value.strip() not in allowed:
            raise ValueError(f"{field} must be one of the supported report workflow values.")
        normalized_report[field] = value.strip()

    try:
        reported_at = pd.Timestamp(report["reported_at"])
    except (TypeError, ValueError) as exc:
        raise ValueError("reported_at must be a valid date or timestamp.") from exc
    if pd.isna(reported_at):
        raise ValueError("reported_at must be a valid date or timestamp.")
    normalized_report["reported_at"] = reported_at

    report_id = report["report_id"]
    if not isinstance(report_id, str) or not report_id.strip():
        raise ValueError("Report ID must be a non-empty string.")
    normalized_id = report_id.strip()
    existing_ids = (
        reports["report_id"].dropna().astype(str).str.strip().str.casefold()
        if "report_id" in reports.columns
        else pd.Series(dtype="object")
    )
    if existing_ids.eq(normalized_id.casefold()).any():
        raise ValueError(f"Report ID already exists: {report_id}")

    normalized_report["report_id"] = normalized_id
    for field, (lower, upper) in DEMO_COORDINATE_BOUNDS.items():
        value = report[field]
        if isinstance(value, bool):
            raise ValueError(f"{field} must be finite and between {lower:g} and {upper:g}.")
        try:
            coordinate = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"{field} must be finite and between {lower:g} and {upper:g}."
            ) from exc
        if not math.isfinite(coordinate) or not lower <= coordinate <= upper:
            raise ValueError(f"{field} must be finite and between {lower:g} and {upper:g}.")
        normalized_report[field] = coordinate

    new_row = pd.DataFrame([normalized_report])
    new_row["priority"] = new_row.apply(_score_row, axis=1)
    return pd.concat([new_row, reports], ignore_index=True)


def update_report(
    reports: pd.DataFrame,
    report_id: str,
    status: str,
    feedback: str,
) -> pd.DataFrame:
    """Return a copy with one report's validated status and community feedback."""
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Existing reports must be provided as a pandas DataFrame.")
    if "report_id" not in reports.columns:
        raise ValueError("Existing reports must include report_id.")
    if not isinstance(report_id, str) or not report_id.strip():
        raise ValueError("Report ID must be a non-empty string.")
    if not isinstance(status, str) or status.strip() not in REPORT_STATUSES:
        raise ValueError("status must be one of the supported report workflow values.")
    if not isinstance(feedback, str) or feedback.strip() not in COMMUNITY_FEEDBACK:
        raise ValueError("feedback must be one of the supported report workflow values.")
    normalized_status = status.strip()
    normalized_feedback = feedback.strip()
    if normalized_status == "Resolved" and normalized_feedback != "Confirmed resolved":
        raise ValueError("Resolved reports must have Confirmed resolved community feedback.")
    if normalized_feedback == "Confirmed resolved" and normalized_status != "Resolved":
        raise ValueError("Confirmed resolved feedback requires Resolved report status.")

    matches = (
        reports["report_id"].astype(str).str.strip().str.casefold()
        == report_id.strip().casefold()
    )
    if int(matches.sum()) != 1:
        raise ValueError("Report ID must match exactly one existing report.")

    current_status = reports.loc[matches, "status"].iloc[0]
    if normalized_status not in ALLOWED_STATUS_TRANSITIONS.get(current_status, set()):
        raise ValueError(f"Report status cannot move from {current_status!r} to {normalized_status!r}.")

    updated = reports.copy()
    updated.loc[matches, "status"] = normalized_status
    updated.loc[matches, "feedback"] = normalized_feedback
    return updated


def feedback_options_for_status(status: str) -> tuple[str, ...]:
    """Return feedback choices consistent with the selected report status."""
    if status not in REPORT_STATUSES:
        raise ValueError("status must be one of the supported report workflow values.")
    return ("Confirmed resolved",) if status == "Resolved" else OPEN_REPORT_FEEDBACK


def dashboard_summary(reports: pd.DataFrame, overdue_after_days: int = 14) -> dict[str, int]:
    """Calculate headline counts from the report rows currently in view."""
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Reports must be provided as a pandas DataFrame.")
    if isinstance(overdue_after_days, bool) or not isinstance(overdue_after_days, int) or overdue_after_days < 1:
        raise ValueError("Overdue threshold must be a positive integer number of days.")
    required = {"status", "priority", "age_days"}
    missing = required - set(reports.columns)
    if missing:
        raise ValueError(f"Reports are missing summary fields: {', '.join(sorted(missing))}")

    open_reports = reports["status"].ne("Resolved")
    priorities = pd.to_numeric(reports["priority"], errors="coerce")
    ages = pd.to_numeric(reports.loc[open_reports, "age_days"], errors="coerce")
    average_age = round(float(ages.mean())) if ages.notna().any() else 0
    overdue = open_reports & pd.to_numeric(reports["age_days"], errors="coerce").ge(overdue_after_days)
    return {
        "open_reports": int(open_reports.sum()),
        "urgent_reports": int((open_reports & priorities.ge(70)).sum()),
        "resolved_reports": int(reports["status"].eq("Resolved").sum()),
        "average_open_age_days": average_age,
        "overdue_reports": int(overdue.sum()),
    }


def issue_type_summary(reports: pd.DataFrame) -> pd.DataFrame:
    """Summarize total, open, and urgent workload by issue type."""
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Reports must be provided as a pandas DataFrame.")
    required = {"issue_type", "status", "priority"}
    missing = required - set(reports.columns)
    if missing:
        raise ValueError(f"Reports are missing issue summary fields: {', '.join(sorted(missing))}")
    columns = ["issue_type", "total_reports", "open_reports", "urgent_reports", "average_priority"]
    if reports.empty:
        return pd.DataFrame(columns=columns)

    frame = reports[["issue_type", "status", "priority"]].copy()
    frame["issue_type"] = frame["issue_type"].fillna("Unknown").astype(str).str.strip()
    frame.loc[frame["issue_type"].eq(""), "issue_type"] = "Unknown"
    frame["priority"] = pd.to_numeric(frame["priority"], errors="coerce")
    frame["is_open"] = frame["status"].ne("Resolved")
    frame["is_urgent"] = frame["is_open"] & frame["priority"].ge(70)
    result = (
        frame.groupby("issue_type", as_index=False)
        .agg(
            total_reports=("issue_type", "size"),
            open_reports=("is_open", "sum"),
            urgent_reports=("is_urgent", "sum"),
            average_priority=("priority", "mean"),
        )
    )
    return result.sort_values(
        ["open_reports", "urgent_reports", "issue_type"],
        ascending=[False, False, True],
    ).reset_index(drop=True)


def issue_resolution_summary(reports: pd.DataFrame) -> pd.DataFrame:
    """Summarize resolved counts and resolution rates by issue type."""
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Reports must be provided as a pandas DataFrame.")
    required = {"issue_type", "status"}
    missing = required - set(reports.columns)
    if missing:
        raise ValueError(f"Reports are missing resolution summary fields: {', '.join(sorted(missing))}")
    columns = ["issue_type", "total_reports", "resolved_reports", "resolution_rate"]
    if reports.empty:
        return pd.DataFrame(columns=columns)

    frame = reports[["issue_type", "status"]].copy()
    frame["issue_type"] = frame["issue_type"].fillna("Unknown").astype(str).str.strip()
    frame.loc[frame["issue_type"].eq(""), "issue_type"] = "Unknown"
    frame["is_resolved"] = frame["status"].eq("Resolved")
    summary = (
        frame.groupby("issue_type", as_index=False)
        .agg(
            total_reports=("issue_type", "size"),
            resolved_reports=("is_resolved", "sum"),
        )
    )
    summary["resolution_rate"] = summary["resolved_reports"] / summary["total_reports"]
    return summary.sort_values(
        ["resolution_rate", "total_reports", "issue_type"],
        ascending=[False, False, True],
    ).reset_index(drop=True)


def age_bucket_summary(reports: pd.DataFrame) -> pd.DataFrame:
    """Count open reports and urgent items across stable report-age bands."""
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Reports must be provided as a pandas DataFrame.")
    required = {"status", "age_days", "priority"}
    missing = required - set(reports.columns)
    if missing:
        raise ValueError(f"Reports are missing age summary fields: {', '.join(sorted(missing))}")
    frame = reports.loc[reports["status"].ne("Resolved")].copy()
    frame["age_days"] = pd.to_numeric(frame["age_days"], errors="coerce")
    if frame["age_days"].dropna().lt(0).any():
        raise ValueError("Report ages cannot be negative.")
    frame["priority"] = pd.to_numeric(frame["priority"], errors="coerce")
    bands = (
        ("0–6 days", lambda age: age.le(6)),
        ("7–13 days", lambda age: age.between(7, 13)),
        ("14–30 days", lambda age: age.between(14, 30)),
        ("31+ days", lambda age: age.ge(31)),
    )
    rows = []
    for label, predicate in bands:
        band = frame.loc[predicate(frame["age_days"])]
        rows.append({
            "Age band": label,
            "Open reports": int(len(band)),
            "Urgent reports": int(band["priority"].ge(70).sum()),
        })
    return pd.DataFrame(rows)


def build_triage_queue(reports: pd.DataFrame) -> pd.DataFrame:
    """Return open reports ordered by priority, with older reports breaking ties."""
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Reports must be provided as a pandas DataFrame.")
    required = {"status", "priority", "reported_at"}
    missing = required - set(reports.columns)
    if missing:
        raise ValueError(f"Reports are missing queue fields: {', '.join(sorted(missing))}")
    queue = reports.loc[reports["status"].ne("Resolved")].copy()
    return queue.sort_values(["priority", "reported_at"], ascending=[False, True])


def filter_reports(
    reports: pd.DataFrame,
    statuses: list[str],
    issue_types: list[str],
    search_text: str = "",
    minimum_priority: int = 0,
) -> pd.DataFrame:
    """Filter reports by workflow, issue, priority, and identifying text."""
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Reports must be provided as a pandas DataFrame.")
    required = {"status", "issue_type", "priority", "report_id", "road_name", "description"}
    missing = required - set(reports.columns)
    if missing:
        raise ValueError(f"Reports are missing filter fields: {', '.join(sorted(missing))}")
    if not isinstance(search_text, str):
        raise ValueError("Search text must be a string.")
    if isinstance(minimum_priority, bool) or not isinstance(minimum_priority, int) or not 0 <= minimum_priority <= 100:
        raise ValueError("Minimum priority must be an integer between 0 and 100.")

    mask = reports["status"].isin(statuses) & reports["issue_type"].isin(issue_types)
    priorities = pd.to_numeric(reports["priority"], errors="coerce")
    mask &= priorities.ge(minimum_priority)
    query = search_text.strip()
    if query:
        searchable = reports[["report_id", "road_name", "description"]].fillna("").astype(str)
        mask &= searchable.apply(lambda column: column.str.contains(query, case=False, regex=False)).any(axis=1)
    return reports.loc[mask].copy()


def filter_reports_by_date(
    reports: pd.DataFrame,
    start_date: date | None = None,
    end_date: date | None = None,
) -> pd.DataFrame:
    """Filter reports by inclusive submission dates, excluding invalid timestamps."""
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Reports must be provided as a pandas DataFrame.")
    if "reported_at" not in reports.columns:
        raise ValueError("Reports are missing reported_at for date filtering.")
    if start_date is not None and not isinstance(start_date, date):
        raise ValueError("Start date must be a calendar date.")
    if end_date is not None and not isinstance(end_date, date):
        raise ValueError("End date must be a calendar date.")
    if start_date is not None and end_date is not None and start_date > end_date:
        raise ValueError("Start date cannot be after end date.")
    date_text = reports["reported_at"].astype("string").str.strip().str.slice(0, 10)
    submitted = pd.to_datetime(date_text, errors="coerce").dt.date
    mask = submitted.notna()
    if start_date is not None:
        mask &= submitted.ge(start_date)
    if end_date is not None:
        mask &= submitted.le(end_date)
    return reports.loc[mask].copy()


def triage_queue_csv(reports: pd.DataFrame) -> str:
    """Export a filtered triage queue with the fields needed for handoff."""
    columns = [
        "report_id", "issue_type", "road_name", "latitude", "longitude",
        "severity", "traffic", "safety_risk", "vulnerable_users", "priority",
        "status", "reported_at", "age_days", "feedback", "top_priority_drivers",
    ]
    missing = set(columns[:-1]) - set(reports.columns)
    if missing:
        raise ValueError(f"Reports are missing export fields: {', '.join(sorted(missing))}")
    queue = build_triage_queue(reports)
    from roadsense.scoring import priority_drivers

    queue["top_priority_drivers"] = queue.apply(
        lambda row: ", ".join(
            priority_drivers(
                row.severity,
                row.traffic,
                row.safety_risk,
                row.age_days,
                row.vulnerable_users,
            )
        ),
        axis=1,
    )
    return queue[columns].to_csv(index=False)


def find_nearby_reports(
    reports: pd.DataFrame,
    latitude: float,
    longitude: float,
    radius_m: float = 100,
    issue_type: str | None = None,
) -> pd.DataFrame:
    """Find matching issue reports within a geographic radius using haversine distance."""
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Reports must be provided as a pandas DataFrame.")
    required = {"report_id", "issue_type", "latitude", "longitude"}
    missing = required - set(reports.columns)
    if missing:
        raise ValueError(f"Reports are missing location fields: {', '.join(sorted(missing))}")
    try:
        lat, lon, radius = float(latitude), float(longitude), float(radius_m)
    except (TypeError, ValueError) as exc:
        raise ValueError("Coordinates and search radius must be finite numbers.") from exc
    if not np.isfinite([lat, lon, radius]).all() or not -90 <= lat <= 90 or not -180 <= lon <= 180 or radius <= 0:
        raise ValueError("Coordinates must be valid and search radius must be positive.")
    if issue_type is not None and not isinstance(issue_type, str):
        raise ValueError("Issue type must be a string when provided.")

    candidates = reports.copy()
    if issue_type is not None:
        candidates = candidates.loc[candidates["issue_type"].eq(issue_type)].copy()
    candidate_lat = np.radians(pd.to_numeric(candidates["latitude"], errors="coerce"))
    candidate_lon = np.radians(pd.to_numeric(candidates["longitude"], errors="coerce"))
    lat_rad, lon_rad = np.radians(lat), np.radians(lon)
    delta_lat = candidate_lat - lat_rad
    delta_lon = candidate_lon - lon_rad
    haversine = np.sin(delta_lat / 2) ** 2 + np.cos(lat_rad) * np.cos(candidate_lat) * np.sin(delta_lon / 2) ** 2
    candidates["distance_m"] = 2 * 6_371_000 * np.arcsin(np.sqrt(np.clip(haversine, 0, 1)))
    nearby = candidates.loc[candidates["distance_m"].le(radius)].copy()
    return nearby.sort_values(["distance_m", "report_id"])


def potential_duplicate_reports(
    reports: pd.DataFrame,
    radius_m: float = 100,
) -> pd.DataFrame:
    """Find pairs of nearby, open reports that describe the same issue type."""
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Reports must be provided as a pandas DataFrame.")
    required = {"report_id", "issue_type", "latitude", "longitude", "status"}
    missing = required - set(reports.columns)
    if missing:
        raise ValueError(f"Reports are missing duplicate detection fields: {', '.join(sorted(missing))}")
    if isinstance(radius_m, bool):
        raise ValueError("Duplicate search radius must be a finite positive number.")
    try:
        radius = float(radius_m)
    except (TypeError, ValueError) as exc:
        raise ValueError("Duplicate search radius must be a finite positive number.") from exc
    if not np.isfinite(radius) or radius <= 0:
        raise ValueError("Duplicate search radius must be a finite positive number.")

    columns = ["report_id", "nearby_report_id", "issue_type", "distance_m"]
    frame = reports.copy()
    frame["_report_id"] = frame["report_id"].astype("string").str.strip()
    if frame["_report_id"].isna().any() or frame["_report_id"].eq("").any():
        raise ValueError("Report IDs must be non-empty for duplicate detection.")
    if frame["_report_id"].duplicated().any():
        raise ValueError("Report IDs must be unique for duplicate detection.")
    frame["_latitude"] = pd.to_numeric(frame["latitude"], errors="coerce")
    frame["_longitude"] = pd.to_numeric(frame["longitude"], errors="coerce")
    valid_coordinates = (
        frame["_latitude"].between(-90, 90)
        & frame["_longitude"].between(-180, 180)
    )
    open_reports = frame.loc[frame["status"].ne("Resolved") & valid_coordinates].copy()
    match_source = open_reports[["_report_id", "issue_type", "_latitude", "_longitude"]].rename(columns={
        "_latitude": "latitude",
        "_longitude": "longitude",
    }).copy()
    match_source["report_id"] = match_source.pop("_report_id")
    rows = []
    for _, report in open_reports.iterrows():
        issue = report["issue_type"]
        issue_key = "" if pd.isna(issue) else str(issue).strip().casefold()
        if not issue_key:
            continue
        matches = find_nearby_reports(
            match_source,
            report["_latitude"],
            report["_longitude"],
            radius_m=radius,
        )
        matches = matches.loc[
            matches["issue_type"].astype("string").str.strip().str.casefold().eq(issue_key)
            & matches["report_id"].astype(str).gt(report["_report_id"])
        ]
        for match in matches.itertuples(index=False):
            rows.append({
                "report_id": report["_report_id"],
                "nearby_report_id": str(match.report_id),
                "issue_type": str(issue).strip(),
                "distance_m": float(match.distance_m),
            })
    return pd.DataFrame(rows, columns=columns).sort_values(
        ["distance_m", "report_id", "nearby_report_id"],
        ignore_index=True,
    )


def open_issue_hotspots(reports: pd.DataFrame, precision: int = 3) -> pd.DataFrame:
    """Group open reports into approximate map cells to highlight repeated hotspots."""
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Reports must be provided as a pandas DataFrame.")
    required = {"issue_type", "status", "priority", "latitude", "longitude"}
    missing = required - set(reports.columns)
    if missing:
        raise ValueError(f"Reports are missing hotspot fields: {', '.join(sorted(missing))}")
    if isinstance(precision, bool) or not isinstance(precision, int) or not 1 <= precision <= 5:
        raise ValueError("Hotspot coordinate precision must be an integer from 1 to 5.")
    frame = reports.loc[reports["status"].ne("Resolved"), list(required)].copy()
    frame["latitude"] = pd.to_numeric(frame["latitude"], errors="coerce")
    frame["longitude"] = pd.to_numeric(frame["longitude"], errors="coerce")
    frame["priority"] = pd.to_numeric(frame["priority"], errors="coerce")
    valid = (
        frame["latitude"].between(-90, 90)
        & frame["longitude"].between(-180, 180)
        & frame["priority"].between(0, 100)
    )
    frame = frame.loc[valid].copy()
    if frame.empty:
        return pd.DataFrame(columns=["issue_type", "latitude", "longitude", "open_reports", "urgent_reports", "average_priority"])
    frame["issue_type"] = frame["issue_type"].fillna("Unknown").astype(str).str.strip().replace("", "Unknown")
    frame["latitude_cell"] = frame["latitude"].round(precision)
    frame["longitude_cell"] = frame["longitude"].round(precision)
    frame["urgent"] = frame["priority"].ge(70)
    summary = frame.groupby(
        ["issue_type", "latitude_cell", "longitude_cell"], as_index=False
    ).agg(
        latitude=("latitude", "mean"),
        longitude=("longitude", "mean"),
        open_reports=("issue_type", "size"),
        urgent_reports=("urgent", "sum"),
        average_priority=("priority", "mean"),
    )
    return summary.sort_values(
        ["open_reports", "urgent_reports", "issue_type"],
        ascending=[False, False, True],
    ).drop(columns=["latitude_cell", "longitude_cell"]).reset_index(drop=True)


def priority_sla_summary(reports: pd.DataFrame) -> pd.DataFrame:
    """Summarize open workload against illustrative age targets by priority tier."""
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Reports must be provided as a pandas DataFrame.")
    required = {"status", "priority", "age_days"}
    missing = required - set(reports.columns)
    if missing:
        raise ValueError(f"Reports are missing priority SLA fields: {', '.join(sorted(missing))}")
    columns = ["Priority tier", "Age target (days)", "Open reports", "Overdue reports", "Average age (days)"]
    frame = reports.loc[reports["status"].ne("Resolved"), ["priority", "age_days"]].copy()
    frame["priority"] = pd.to_numeric(frame["priority"], errors="coerce")
    frame["age_days"] = pd.to_numeric(frame["age_days"], errors="coerce")
    if frame["age_days"].dropna().lt(0).any():
        raise ValueError("Report ages cannot be negative.")
    frame = frame.loc[frame["priority"].between(0, 100) & frame["age_days"].notna()].copy()
    tiers = [
        ("Urgent (85–100)", 85, 3),
        ("High (70–84)", 70, 7),
        ("Standard (40–69)", 40, 14),
        ("Low (0–39)", 0, 30),
    ]
    rows = []
    for label, floor, target in tiers:
        band = frame.loc[
            frame["priority"].ge(floor)
            & (frame["priority"].le(100) if floor == 85 else frame["priority"].lt(floor + (15 if floor == 70 else 30 if floor == 40 else 40)))
        ]
        rows.append({
            "Priority tier": label,
            "Age target (days)": target,
            "Open reports": len(band),
            "Overdue reports": int(band["age_days"].gt(target).sum()),
            "Average age (days)": float(band["age_days"].mean()) if not band.empty else 0.0,
        })
    return pd.DataFrame(rows, columns=columns)


def weekly_intake_summary(reports: pd.DataFrame) -> pd.DataFrame:
    """Summarize weekly report intake and current open workload for each cohort."""
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Reports must be provided as a pandas DataFrame.")
    required = {"reported_at", "status", "priority"}
    missing = required - set(reports.columns)
    if missing:
        raise ValueError(f"Reports are missing weekly intake fields: {', '.join(sorted(missing))}")
    columns = ["Week starting", "Reports received", "Urgent reports", "Currently open reports"]
    frame = reports[["reported_at", "status", "priority"]].copy()
    frame["reported_at"] = pd.to_datetime(frame["reported_at"], errors="coerce", utc=True)
    frame["priority"] = pd.to_numeric(frame["priority"], errors="coerce")
    frame = frame.loc[frame["reported_at"].notna()].copy()
    if frame.empty:
        return pd.DataFrame(columns=columns)
    frame["Week starting"] = (
        frame["reported_at"].dt.tz_convert(None).dt.to_period("W-SUN").dt.start_time
    )
    frame["urgent"] = frame["priority"].ge(70)
    frame["open"] = frame["status"].ne("Resolved")
    summary = frame.groupby("Week starting", as_index=False).agg(
        **{
            "Reports received": ("status", "size"),
            "Urgent reports": ("urgent", "sum"),
            "Currently open reports": ("open", "sum"),
        }
    )
    return summary[columns].sort_values("Week starting").reset_index(drop=True)


def weekday_intake_summary(reports: pd.DataFrame) -> pd.DataFrame:
    """Compare report and urgent intake across weekdays for staffing patterns."""
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Reports must be provided as a pandas DataFrame.")
    required = {"reported_at", "priority"}
    missing = required - set(reports.columns)
    if missing:
        raise ValueError(f"Reports are missing weekday intake fields: {', '.join(sorted(missing))}")
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    frame = reports[["reported_at", "priority"]].copy()
    frame["reported_at"] = pd.to_datetime(frame["reported_at"], errors="coerce", utc=True)
    frame["priority"] = pd.to_numeric(frame["priority"], errors="coerce")
    frame = frame.loc[frame["reported_at"].notna()].copy()
    frame["weekday"] = frame["reported_at"].dt.dayofweek
    frame["urgent"] = frame["priority"].ge(70)
    counts = frame.groupby("weekday").agg(
        reports_received=("priority", "size"), urgent_reports=("urgent", "sum")
    )
    summary = pd.DataFrame({"weekday": range(7)}).join(counts, on="weekday").fillna(0)
    summary["Day"] = [names[index] for index in summary["weekday"]]
    summary["reports_received"] = summary["reports_received"].astype(int)
    summary["urgent_reports"] = summary["urgent_reports"].astype(int)
    return summary[["Day", "reports_received", "urgent_reports"]]


def priority_driver_summary(reports: pd.DataFrame) -> pd.DataFrame:
    """Count how often each scoring factor appears among open reports."""
    if not isinstance(reports, pd.DataFrame):
        raise ValueError("Reports must be provided as a pandas DataFrame.")
    required = {"status", "severity", "traffic", "safety_risk", "age_days", "vulnerable_users"}
    missing = required - set(reports.columns)
    if missing:
        raise ValueError(f"Reports are missing priority driver fields: {', '.join(sorted(missing))}")
    columns = ["Priority driver", "Reports with driver", "Share of open reports"]
    frame = reports.loc[reports["status"].ne("Resolved")]
    if frame.empty:
        return pd.DataFrame(columns=columns)
    from roadsense.scoring import priority_drivers

    counts: dict[str, int] = {}
    for row in frame.itertuples(index=False):
        drivers = priority_drivers(
            row.severity,
            row.traffic,
            row.safety_risk,
            row.age_days,
            row.vulnerable_users,
            limit=5,
        )
        for driver in drivers:
            label = driver.split(" +", maxsplit=1)[0]
            if label != "No additional factors":
                counts[label] = counts.get(label, 0) + 1
    result = pd.DataFrame([
        {
            "Priority driver": driver,
            "Reports with driver": count,
            "Share of open reports": count / len(frame),
        }
        for driver, count in counts.items()
    ], columns=columns)
    return result.sort_values(
        ["Reports with driver", "Priority driver"],
        ascending=[False, True],
    ).reset_index(drop=True)


