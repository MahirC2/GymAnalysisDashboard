import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DB_PATH = Path(__file__).with_name("gym_class_booking.db")

st.set_page_config(page_title="Gym Class Booking Dashboard", layout="wide")
st.title("Gym Class Booking and Attendance Dashboard")
st.caption("This dashboard connects to the SQLite database, runs multi-table SQL queries, and visualises the results.")


@st.cache_data
def run_query(sql: str) -> pd.DataFrame:
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(sql, conn)


QUERIES = {
    "Attendance rate by class type": """
        SELECT
            ct.class_name,
            COUNT(b.booking_id) AS total_bookings,
            SUM(CASE WHEN a.attended = 1 THEN 1 ELSE 0 END) AS total_attended,
            ROUND(100.0 * SUM(CASE WHEN a.attended = 1 THEN 1 ELSE 0 END) / COUNT(b.booking_id), 2) AS attendance_rate_percentage
        FROM ClassType ct
        JOIN ClassSession cs ON ct.class_type_id = cs.class_type_id
        JOIN Booking b ON cs.class_session_id = b.class_session_id
        LEFT JOIN Attendance a ON b.booking_id = a.booking_id
        WHERE b.booking_status = 'Booked'
        GROUP BY ct.class_name
        ORDER BY attendance_rate_percentage DESC;
    """,
    "Trainer utilisation": """
        SELECT
            t.first_name || ' ' || t.last_name AS trainer_name,
            COUNT(DISTINCT cs.class_session_id) AS sessions_delivered,
            COUNT(b.booking_id) AS total_bookings,
            SUM(CASE WHEN a.attended = 1 THEN 1 ELSE 0 END) AS total_attendance,
            ROUND(100.0 * SUM(CASE WHEN a.attended = 1 THEN 1 ELSE 0 END) / COUNT(b.booking_id), 2) AS attendance_rate_percentage
        FROM Trainer t
        JOIN ClassSession cs ON t.trainer_id = cs.trainer_id
        LEFT JOIN Booking b ON cs.class_session_id = b.class_session_id AND b.booking_status = 'Booked'
        LEFT JOIN Attendance a ON b.booking_id = a.booking_id
        GROUP BY t.trainer_id, trainer_name
        ORDER BY total_attendance DESC;
    """,
    "Member no-show rate": """
        SELECT
            m.member_id,
            m.first_name || ' ' || m.last_name AS member_name,
            mt.type_name AS membership_type,
            COUNT(b.booking_id) AS total_bookings,
            SUM(CASE WHEN a.attended = 0 THEN 1 ELSE 0 END) AS no_shows,
            ROUND(100.0 * SUM(CASE WHEN a.attended = 0 THEN 1 ELSE 0 END) / COUNT(b.booking_id), 2) AS no_show_rate_percentage
        FROM Member m
        JOIN MembershipType mt ON m.membership_type_id = mt.membership_type_id
        JOIN Booking b ON m.member_id = b.member_id AND b.booking_status = 'Booked'
        LEFT JOIN Attendance a ON b.booking_id = a.booking_id
        GROUP BY m.member_id, member_name, mt.type_name
        HAVING COUNT(b.booking_id) >= 3
        ORDER BY no_show_rate_percentage DESC
        LIMIT 10;
    """,
    "Membership engagement": """
        SELECT
            mt.type_name AS membership_type,
            COUNT(DISTINCT m.member_id) AS active_members,
            COUNT(b.booking_id) AS total_bookings,
            SUM(CASE WHEN a.attended = 1 THEN 1 ELSE 0 END) AS total_attendance,
            ROUND(1.0 * SUM(CASE WHEN a.attended = 1 THEN 1 ELSE 0 END) / COUNT(DISTINCT m.member_id), 2) AS average_attended_classes_per_member
        FROM MembershipType mt
        JOIN Member m ON mt.membership_type_id = m.membership_type_id
        LEFT JOIN Booking b ON m.member_id = b.member_id AND b.booking_status = 'Booked'
        LEFT JOIN Attendance a ON b.booking_id = a.booking_id
        WHERE m.status = 'Active'
        GROUP BY mt.type_name
        ORDER BY average_attended_classes_per_member DESC;
    """,
}

kpi_sql = """
SELECT
    (SELECT COUNT(*) FROM Member WHERE status = 'Active') AS active_members,
    (SELECT COUNT(*) FROM ClassSession) AS class_sessions,
    (SELECT COUNT(*) FROM Booking WHERE booking_status = 'Booked') AS total_bookings,
    (SELECT COUNT(*) FROM Attendance WHERE attended = 1) AS total_attendance,
    ROUND(100.0 * (SELECT COUNT(*) FROM Attendance WHERE attended = 1) /
          (SELECT COUNT(*) FROM Booking WHERE booking_status = 'Booked'), 2) AS overall_attendance_rate;
"""
kpi = run_query(kpi_sql).iloc[0]
cols = st.columns(5)
cols[0].metric("Active members", int(kpi["active_members"]))
cols[1].metric("Class sessions", int(kpi["class_sessions"]))
cols[2].metric("Total bookings", int(kpi["total_bookings"]))
cols[3].metric("Total attendance", int(kpi["total_attendance"]))
cols[4].metric("Attendance rate", f"{kpi['overall_attendance_rate']}%")

analysis_name = st.sidebar.selectbox("Choose analysis", list(QUERIES.keys()))
df = run_query(QUERIES[analysis_name])

st.subheader(analysis_name)
st.dataframe(df, use_container_width=True)

if analysis_name == "Attendance rate by class type":
    fig = px.bar(df, x="class_name", y="attendance_rate_percentage", text="attendance_rate_percentage",
                 title="Attendance rate by class type")
    st.plotly_chart(fig, use_container_width=True)
elif analysis_name == "Trainer utilisation":
    fig = px.bar(df, x="trainer_name", y="total_attendance", text="total_attendance",
                 title="Total attendance by trainer")
    st.plotly_chart(fig, use_container_width=True)
elif analysis_name == "Member no-show rate":
    fig = px.bar(df, x="member_name", y="no_show_rate_percentage", text="no_show_rate_percentage",
                 title="Highest member no-show rates")
    st.plotly_chart(fig, use_container_width=True)
elif analysis_name == "Membership engagement":
    fig = px.bar(df, x="membership_type", y="average_attended_classes_per_member",
                 text="average_attended_classes_per_member",
                 title="Average attended classes per active member by membership type")
    st.plotly_chart(fig, use_container_width=True)

with st.expander("Show SQL used for this analysis"):
    st.code(QUERIES[analysis_name], language="sql")

with st.expander("Raw database table preview"):
    table = st.selectbox("Select table",
                         ["MembershipType", "Member", "Trainer", "ClassType", "ClassSession", "Booking", "Attendance"])
    st.dataframe(run_query(f"SELECT * FROM {table} LIMIT 50;"), use_container_width=True)
