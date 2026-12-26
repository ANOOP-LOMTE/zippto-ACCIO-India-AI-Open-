
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------
st.set_page_config(
    page_title="Zippto | Night Owl Intelligence",
    page_icon="🌙",
    layout="wide"
)

# --------------------------------------------------
# BRIGHT VISUAL THEME
# --------------------------------------------------
st.markdown("""
<style>
.stApp {
    background: linear-gradient(135deg, #f4f8ff 0%, #fdf4ff 50%, #effcff 100%);
}
.block-container {
    padding-top: 1.5rem;
    max-width: 1450px;
}
h1, h2, h3 {
    color: #20234b;
}
.metric-card {
    background: white;
    padding: 19px;
    border-radius: 18px;
    border: 1px solid #e5e7ff;
    box-shadow: 0 5px 18px rgba(70, 70, 150, 0.08);
}
.hero {
    background: linear-gradient(110deg, #4338ca, #7c3aed, #ec4899);
    color: white;
    padding: 30px;
    border-radius: 22px;
    margin-bottom: 22px;
}
.hero h1, .hero p {
    color: white !important;
}
.insight {
    background: white;
    border-left: 5px solid #7c3aed;
    padding: 15px 18px;
    border-radius: 12px;
    margin: 8px 0;
}
div[data-testid="stMetric"] {
    background: white;
    padding: 15px;
    border-radius: 15px;
    border: 1px solid #e5e7ff;
}
</style>
""", unsafe_allow_html=True)

# --------------------------------------------------
# DATA LOADING AND CLEANING
# --------------------------------------------------
DATA_URL = (
    "https://raw.githubusercontent.com/"
    "ANOOP-LOMTE/zippto-ACCIO-India-AI-Open-/"
    "main/orders.csv"
)

