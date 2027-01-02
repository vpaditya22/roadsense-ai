"""Streamlit views for citizen reporting and municipal triage."""

from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

from roadsense.data import (
    age_bucket_summary,
    add_report,
    ALLOWED_STATUS_TRANSITIONS,
    build_triage_queue,
    dashboard_summary,
    find_nearby_reports,
    filter_reports,
    feedback_options_for_status,
    filter_reports_by_date,
    issue_type_summary,
    issue_resolution_summary,
    potential_duplicate_reports,
    open_issue_hotspots,
    priority_sla_summary,
    priority_driver_summary,
    weekly_intake_summary,
    weekday_intake_summary,
    new_report_id,
    triage_queue_csv,
    update_report,
)
from roadsense.scoring import priority_drivers, score_priority

STATUS_ORDER = ["New", "Assigned", "In progress", "Resolved"]


def render_app(reports: pd.DataFrame) -> None:
    if "reports" not in st.session_state:
        st.session_state.reports = reports
    st.markdown("<div class='eyebrow'>CITY OPERATIONS • PROTOTYPE</div>", unsafe_allow_html=True)
    st.title("RoadSense AI")
    st.caption("A shared view of street issues, repair urgency, and community feedback.")
    st.info("Demo workspace · all dashboard reports and performance figures are synthetic. Reports you submit stay in this browser session.", icon="🧪")

    page = st.radio("Choose a workspace", ["City dashboard", "Report an issue", "How prioritization works"], horizontal=True, label_visibility="collapsed")
    if page == "Report an issue":
        render_report_form()
    elif page == "How prioritization works":
        render_scoring_guide()
    else:
        render_dashboard(st.session_state.reports)


