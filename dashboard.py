from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DATA_PATH = Path(__file__).resolve().parent / "assets" / "data.csv"

COLOR_PALETTE = [
    "#0F4C81",
    "#1B998B",
    "#ED7D3A",
    "#2E86AB",
    "#8E44AD",
    "#E74C3C",
]

st.set_page_config(
    page_title="Corvit Systems Rawalpindi | Operations & Training Dashboard",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data
def load_data(csv_path: Path) -> pd.DataFrame:
    """Load and enrich Corvit Systems Rawalpindi enrollment data."""
    df = pd.read_csv(csv_path)
    df["Enrollment_Date"] = pd.to_datetime(df["Enrollment_Date"])
    df["Enrollment_Month"] = df["Enrollment_Date"].dt.to_period("M").dt.to_timestamp()
    df["Net_Fee_PKR"] = df["Fee_PKR"] - df["Discount_PKR"]
    df["Pending_Amount_PKR"] = (df["Net_Fee_PKR"] - df["Paid_Amount_PKR"]).clip(lower=0)
    return df


def apply_filters(df: pd.DataFrame) -> pd.DataFrame:
    """Render sidebar filters and return the filtered DataFrame."""
    st.sidebar.header("Filters")

    min_date = df["Enrollment_Date"].min().date()
    max_date = df["Enrollment_Date"].max().date()
    date_selection = st.sidebar.date_input(
        "Enrollment Date Range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )

    if isinstance(date_selection, tuple) and len(date_selection) == 2:
        start_date, end_date = date_selection
    elif isinstance(date_selection, tuple) and len(date_selection) == 1:
        start_date = end_date = date_selection[0]
    else:
        start_date = end_date = date_selection

    categories = sorted(df["Category"].unique())
    selected_categories = st.sidebar.multiselect(
        "Course Category",
        options=categories,
        default=categories,
    )

    available_courses = sorted(
        df.loc[df["Category"].isin(selected_categories), "Course"].unique()
    )
    selected_courses = st.sidebar.multiselect(
        "Course",
        options=available_courses,
        default=available_courses,
    )

    batches = sorted(df["Batch"].unique())
    selected_batches = st.sidebar.multiselect(
        "Batch Shift",
        options=batches,
        default=batches,
    )

    payment_statuses = sorted(df["Payment_Status"].unique())
    selected_payments = st.sidebar.multiselect(
        "Payment Status",
        options=payment_statuses,
        default=payment_statuses,
    )

    completion_statuses = sorted(df["Completion_Status"].unique())
    selected_completion = st.sidebar.multiselect(
        "Completion Status",
        options=completion_statuses,
        default=completion_statuses,
    )

    mask = (
        (df["Enrollment_Date"].dt.date >= start_date)
        & (df["Enrollment_Date"].dt.date <= end_date)
        & (df["Category"].isin(selected_categories))
        & (df["Course"].isin(selected_courses))
        & (df["Batch"].isin(selected_batches))
        & (df["Payment_Status"].isin(selected_payments))
        & (df["Completion_Status"].isin(selected_completion))
    )
    filtered = df.loc[mask].copy()

    st.sidebar.divider()
    st.sidebar.caption(
        f"Showing **{len(filtered):,}** of **{len(df):,}** student records"
    )
    return filtered


def format_pkr(amount: float) -> str:
    """Format numeric value as Pakistani Rupees."""
    return f"PKR {amount:,.0f}"


def render_kpis(df: pd.DataFrame) -> None:
    """Display top-level KPI metrics."""
    total_students = len(df)
    total_net_fee = df["Net_Fee_PKR"].sum()
    total_collected = df["Paid_Amount_PKR"].sum()
    total_pending = df["Pending_Amount_PKR"].sum()
    collection_rate = (total_collected / total_net_fee * 100) if total_net_fee else 0.0

    avg_attendance = df["Attendance_Pct"].mean()
    avg_score = df["Assessment_Score"].mean()

    completed_count = int((df["Completion_Status"] == "Completed").sum())
    certified_count = int((df["Certification_Status"] == "Certified").sum())
    cert_rate = (certified_count / completed_count * 100) if completed_count else 0.0

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Total Enrollments", f"{total_students:,}", f"{completed_count} completed")
    col2.metric(
        "Revenue Collected",
        format_pkr(total_collected),
        f"{collection_rate:.1f}% of net fees",
    )
    col3.metric("Pending Receivables", format_pkr(total_pending))
    col4.metric(
        "Avg Attendance",
        f"{avg_attendance:.1f}%",
        f"Avg Score: {avg_score:.1f}/100",
    )
    col5.metric(
        "Certified Students",
        f"{certified_count:,}",
        f"{cert_rate:.1f}% of completed",
    )


def style_figure(fig: go.Figure, title: str, height: int = 390) -> go.Figure:
    """Apply consistent styling to Plotly figures."""
    fig.update_layout(
        title=title,
        template="plotly_white",
        height=height,
        margin=dict(l=20, r=20, t=50, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return fig


def render_overview_tab(df: pd.DataFrame) -> None:
    """Render enrollment trends, course popularity, and batch/category mix."""
    monthly = (
        df.groupby("Enrollment_Month", as_index=False)
        .agg(
            Enrollments=("Student_ID", "count"),
            Revenue_PKR=("Paid_Amount_PKR", "sum"),
        )
        .sort_values("Enrollment_Month")
    )

    col_left, col_right = st.columns(2)
    with col_left:
        fig_enroll = px.line(
            monthly,
            x="Enrollment_Month",
            y="Enrollments",
            markers=True,
            color_discrete_sequence=[COLOR_PALETTE[0]],
        )
        fig_enroll.update_traces(line=dict(width=3))
        fig_enroll.update_xaxes(title="Month")
        fig_enroll.update_yaxes(title="Student Enrollments")
        st.plotly_chart(
            style_figure(fig_enroll, "Monthly Enrollment Trend"),
            use_container_width=True,
        )

    with col_right:
        fig_rev = px.bar(
            monthly,
            x="Enrollment_Month",
            y="Revenue_PKR",
            color_discrete_sequence=[COLOR_PALETTE[1]],
        )
        fig_rev.update_xaxes(title="Month")
        fig_rev.update_yaxes(title="Revenue Collected (PKR)")
        st.plotly_chart(
            style_figure(fig_rev, "Monthly Fee Collection (PKR)"),
            use_container_width=True,
        )

    course_summary = (
        df.groupby(["Course", "Category"], as_index=False)
        .agg(
            Enrollments=("Student_ID", "count"),
            Collected_PKR=("Paid_Amount_PKR", "sum"),
        )
        .sort_values("Enrollments", ascending=True)
    )

    col_c1, col_c2 = st.columns((1.35, 1))
    with col_c1:
        fig_course = px.bar(
            course_summary,
            x="Enrollments",
            y="Course",
            color="Category",
            orientation="h",
            color_discrete_sequence=COLOR_PALETTE,
            text="Enrollments",
        )
        fig_course.update_traces(textposition="outside")
        fig_course.update_xaxes(title="Students Enrolled")
        fig_course.update_yaxes(title="")
        st.plotly_chart(
            style_figure(fig_course, "Enrollments by Course & Category", height=430),
            use_container_width=True,
        )

    with col_c2:
        batch_counts = df.groupby("Batch", as_index=False).agg(
            Enrollments=("Student_ID", "count")
        )
        fig_batch = px.pie(
            batch_counts,
            names="Batch",
            values="Enrollments",
            hole=0.48,
            color_discrete_sequence=COLOR_PALETTE,
        )
        fig_batch.update_traces(textinfo="percent+label")
        st.plotly_chart(
            style_figure(fig_batch, "Batch Shift Distribution", height=430),
            use_container_width=True,
        )


def render_academics_tab(df: pd.DataFrame) -> None:
    """Render attendance, scores, certification outcomes, and instructor metrics."""
    course_perf = (
        df.groupby("Course", as_index=False)
        .agg(
            Avg_Attendance=("Attendance_Pct", "mean"),
            Avg_Score=("Assessment_Score", "mean"),
            Students=("Student_ID", "count"),
        )
        .sort_values("Avg_Score", ascending=False)
    )

    col1, col2 = st.columns(2)
    with col1:
        perf_melted = course_perf.melt(
            id_vars="Course",
            value_vars=["Avg_Attendance", "Avg_Score"],
            var_name="Metric",
            value_name="Percentage",
        )
        perf_melted["Metric"] = perf_melted["Metric"].replace(
            {"Avg_Attendance": "Avg Attendance (%)", "Avg_Score": "Avg Assessment Score"}
        )
        fig_perf = px.bar(
            perf_melted,
            x="Course",
            y="Percentage",
            color="Metric",
            barmode="group",
            color_discrete_sequence=[COLOR_PALETTE[0], COLOR_PALETTE[2]],
        )
        fig_perf.update_xaxes(title="", tickangle=-25)
        fig_perf.update_yaxes(title="Score / Attendance (%)", range=[0, 105])
        st.plotly_chart(
            style_figure(fig_perf, "Attendance vs. Assessment Score by Course", height=420),
            use_container_width=True,
        )

    with col2:
        cert_breakdown = (
            df.groupby(["Course", "Certification_Status"], as_index=False)
            .agg(Count=("Student_ID", "count"))
        )
        fig_cert = px.bar(
            cert_breakdown,
            x="Course",
            y="Count",
            color="Certification_Status",
            barmode="stack",
            color_discrete_sequence=COLOR_PALETTE,
        )
        fig_cert.update_xaxes(title="", tickangle=-25)
        fig_cert.update_yaxes(title="Number of Students")
        st.plotly_chart(
            style_figure(fig_cert, "Certification Outcomes by Course", height=420),
            use_container_width=True,
        )

    st.subheader("Instructor Performance Summary")
    instructor_stats = (
        df.groupby("Instructor", as_index=False)
        .agg(
            Students=("Student_ID", "count"),
            Courses_Taught=("Course", "nunique"),
            Avg_Attendance_Pct=("Attendance_Pct", "mean"),
            Avg_Assessment_Score=("Assessment_Score", "mean"),
            Completed=("Completion_Status", lambda s: int((s == "Completed").sum())),
            Certified=("Certification_Status", lambda s: int((s == "Certified").sum())),
        )
        .sort_values("Students", ascending=False)
    )
    instructor_stats["Avg_Attendance_Pct"] = instructor_stats["Avg_Attendance_Pct"].round(1)
    instructor_stats["Avg_Assessment_Score"] = instructor_stats["Avg_Assessment_Score"].round(1)
    st.dataframe(instructor_stats, use_container_width=True, hide_index=True)


def render_financials_tab(df: pd.DataFrame) -> None:
    """Render fee collection, pending dues, payment status, and lead sources."""
    course_fin = (
        df.groupby("Course", as_index=False)
        .agg(
            Collected=("Paid_Amount_PKR", "sum"),
            Pending=("Pending_Amount_PKR", "sum"),
        )
        .sort_values("Collected", ascending=False)
    )
    fin_melted = course_fin.melt(
        id_vars="Course",
        value_vars=["Collected", "Pending"],
        var_name="Status",
        value_name="Amount_PKR",
    )

    col1, col2 = st.columns((1.4, 1))
    with col1:
        fig_fin = px.bar(
            fin_melted,
            x="Course",
            y="Amount_PKR",
            color="Status",
            barmode="stack",
            color_discrete_sequence=[COLOR_PALETTE[1], COLOR_PALETTE[5]],
        )
        fig_fin.update_xaxes(title="", tickangle=-25)
        fig_fin.update_yaxes(title="Amount (PKR)")
        st.plotly_chart(
            style_figure(fig_fin, "Collected Fees vs. Pending Dues by Course", height=420),
            use_container_width=True,
        )

    with col2:
        pay_counts = df.groupby("Payment_Status", as_index=False).agg(
            Students=("Student_ID", "count")
        )
        fig_pay = px.pie(
            pay_counts,
            names="Payment_Status",
            values="Students",
            hole=0.45,
            color_discrete_sequence=[COLOR_PALETTE[1], COLOR_PALETTE[2], COLOR_PALETTE[5]],
        )
        fig_pay.update_traces(textinfo="percent+label")
        st.plotly_chart(
            style_figure(fig_pay, "Payment Status Breakdown", height=420),
            use_container_width=True,
        )

    lead_stats = (
        df.groupby("Lead_Source", as_index=False)
        .agg(
            Enrollments=("Student_ID", "count"),
            Revenue_PKR=("Paid_Amount_PKR", "sum"),
        )
        .sort_values("Enrollments", ascending=False)
    )
    fig_lead = px.bar(
        lead_stats,
        x="Lead_Source",
        y="Enrollments",
        color="Revenue_PKR",
        color_continuous_scale="Teal",
        text="Enrollments",
    )
    fig_lead.update_traces(textposition="outside")
    fig_lead.update_xaxes(title="Lead Source")
    fig_lead.update_yaxes(title="Enrollments")
    st.plotly_chart(
        style_figure(fig_lead, "Enrollments & Revenue by Lead Source", height=370),
        use_container_width=True,
    )


def render_records_tab(df: pd.DataFrame) -> None:
    """Render searchable student records table and CSV download."""
    search_query = st.text_input(
        "Search by Student ID, Student Name, or Instructor",
        placeholder="e.g., CRV-RWP-1033, Ayesha, or Tariq",
    ).strip()

    display_df = df.copy()
    if search_query:
        q = search_query.lower()
        search_mask = (
            display_df["Student_ID"].str.lower().str.contains(q, na=False)
            | display_df["Student_Name"].str.lower().str.contains(q, na=False)
            | display_df["Instructor"].str.lower().str.contains(q, na=False)
        )
        display_df = display_df.loc[search_mask]

    display_columns = [
        "Student_ID",
        "Student_Name",
        "Course",
        "Category",
        "Batch",
        "Instructor",
        "Enrollment_Date",
        "Net_Fee_PKR",
        "Paid_Amount_PKR",
        "Pending_Amount_PKR",
        "Payment_Status",
        "Attendance_Pct",
        "Assessment_Score",
        "Completion_Status",
        "Certification_Status",
        "Lead_Source",
    ]

    table_df = display_df[display_columns].sort_values(
        ["Enrollment_Date", "Student_ID"], ascending=[False, True]
    ).copy()
    table_df["Enrollment_Date"] = table_df["Enrollment_Date"].dt.strftime("%Y-%m-%d")

    st.dataframe(table_df, use_container_width=True, hide_index=True)

    csv_bytes = table_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download Filtered Records as CSV",
        data=csv_bytes,
        file_name="corvit_rawalpindi_filtered_records.csv",
        mime="text/csv",
    )


def main() -> None:
    """Run the Corvit Systems Rawalpindi Streamlit dashboard."""
    st.title("Corvit Systems Rawalpindi — Training & Operations Dashboard")
    st.caption(
        "Interactive analytics across student enrollments, fee collection, attendance, "
        "assessments, and certifications (dummy dataset)."
    )

    if not DATA_PATH.exists():
        st.error(f"Dataset not found at `{DATA_PATH}`. Ensure `assets/data.csv` exists.")
        st.stop()

    raw_df = load_data(DATA_PATH)
    filtered_df = apply_filters(raw_df)

    if filtered_df.empty:
        st.warning("No records match the selected filters. Adjust your filter criteria.")
        st.stop()

    render_kpis(filtered_df)
    st.divider()

    tab_overview, tab_academics, tab_financials, tab_records = st.tabs(
        [
            "Overview & Enrollments",
            "Academics & Certifications",
            "Financials & Lead Sources",
            "Student Records",
        ]
    )

    with tab_overview:
        render_overview_tab(filtered_df)

    with tab_academics:
        render_academics_tab(filtered_df)

    with tab_financials:
        render_financials_tab(filtered_df)

    with tab_records:
        render_records_tab(filtered_df)


if __name__ == "__main__":
    main()