@st.cache_data
def load_data():
    df = pd.read_csv(DATA_URL, dtype=str)

    required = [
        "order_id", "source_system", "created_at",
        "city", "status", "is_test", "gmv"
    ]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")

    # Remove test orders
    df["is_test"] = df["is_test"].fillna("false").str.lower()
    df = df[df["is_test"] != "true"].copy()

    # Standardise city names
    city_map = {
        "blr": "Bengaluru",
        "bangalore": "Bengaluru",
        "bengaluru": "Bengaluru",
        "bombay": "Mumbai",
        "mumbai": "Mumbai",
        "gurgaon": "Gurugram",
        "gurugram": "Gurugram",
        "hyd": "Hyderabad",
        "hyderabad": "Hyderabad"
    }
    df["city"] = (
        df["city"].str.strip().str.lower().map(city_map)
    )

    # Convert app timestamps as IST and legacy timestamps from UTC to IST
    app_mask = df["source_system"].eq("app")
    legacy_mask = df["source_system"].eq("legacy_pos")

    app_dates = pd.to_datetime(
        df["created_at"].where(app_mask),
        errors="coerce"
    )

    legacy_dates = pd.to_datetime(
        df["created_at"].where(legacy_mask),
        utc=True,
        errors="coerce"
    ).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)

    df["created_at_ist"] = app_dates.fillna(legacy_dates)

    # Prefer app source when duplicate order IDs exist
    df["priority"] = (df["source_system"] != "app").astype(int)
    df = (
        df.sort_values("priority")
        .drop_duplicates("order_id", keep="first")
        .copy()
    )

    # Delivered orders only
    df = df[df["status"].str.upper() == "DELIVERED"].copy()

    # Numeric columns
    numeric_cols = [
        "gmv", "discount", "delivery_fee",
        "promised_minutes", "delivered_minutes"
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(
        subset=["created_at_ist", "city", "gmv"]
    )

    # Launch period
    df = df[
        df["created_at_ist"] >= pd.Timestamp("2026-09-28")
    ].copy()

    df["hour"] = df["created_at_ist"].dt.hour
    df["hour_band"] = np.where(
        (df["hour"] >= 0) & (df["hour"] < 4),
        "Night", "Day"
    )
    df["weekday"] = df["created_at_ist"].dt.day_name()
    df["week"] = (
        df["created_at_ist"]
        .dt.to_period("W")
        .astype(str)
    )

    if {"promised_minutes", "delivered_minutes"}.issubset(df.columns):
        df["on_time"] = (
            df["delivered_minutes"] <= df["promised_minutes"]
        )

    return df


# --------------------------------------------------
# LOAD APP
# --------------------------------------------------
st.markdown("""
<div class="hero">
    <h1>🌙 ZIPPTO NIGHT OWL</h1>
    <p>EXECUTIVE ANALYTICS & INTELLIGENCE COMMAND CENTER</p>
    <p>Discover demand. Understand profitability. Make smarter decisions.</p>
</div>
""", unsafe_allow_html=True)

try:
    with st.spinner("Loading and preparing the Zippto dataset..."):
        df = load_data()

except Exception as e:
    st.error("Could not load the dataset. Please check the GitHub CSV file.")
    st.exception(e)
    st.stop()

# --------------------------------------------------
# SIDEBAR FILTERS
# --------------------------------------------------
st.sidebar.title("🎛️ Dashboard Controls")
st.sidebar.caption("Explore the business from different angles.")

city_options = ["All Cities"] + sorted(df["city"].unique().tolist())
band_options = ["All", "Day", "Night"]
week_options = ["All Weeks"] + sorted(df["week"].unique().tolist())

selected_city = st.sidebar.selectbox("📍 Select City", city_options)
selected_band = st.sidebar.selectbox("🕒 Select Hour Band", band_options)
selected_week = st.sidebar.selectbox("📅 Select Week", week_options)

filtered = df.copy()

if selected_city != "All Cities":
    filtered = filtered[filtered["city"] == selected_city]

if selected_band != "All":
    filtered = filtered[filtered["hour_band"] == selected_band]

if selected_week != "All Weeks":
    filtered = filtered[filtered["week"] == selected_week]

st.sidebar.divider()
st.sidebar.info(
    "Night = 00:00–03:59 IST. "
    "Launch period starts 28 September 2026."
)

# --------------------------------------------------
# EXECUTIVE KPI CARDS
# --------------------------------------------------
st.subheader("✨ Executive Overview")

total_orders = len(filtered)
total_gmv = filtered["gmv"].sum()
aov = filtered["gmv"].mean() if total_orders else 0

if "on_time" in filtered.columns:
    on_time_pct = filtered["on_time"].mean() * 100
else:
    on_time_pct = 0

night_orders = len(filtered[filtered["hour_band"] == "Night"])
night_share = (
    night_orders / total_orders * 100 if total_orders else 0
)

k1, k2, k3, k4, k5 = st.columns(5)

k1.metric("📦 Delivered Orders", f"{total_orders:,}")
k2.metric("💰 Gross GMV", f"₹{total_gmv/100000:.2f} L")
k3.metric("🛒 Average Order Value", f"₹{aov:,.2f}")
k4.metric("🚴 On-time Delivery", f"{on_time_pct:.1f}%")
k5.metric("🌙 Night Order Share", f"{night_share:.1f}%")

st.caption(
    "KPI cards respond to the city, hour-band and week filters."
)

st.divider()

# --------------------------------------------------
# 3D CITY PERFORMANCE
# --------------------------------------------------
st.subheader("🌈 3D City Performance Explorer")
st.caption("Rotate, zoom and hover over the chart to explore order volumes.")

city_band = (
    filtered.groupby(["city", "hour_band"])
    .size()
    .reset_index(name="orders")
)

fig3d = px.scatter_3d(
    city_band,
    x="city",
    y="hour_band",
    z="orders",
    color="hour_band",
    size="orders",
    color_discrete_map={
        "Day": "#16B8E0",
        "Night": "#E879F9"
    },
    title="Order Distribution Across Cities",
    template="plotly_white"
)
fig3d.update_layout(
    height=550,
    paper_bgcolor="rgba(0,0,0,0)",
    scene=dict(
        xaxis_title="City",
        yaxis_title="Hour Band",
        zaxis_title="Delivered Orders",
        bgcolor="rgba(240,245,255,0.7)"
    ),
    margin=dict(l=0, r=0, b=0, t=50)
)
st.plotly_chart(fig3d, use_container_width=True)

# --------------------------------------------------
# DEMAND HEATMAP
# --------------------------------------------------
st.divider()
st.subheader("🔥 Demand Discovery Heatmap")
st.caption("Which hours and days attract the most orders?")

heat = (
    filtered.pivot_table(
        index="weekday",
        columns="hour",
        values="order_id",
        aggfunc="count",
        fill_value=0
    )
)

weekday_order = [
    "Monday", "Tuesday", "Wednesday",
    "Thursday", "Friday", "Saturday", "Sunday"
]
heat = heat.reindex(
    [d for d in weekday_order if d in heat.index]
)

fig_heat = px.imshow(
    heat,
    color_continuous_scale="Turbo",
    aspect="auto",
    labels=dict(x="Hour of Day", y="Day of Week", color="Orders"),
    title="Order Activity by Weekday and Hour"
)
fig_heat.update_layout(
    height=420,
    paper_bgcolor="rgba(0,0,0,0)"
)
st.plotly_chart(fig_heat, use_container_width=True)

# --------------------------------------------------
# CITY AND HOUR COMPARISON
# --------------------------------------------------
st.divider()
st.subheader("📊 Day vs Night Performance")

left, right = st.columns(2)

with left:
    city_chart = (
        filtered.groupby(["city", "hour_band"])
        .size().reset_index(name="orders")
    )
    fig_city = px.bar(
        city_chart,
        x="city",
        y="orders",
        color="hour_band",
        barmode="group",
        color_discrete_map={
            "Day": "#22B8CF",
            "Night": "#C084FC"
        },
        title="Delivered Orders by City",
        template="plotly_white"
    )
    st.plotly_chart(fig_city, use_container_width=True)

with right:
    aov_chart = (
        filtered.groupby(["city", "hour_band"])["gmv"]
        .mean().reset_index(name="AOV")
    )
    fig_aov = px.bar(
        aov_chart,
        x="city",
        y="AOV",
        color="hour_band",
        barmode="group",
        color_discrete_map={
            "Day": "#F59E0B",
            "Night": "#EC4899"
        },
        title="Average Order Value by City",
        template="plotly_white"
    )
    st.plotly_chart(fig_aov, use_container_width=True)

# --------------------------------------------------
# VALIDATED UNIT ECONOMICS
# --------------------------------------------------
st.divider()
st.subheader("💸 Profitability Command Center")
st.caption(
    "Validated contribution per order from the full unit-economics analysis. "
    "These figures include refund impact and allocated fixed night-store costs."
)

margin = pd.DataFrame({
    "City": [
        "Bengaluru", "Gurugram", "Hyderabad", "Mumbai"
    ],
    "Day": [94.67, 95.35, 94.91, 94.83],
    "Night": [-5.61, -55.24, -56.49, -13.36]
})

margin_long = margin.melt(
    id_vars="City",
    var_name="Hour Band",
    value_name="Contribution per Order"
)

fig_margin = px.bar(
    margin_long,
    x="City",
    y="Contribution per Order",
    color="Hour Band",
    barmode="group",
    color_discrete_map={
        "Day": "#10B981",
        "Night": "#F43F5E"
    },
    title="Contribution Margin per Order (₹)",
    template="plotly_white"
)
fig_margin.add_hline(y=0, line_dash="dash", line_color="#444")
st.plotly_chart(fig_margin, use_container_width=True)

st.dataframe(
    margin.set_index("City").style.format("₹{:.2f}"),
    use_container_width=True
)

st.warning(
    "Key finding: Night contribution is negative in all four cities. "
    "Hyderabad has the weakest night contribution at -₹56.49 per order."
)

# --------------------------------------------------
# EXPERIMENT INSIGHTS
# --------------------------------------------------
st.divider()
st.subheader("🧪 Free Delivery Experiment")

exp1, exp2, exp3 = st.columns(3)
exp1.metric("Control Orders / User", "0.6501")
exp2.metric("Free Delivery Orders / User", "0.7467")
exp3.metric("Night Order Lift", "+14.85%")

exp4, exp5, exp6 = st.columns(3)
exp4.metric("Control Contribution / User", "₹38.44")
exp5.metric("Free Delivery Contribution / User", "₹25.71")
exp6.metric("Contribution Difference", "-₹12.73")

st.markdown("""
<div class="insight">
<strong>Experiment interpretation:</strong>
Free delivery increased night-order frequency, but reduced
refund-adjusted variable contribution per assigned user by approximately
33.12%. The demand lift did not compensate for the lost delivery-fee revenue
and additional variable costs.
</div>
""", unsafe_allow_html=True)

st.caption(
    "Experiment results are precomputed from the validated user-level analysis. "
    "Fixed night-store costs are not allocated to experiment groups."
)

# --------------------------------------------------
# CUSTOMER LOYALTY
# --------------------------------------------------
st.divider()
st.subheader("💜 Customer Loyalty Intelligence")

loyalty1, loyalty2 = st.columns(2)

with loyalty1:
    st.metric("Night Repeat Customer Rate", "85.72%")
    st.caption(
        "7,687 of 8,968 customers with at least one night order "
        "placed two or more night orders."
    )

with loyalty2:
    st.metric("Night Average Order Value", "₹475.08")
    st.caption("Day average order value: ₹575.30")

# --------------------------------------------------
# WHAT-IF SIMULATOR
# --------------------------------------------------
st.divider()
st.subheader("🧠 Night Delivery What-If Simulator")
st.caption(
    "Explore a hypothetical delivery-fee recovery scenario. "
    "This is not a forecast or a measured causal effect."
)

fee = st.slider(
    "Hypothetical delivery fee recovered per retained order (₹)",
    min_value=0,
    max_value=50,
    value=25,
    step=5
)

retention = st.slider(
    "Assumed share of current night orders retained",
    min_value=50,
    max_value=100,
    value=90,
    step=5
)

base_night_orders = 29343
retained_orders = int(base_night_orders * retention / 100)
lost_orders = base_night_orders - retained_orders

gross_fee_recovery = retained_orders * fee

sim1, sim2, sim3 = st.columns(3)
sim1.metric("Retained Orders", f"{retained_orders:,}")
sim2.metric("Orders Lost in Scenario", f"{lost_orders:,}")
sim3.metric("Illustrative Fee Recovery", f"₹{gross_fee_recovery:,.0f}")

st.info(
    "Interpretation: This estimates gross delivery-fee recovery on retained "
    "orders only. It does not calculate net profit, customer churn effects, "
    "or changes in rider and store costs."
)

# --------------------------------------------------
# WEEKLY TREND
# --------------------------------------------------
st.divider()
st.subheader("📈 Weekly Demand Trend")

weekly = (
    filtered.groupby(["week", "hour_band"])
    .size().reset_index(name="orders")
)

if not weekly.empty:
    fig_week = px.line(
        weekly,
        x="week",
        y="orders",
        color="hour_band",
        markers=True,
        color_discrete_map={
            "Day": "#0891B2",
            "Night": "#DB2777"
        },
        title="Weekly Day vs Night Delivered Orders",
        template="plotly_white"
    )
    fig_week.update_layout(
        xaxis_title="Week",
        yaxis_title="Delivered Orders",
        height=420
    )
    st.plotly_chart(fig_week, use_container_width=True)

# --------------------------------------------------
# AUTOMATED BUSINESS INSIGHTS
# --------------------------------------------------
st.divider()
st.subheader("✨ Automated Business Insights")

st.markdown("""
<div class="insight">
<strong>1. Profitability alert:</strong>
All four cities have negative night contribution per order.
</div>
<div class="insight">
<strong>2. City priority:</strong>
Bengaluru and Mumbai have smaller night losses than Gurugram and Hyderabad.
</div>
<div class="insight">
<strong>3. Experiment lesson:</strong>
Free delivery improved night-order frequency but weakened contribution per user.
</div>
<div class="insight">
<strong>4. Customer opportunity:</strong>
The high night repeat rate suggests an opportunity to retain loyal customers
with more targeted promotions instead of blanket discounts.
</div>
""", unsafe_allow_html=True)

# --------------------------------------------------
# DATA EXPLORER
# --------------------------------------------------
st.divider()
st.subheader("🔎 Explore the Underlying Orders")

columns_to_show = [
    c for c in [
        "order_id", "customer_id", "city",
        "created_at_ist", "hour_band", "gmv",
        "discount", "delivery_fee", "on_time"
    ] if c in filtered.columns
]

st.dataframe(
    filtered[columns_to_show].head(1000),
    use_container_width=True,
    hide_index=True
)

csv = filtered[columns_to_show].to_csv(index=False).encode("utf-8")

st.download_button(
    "⬇️ Download filtered order data",
    data=csv,
    file_name="zippto_filtered_orders.csv",
    mime="text/csv"
)

st.markdown("---")
st.caption(
    "ZIPPTO NIGHT OWL | Executive Analytics Project | "
    "Built with Python, Streamlit, Pandas and Plotly"
)