def render_dashboard(reports: pd.DataFrame) -> None:
    with st.sidebar:
        st.header("Explore reports")
        status_filter = st.multiselect("Status", STATUS_ORDER, default=STATUS_ORDER)
        issue_filter = st.multiselect("Issue type", sorted(reports.issue_type.unique()), default=sorted(reports.issue_type.unique()))
        report_search = st.text_input("Find report, street, or description")
        minimum_priority = st.slider("Minimum priority", 0, 100, 0)
        overdue_after_days = st.slider("Overdue after (days)", 1, 60, 14)
        submitted_dates = pd.to_datetime(reports["reported_at"], errors="coerce").dropna().dt.date
        date_bounds = (
            (min(submitted_dates), max(submitted_dates))
            if not submitted_dates.empty
            else (date.today(), date.today())
        )
        submission_range = st.date_input(
            "Submission date range",
            value=date_bounds,
            help="Filters reports by the calendar date in their submission timestamp.",
        )
        st.divider()
        st.caption("Prototype boundary")
        st.caption("No live city feeds, dispatch, or model inference are connected.")

    filtered = filter_reports(reports, status_filter, issue_filter, report_search, minimum_priority)
    if isinstance(submission_range, (tuple, list)) and len(submission_range) == 2:
        filtered = filter_reports_by_date(filtered, submission_range[0], submission_range[1])
    st.subheader("Operations at a glance")
    summary = dashboard_summary(filtered, overdue_after_days=overdue_after_days)
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Open reports", summary["open_reports"], help="Synthetic sample plus reports submitted in this session; respects current filters")
    k2.metric("Urgent triage", summary["urgent_reports"], help="Rule-based score of 70 or higher; respects current filters")
    k3.metric("Resolved", summary["resolved_reports"])
    k4.metric("Average open age", f"{summary['average_open_age_days']} days", help="Mean age for open reports in the current view")
    k5.metric("Overdue reports", summary["overdue_reports"], help=f"Open reports waiting at least {overdue_after_days} days in the current view")

    st.subheader("Priority service targets")
    st.caption("Illustrative age targets: urgent 3 days, high 7, standard 14, low 30. Overdue means age is greater than the target.")
    sla_summary = priority_sla_summary(filtered)
    st.plotly_chart(
        px.bar(
            sla_summary,
            x="Overdue reports",
            y="Priority tier",
            orientation="h",
            hover_data=["Age target (days)", "Open reports", "Average age (days)"],
            title="Open reports past their priority age target",
        ),
        use_container_width=True,
    )
    driver_summary = priority_driver_summary(filtered)
    if not driver_summary.empty:
        st.subheader("What drives open report priority")
        driver_chart = px.bar(
            driver_summary,
            x="Reports with driver",
            y="Priority driver",
            orientation="h",
            hover_data=["Share of open reports"],
            title="Top contributing score factors across open reports",
        )
        driver_chart.update_xaxes(rangemode="tozero")
        st.plotly_chart(driver_chart, use_container_width=True)

    left, right = st.columns([1.55, 1])
    with left:
        st.subheader("Report map")
        st.caption("Markers show approximate demo locations in Indore; locations are illustrative.")
        st.map(filtered.rename(columns={"latitude": "lat", "longitude": "lon"})[["lat", "lon"]], color="#e05a47", size=100)
    with right:
        st.subheader("Backlog by status")
        counts = filtered.groupby("status", as_index=False).size().rename(columns={"size": "reports"})
        chart = px.bar(counts, x="reports", y="status", orientation="h", color="status",
                       color_discrete_map={"New": "#e5a34d", "Assigned": "#4d82b8", "In progress": "#8b78c8", "Resolved": "#40a784"})
        chart.update_layout(showlegend=False, height=250, margin=dict(l=0, r=10, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(chart, use_container_width=True)

    st.subheader("Repeated open issue locations")
    hotspots = open_issue_hotspots(filtered)
    if hotspots.empty:
        st.info("No open reports have valid coordinates in the current view.")
    else:
        st.caption("Markers show approximate 100-meter map cells. Combine this view with field review before dispatch.")
        st.map(
            hotspots.rename(columns={"latitude": "lat", "longitude": "lon"})[["lat", "lon"]],
            size=hotspots["open_reports"].astype(float) * 20,
            color="#c74440",
        )
        st.dataframe(hotspots, hide_index=True, use_container_width=True)

    st.subheader("Potential duplicate reports")
    st.caption("Open reports of the same issue type within 100 meters are grouped as review candidates.")
    duplicates = potential_duplicate_reports(filtered, radius_m=100)
    if duplicates.empty:
        st.info("No nearby open reports of the same issue type were found.")
    else:
        st.dataframe(duplicates, hide_index=True, use_container_width=True)
        st.download_button(
            "Download potential duplicates as CSV",
            data=duplicates.to_csv(index=False).encode("utf-8"),
            file_name="roadsense-potential-duplicates.csv",
            mime="text/csv",
        )

    st.subheader("Open workload by issue type")
    issue_summary = issue_type_summary(filtered)
    issue_chart = px.bar(
        issue_summary,
        x="open_reports",
        y="issue_type",
        orientation="h",
        hover_data=["total_reports", "urgent_reports", "average_priority"],
        title="Open and urgent reports by issue category",
        labels={"open_reports": "Open reports", "issue_type": "Issue type"},
    )
    st.plotly_chart(issue_chart, use_container_width=True)

    st.subheader("Resolution rate by issue type")
    resolution_summary = issue_resolution_summary(filtered)
    if resolution_summary.empty:
        st.info("No reports match the current filters, so resolution rates are unavailable.")
    else:
        resolution_chart = px.bar(
            resolution_summary,
            x="resolution_rate",
            y="issue_type",
            orientation="h",
            hover_data=["total_reports", "resolved_reports"],
            title="Share of reports marked resolved by issue category",
            labels={
                "resolution_rate": "Resolved share",
                "issue_type": "Issue type",
            },
        )
        resolution_chart.update_xaxes(tickformat=".0%", range=[0, 1])
        st.plotly_chart(resolution_chart, use_container_width=True)

    st.subheader("Open report age")
    age_summary = age_bucket_summary(filtered)
    age_chart = px.bar(
        age_summary,
        x="Open reports",
        y="Age band",
        orientation="h",
        hover_data=["Urgent reports"],
        title="Backlog grouped by time waiting",
    )
    st.plotly_chart(age_chart, use_container_width=True)

    st.subheader("Weekly report intake")
    weekly_summary = weekly_intake_summary(filtered)
    if weekly_summary.empty:
        st.info("No reports with valid submission dates match the current filters.")
    else:
        st.caption("Report counts use submission week; open counts reflect each report's current status.")
        weekly_chart = px.line(
            weekly_summary,
            x="Week starting",
            y=["Reports received", "Urgent reports", "Currently open reports"],
            markers=True,
            title="Report intake and current backlog by submission week",
        )
        st.plotly_chart(weekly_chart, use_container_width=True)

    st.subheader("Report intake by day of week")
    weekday_summary = weekday_intake_summary(filtered)
    weekday_chart = px.bar(
        weekday_summary,
        x="Day",
        y="reports_received",
        hover_data=["urgent_reports"],
        title="Submitted reports by weekday",
        labels={"reports_received": "Reports received", "Day": "Submission day"},
    )
    st.plotly_chart(weekday_chart, use_container_width=True)

    st.subheader("Triage queue")
    queue = build_triage_queue(filtered)
    st.download_button(
        "Download open triage queue as CSV",
        data=triage_queue_csv(filtered),
        file_name="roadsense-triage-queue.csv",
        mime="text/csv",
        disabled=queue.empty,
    )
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
    display = queue[["report_id", "issue_type", "road_name", "severity", "priority", "top_priority_drivers", "status", "age_days", "feedback"]].rename(columns={
        "report_id": "Report", "issue_type": "Issue", "road_name": "Street", "severity": "Severity / 5", "priority": "Priority / 100", "top_priority_drivers": "Top priority drivers", "status": "Status", "age_days": "Age (days)", "feedback": "Community feedback",
    })
    st.dataframe(display, hide_index=True, use_container_width=True, column_config={"Priority / 100": st.column_config.ProgressColumn("Priority / 100", min_value=0, max_value=100, format="%d")})
    if queue.empty:
        st.info("No open reports match the current filters.")
    else:
        render_status_feedback(queue)


def render_status_feedback(queue: pd.DataFrame) -> None:
    st.subheader("Update a report")
    options = {f"{row.report_id} · {row.issue_type} · {row.road_name}": row.report_id for row in queue.itertuples()}
    selected = st.selectbox("Report", list(options))
    report_id = options[selected]
    row = queue.loc[queue.report_id == report_id].iloc[0]
    allowed_statuses = [
        status for status in STATUS_ORDER
        if status in ALLOWED_STATUS_TRANSITIONS.get(row.status, set())
    ]
    new_status = st.selectbox(
        "Status",
        allowed_statuses,
        index=allowed_statuses.index(row.status),
        key=f"status-{report_id}",
    )
    feedback_options = feedback_options_for_status(new_status)
    feedback_default = row.feedback if row.feedback in feedback_options else feedback_options[0]
    feedback = st.selectbox(
        "Community feedback",
        feedback_options,
        index=feedback_options.index(feedback_default),
        key=f"feedback-{report_id}",
    )
    if st.button("Save update", type="primary"):
        st.session_state.reports = update_report(
            st.session_state.reports,
            report_id,
            new_status,
            feedback,
        )
        st.success(f"Updated {report_id}. This change is held in the current browser session.")
        st.rerun()


def render_report_form() -> None:
    st.subheader("Tell the city what you found")
    st.write("A clear location and a short description help the right team review an issue.")
    with st.form("citizen_report", clear_on_submit=True):
        col_a, col_b = st.columns(2)
        issue = col_a.selectbox("Issue type", ["Pothole", "Cracking", "Waterlogging", "Broken surface", "Other"])
        severity_label = col_b.select_slider("How serious does it look?", options=["Minor", "Moderate", "Severe"], value="Moderate")
        location = st.text_input("Street or landmark", placeholder="e.g., near the public library")
        c1, c2 = st.columns(2)
        lat = c1.number_input("Latitude (demo area)", min_value=22.60, max_value=22.85, value=22.7196, format="%.5f", help="Approximate Indore coordinates for the prototype")
        lon = c2.number_input("Longitude (demo area)", min_value=75.75, max_value=75.95, value=75.8577, format="%.5f")
        exposure_col, safety_col = st.columns(2)
        traffic = exposure_col.slider("Traffic exposure", min_value=1, max_value=5, value=3, help="Estimated road use, from low to high")
        safety_risk = safety_col.slider("Safety risk", min_value=1, max_value=5, value=3, help="Observed potential for immediate harm, from low to high")
        vulnerable_users = st.checkbox("Near a school, crossing, or route used by vulnerable road users")
        description = st.text_area("What should the repair team know?", max_chars=300, placeholder="Describe the damage or any immediate safety concern.")
        photo = st.file_uploader("Add a photo (optional)", type=["jpg", "jpeg", "png"], help="The active Streamlit server receives the image in session memory. This prototype does not save or analyze it.")
        consent = st.checkbox("I understand this portfolio prototype stores my report only in this browser session.")
        submit = st.form_submit_button("Submit report", type="primary")
    if submit:
        if not location.strip() or not description.strip():
            st.error("Add a street or landmark and a short description.")
            return
        if not consent:
            st.error("Please confirm how this prototype handles your report.")
            return
        severity = {"Minor": 2, "Moderate": 3, "Severe": 5}[severity_label]
        report_id = new_report_id()
        report = {"report_id": report_id, "issue_type": issue, "road_name": location.strip(), "latitude": lat, "longitude": lon,
                  "severity": severity, "traffic": traffic, "safety_risk": safety_risk, "age_days": 0,
                  "vulnerable_users": vulnerable_users, "status": "New", "feedback": "Awaiting confirmation",
                  "reported_at": pd.Timestamp(date.today()), "description": description.strip(), "image_attached": photo is not None}
        nearby = find_nearby_reports(
            st.session_state.reports,
            lat,
            lon,
            radius_m=100,
            issue_type=issue,
        )
        if not nearby.empty:
            matches = ", ".join(
                f"{row.report_id} ({row.distance_m:.0f} m)"
                for row in nearby.head(3).itertuples()
            )
            st.warning(f"Possible nearby reports of this issue: {matches}. Your report will still be submitted for review.")
        st.session_state.reports = add_report(st.session_state.reports, report)
        st.success(f"Report {report_id} added to the in-session demo queue. Thank you for helping improve street safety.")
        st.caption("A production service would confirm receipt, protect contact and image data, and provide a real municipal follow-up channel.")


def render_scoring_guide() -> None:
    st.subheader("A transparent starting point for triage")
    st.write("RoadSense ranks reports for human review using five configurable signals. A score can focus attention; it cannot replace an engineer’s inspection or local policy.")
    factors = pd.DataFrame({"Signal": ["Observed severity", "Traffic exposure", "Safety risk", "Time waiting", "Vulnerable road users"],
                            "Weight": ["35%", "20%", "25%", "10%", "10%"],
                            "Why it matters": ["Larger defects may need faster attention.", "More road users can be exposed.", "Potential harm influences urgency.", "Older reports should not disappear in the queue.", "Nearby schools, crossings, or high-footfall areas may need additional care."]})
    st.dataframe(factors, hide_index=True, use_container_width=True)
    severity = st.slider("Try the score · severity", 1, 5, 4)
    traffic = st.slider("Traffic exposure", 1, 5, 3)
    safety = st.slider("Safety risk", 1, 5, 4)
    age = st.slider("Days waiting", 0, 30, 7)
    vulnerable = st.checkbox("Near a school, crossing, or other vulnerable road-user location")
    result = score_priority(severity, traffic, safety, age, vulnerable)
    st.metric("Illustrative triage score", f"{result.score} / 100 · {result.tier}")
    st.caption("Weights and thresholds are product assumptions for demonstration, not empirically validated or approved by a municipality.")

