import streamlit as st
import pandas as pd
from pathlib import Path


st.set_page_config(
    page_title="Call Transcript Dashboard",
    page_icon="📞",
    layout="wide",
)


@st.cache_data
def load_transcripts():
    csv_path = Path(__file__).resolve().parent / "call_transcripts.csv"
    data = pd.read_csv(csv_path)

    required_columns = {
        "call_id",
        "agent_id",
        "call_date",
        "duration_sec",
        "transcript",
        "resolved",
    }
    missing = required_columns.difference(data.columns)
    if missing:
        raise ValueError(
            f"Missing required CSV columns: {', '.join(sorted(missing))}"
        )

    data["call_date"] = pd.to_datetime(data["call_date"], errors="coerce")
    data["duration_sec"] = pd.to_numeric(data["duration_sec"], errors="coerce")
    data["resolved"] = data["resolved"].fillna("").astype(str).str.strip()
    data["transcript"] = data["transcript"].fillna("").astype(str)
    data["duration_min"] = data["duration_sec"] / 60
    return data


try:
    df = load_transcripts()
except (FileNotFoundError, ValueError, pd.errors.ParserError) as exc:
    st.error(f"Could not load call_transcripts.csv: {exc}")
    st.stop()


st.title("Call Transcript Dashboard")
st.caption("Explore customer support calls, resolution status, and agent activity.")

valid_dates = df["call_date"].dropna()
if valid_dates.empty:
    min_date = max_date = pd.Timestamp.today().normalize()
else:
    min_date = valid_dates.min()
    max_date = valid_dates.max()

st.sidebar.header("Filters")

date_range = st.sidebar.date_input(
    "Call date range",
    value=(min_date.date(), max_date.date()),
    min_value=min_date.date(),
    max_value=max_date.date(),
)

agent_options = sorted(df["agent_id"].dropna().astype(str).unique())
selected_agents = st.sidebar.multiselect(
    "Agent",
    options=agent_options,
    default=agent_options,
)

resolved_options = sorted(df["resolved"].dropna().astype(str).unique())
selected_status = st.sidebar.multiselect(
    "Resolution status",
    options=resolved_options,
    default=resolved_options,
)

search_text = st.sidebar.text_input("Search transcripts")

filtered = df.copy()

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date = pd.Timestamp(date_range[0])
    end_date = pd.Timestamp(date_range[1]) + pd.Timedelta(days=1)
    filtered = filtered[
        (filtered["call_date"].isna())
        | (
            (filtered["call_date"] >= start_date)
            & (filtered["call_date"] < end_date)
        )
    ]

if selected_agents:
    filtered = filtered[
        filtered["agent_id"].astype(str).isin(selected_agents)
    ]

if selected_status:
    filtered = filtered[
        filtered["resolved"].astype(str).isin(selected_status)
    ]

if search_text:
    needle = search_text.lower()
    filtered = filtered[
        filtered["transcript"].str.lower().str.contains(needle, regex=False)
    ]


total_calls = len(filtered)
resolved_calls = int(filtered["resolved"].str.lower().eq("yes").sum())
resolution_rate = (
    resolved_calls / total_calls * 100 if total_calls else 0
)
average_duration = (
    filtered["duration_sec"].mean() if total_calls else 0
)

metric_columns = st.columns(4)
metric_columns[0].metric("Filtered calls", f"{total_calls:,}")
metric_columns[1].metric("Resolved calls", f"{resolved_calls:,}")
metric_columns[2].metric("Resolution rate", f"{resolution_rate:.1f}%")
metric_columns[3].metric(
    "Average duration",
    f"{average_duration / 60:.1f} min",
)


left_chart, right_chart = st.columns(2)

with left_chart:
    st.subheader("Calls by agent")
    calls_by_agent = (
        filtered.groupby("agent_id", dropna=False)
        .size()
        .rename("calls")
        .sort_values(ascending=False)
        .reset_index()
    )
    if not calls_by_agent.empty:
        st.bar_chart(
            calls_by_agent,
            x="agent_id",
            y="calls",
        )
    else:
        st.info("No call data matches the filters.")

with right_chart:
    st.subheader("Resolution status")
    resolution_counts = (
        filtered.groupby("resolved", dropna=False)
        .size()
        .rename("calls")
        .reset_index()
    )
    if not resolution_counts.empty:
        st.bar_chart(
            resolution_counts,
            x="resolved",
            y="calls",
        )
    else:
        st.info("No resolution data matches the filters.")


st.subheader("Call records")

display_columns = [
    "call_id",
    "agent_id",
    "call_date",
    "duration_sec",
    "resolved",
]

st.dataframe(
    filtered[display_columns].sort_values(
        ["call_date", "call_id"],
        ascending=[False, True],
        na_position="last",
    ),
    use_container_width=True,
    hide_index=True,
)


st.subheader("Transcript viewer")

if filtered.empty:
    st.info("No transcripts available for the selected filters.")
else:
    records = filtered.sort_values(
        ["call_date", "call_id"],
        ascending=[False, True],
        na_position="last",
    )
    call_options = records["call_id"].astype(str).tolist()

    selected_call = st.selectbox("Select a call", call_options)
    selected_row = records[
        records["call_id"].astype(str) == selected_call
    ].iloc[0]

    detail_columns = st.columns(4)
    detail_columns[0].write(f"**Agent:** {selected_row['agent_id']}")

    call_date = (
        selected_row["call_date"].strftime("%m/%d/%Y")
        if pd.notna(selected_row["call_date"])
        else "Unknown"
    )
    detail_columns[1].write(f"**Date:** {call_date}")

    if pd.notna(selected_row["duration_sec"]):
        detail_columns[2].write(
            f"**Duration:** {selected_row['duration_sec']:.0f} sec"
        )
    else:
        detail_columns[2].write("**Duration:** Unknown")

    detail_columns[3].write(
        f"**Resolved:** {selected_row['resolved']}"
    )

    st.text_area(
        "Transcript",
        value=selected_row["transcript"],
        height=300,
        disabled=True,
    )