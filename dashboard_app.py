import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path

# ------------------- PAGE CONFIG -------------------
st.set_page_config(page_title="Secondary Analysis", layout="wide")

# ------------------- LOGO -------------------
logo_path = Path("Integrated Insights Logo.jpg")
if logo_path.exists():
    st.image(str(logo_path), width=160)

# ------------------- SIDEBAR: DASHBOARD TITLES -------------------
st.sidebar.header("Dashboard Settings")
dashboard_title = st.sidebar.text_input(
    "Dashboard Title",
    value="📊 Integrated Insights Dashboard",
)
dashboard_subtitle = st.sidebar.text_input(
    "Dashboard Subtitle (optional)",
    value="Explore and compare response patterns across profiles",
)

# ------------------- MAIN TITLES -------------------
st.title(dashboard_title)
if dashboard_subtitle.strip():
    st.caption(dashboard_subtitle)

# ------------------- FILE UPLOAD -------------------
uploaded = st.file_uploader("Upload your Excel file", type=["xlsx"])
if not uploaded:
    st.info("👆 Upload a file to begin.")
    st.stop()

# ------------------- LOAD DATA (CACHED) -------------------
@st.cache_data(show_spinner=False)
def load_and_prepare_data(uploaded_file):
    raw_df = pd.read_excel(uploaded_file, sheet_name="TABULATED DATA", header=None)
    # Ignore header and footer junk
    df = raw_df.iloc[15:9990, 3:].copy()
    df.dropna(axis=1, how="all", inplace=True)

    profiles = df.iloc[0, 2:].dropna().astype(str).tolist()
    data = df.iloc[1:].copy()
    data.columns = ["Question", "Answer"] + profiles
    return data, profiles

data, profiles = load_and_prepare_data(uploaded)

# ------------------- QUESTION LIST -------------------
questions = sorted(data["Question"].dropna().astype(str).str.strip().unique())
chart_types = ["Column", "Bar", "Stacked Column", "Stacked Bar", "Donut"]

# ------------------- DEFAULT COLOR PALETTE -------------------
default_palette = [
    "#A62019",  # deep red
    "#E76F00",  # orange
    "#F2C200",  # yellow
    "#A8C545",  # light green
    "#58A55C",  # green
    "#48A9C5",  # light blue
    "#2E6FA7",  # blue
    "#174C83",  # navy
    "#5C2E91",  # purple
    "#7F3C8D",  # violet
]

# Initialize persistent profile colors
if "profile_colors" not in st.session_state:
    st.session_state["profile_colors"] = {}
    for i, p in enumerate(profiles):
        st.session_state["profile_colors"][p] = default_palette[i % len(default_palette)]

# ------------------- CHART CONTROLS -------------------
st.sidebar.header("Chart Controls")
selected_question = st.sidebar.selectbox("Select Question", questions)
selected_profiles = st.sidebar.multiselect(
    "Select Profiles", profiles, default=profiles[:min(5, len(profiles))]
)
chart_type = st.sidebar.selectbox("Chart Type", chart_types)
custom_title = st.sidebar.text_input("Chart Title", value=selected_question)

if not selected_profiles:
    st.warning("Select at least one profile to see data.")
    st.stop()

# ------------------- GET QUESTION DATA (CACHED) -------------------
@st.cache_data(show_spinner=False)
def get_question_data(data, question):
    subset = data[data["Question"] == question].iloc[1:].copy()
    subset.reset_index(drop=True, inplace=True)
    return subset

subset = get_question_data(data, selected_question)
subset = subset[["Answer"] + selected_profiles].copy()

# Melt + normalize percentages
melted = subset.melt(id_vars="Answer", var_name="Profile", value_name="Value")
melted["Value"] = pd.to_numeric(melted["Value"], errors="coerce").fillna(0)
profile_totals = melted.groupby("Profile")["Value"].transform("sum").replace(0, 1)
melted["Percent"] = (melted["Value"] / profile_totals) * 100
melted["Label"] = melted["Percent"].round(0).astype(int).astype(str) + "%"

# ------------------- FILTER ANSWERS -------------------
all_answers = sorted(melted["Answer"].dropna().unique())
visible_answers = st.sidebar.multiselect(
    "Show Answer Choices", all_answers, default=all_answers
)
filtered = melted[melted["Answer"].isin(visible_answers)]
if filtered.empty:
    st.warning("No answers selected.")
    st.stop()

# ------------------- COLOR CUSTOMIZATION -------------------
st.sidebar.markdown("---")
st.sidebar.subheader("🎨 Profile Colors")

colors = []
for i, profile in enumerate(selected_profiles):
    default_color = st.session_state["profile_colors"].get(profile, default_palette[i % len(default_palette)])
    chosen_color = st.sidebar.color_picker(f"Color for {profile}", value=default_color)
    hex_input = st.sidebar.text_input(f"Custom hex for {profile}", value=chosen_color)
    final_color = hex_input.strip() if hex_input.startswith("#") and len(hex_input) == 7 else chosen_color
    st.session_state["profile_colors"][profile] = final_color
    colors.append(final_color)

# ------------------- CHART BUILDER -------------------
def build_chart(df, chart_type, colors, title):
    fig = None
    if chart_type == "Column":
        fig = px.bar(df, x="Answer", y="Percent", color="Profile",
                     barmode="group", text="Label", title=title,
                     color_discrete_sequence=colors)
    elif chart_type == "Bar":
        fig = px.bar(df, y="Answer", x="Percent", color="Profile",
                     orientation="h", barmode="group", text="Label", title=title,
                     color_discrete_sequence=colors)
    elif chart_type == "Stacked Column":
        fig = px.bar(df, x="Answer", y="Percent", color="Profile",
                     barmode="stack", text="Label", title=title,
                     color_discrete_sequence=colors)
    elif chart_type == "Stacked Bar":
        fig = px.bar(df, y="Answer", x="Percent", color="Profile",
                     orientation="h", barmode="stack", text="Label", title=title,
                     color_discrete_sequence=colors)
    elif chart_type == "Donut":
        fig = px.pie(df, names="Answer", values="Percent", hole=0.4,
                     title=f"{title} – {', '.join(selected_profiles)}",
                     color_discrete_sequence=colors)
        fig.update_traces(textinfo="percent+label")

    if fig:
        fig.update_traces(textfont_size=12, textposition="auto")
        fig.update_layout(
            showlegend=True,
            height=550,
            uniformtext_minsize=10,
            uniformtext_mode="hide",
            yaxis_title="Percent",
            xaxis_title="Answer Choices",
        )
    return fig

# ------------------- DRAW CHART -------------------
fig = build_chart(filtered, chart_type, colors, custom_title)
st.plotly_chart(fig, use_container_width=True)

# ------------------- DATA TABLE -------------------
st.subheader("Comparison by Answer Choice")
clustered_table = (
    filtered.pivot_table(index="Answer", columns="Profile", values="Percent", aggfunc="mean")
    .round(1)
    .sort_index()
)
st.dataframe(clustered_table.style.format("{:.0f}%"))
