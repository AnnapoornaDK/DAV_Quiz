
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import re
from pathlib import Path

# ---------------- PAGE CONFIGURATION ----------------
st.set_page_config(
    page_title="Return to Sender | Analytics",
    page_icon="📦",
    layout="wide"
)

# ---------------- CUSTOM DESIGN ----------------
st.markdown("""
<style>
.stApp {
    background: linear-gradient(135deg, #0b1020, #17142d);
    color: white;
}
[data-testid="stSidebar"] {
    background-color: #11172b;
}
h1, h2, h3, p, label {
    color: white !important;
}
div[data-testid="stMetric"] {
    background: #242443;
    border: 1px solid #494477;
    padding: 18px;
    border-radius: 14px;
}
div[data-testid="stMetricValue"] {
    color: #c4b5fd;
}
div[data-testid="stMetricLabel"] {
    color: #e2e8f0;
}
</style>
""", unsafe_allow_html=True)

# ---------------- TITLE ----------------
st.title("📦 RETURN TO SENDER")
st.subheader("E-Commerce Product Return Analysis Dashboard")
st.caption("Explore order returns, product categories, discounts and delivery patterns.")
st.divider()

# ---------------- DATA LOADING ----------------
@st.cache_data
def load_data(file):
    return pd.read_excel(file, sheet_name="Data")

uploaded_file = st.sidebar.file_uploader(
    "Upload Return Dataset",
    type=["xlsx"]
)

default_file = Path(__file__).parent / "09_Return_to_Sender.xlsx"

if uploaded_file is not None:
    raw_df = load_data(uploaded_file)
elif default_file.exists():
    raw_df = load_data(default_file)
else:
    st.warning("Please upload 09_Return_to_Sender.xlsx using the sidebar.")
    st.stop()

# ---------------- DATA CLEANING ----------------
df = raw_df.copy()
raw_rows = len(df)

df.columns = df.columns.str.strip()

df["Order No"] = df["Order No"].astype(str).str.strip()
df.loc[df["Order No"].isin(["", "nan", "None"]), "Order No"] = np.nan

# Standardize categories
df["Category"] = df["Category"].astype(str).str.strip().str.lower()

category_mapping = {
    "fashion": "Fashion",
    "apparel": "Fashion",
    "beauty": "Beauty",
    "beauty&care": "Beauty",
    "electronics": "Electronics",
    "electronic": "Electronics",
    "elec.": "Electronics",
    "home": "Home",
    "home & kitchen": "Home",
    "grocery": "Grocery",
    "groceries": "Grocery"
}

df["Category"] = df["Category"].map(category_mapping)

# Clean MRP
df["MRP"] = (
    df["MRP"].astype(str)
    .str.replace("₹", "", regex=False)
    .str.replace(",", "", regex=False)
    .str.strip()
)
df["MRP"] = pd.to_numeric(df["MRP"], errors="coerce")

# Clean discount
def clean_discount(value):
    if pd.isna(value):
        return np.nan
    value = str(value).strip().replace("%", "")
    try:
        number = float(value)
        if 0 <= number <= 1:
            number = number * 100
        return number
    except ValueError:
        return np.nan

df["Disc"] = df["Disc"].apply(clean_discount)

# Clean delivery duration
def clean_delivery(value):
    if pd.isna(value):
        return np.nan
    value = str(value).strip().lower()
    if "pending" in value:
        return np.nan
    match = re.search(r"\d+(\.\d+)?", value)
    return float(match.group()) if match else np.nan

df["Delivery"] = df["Delivery"].apply(clean_delivery)

# Standardize return status
def clean_return(value):
    if pd.isna(value):
        return np.nan
    value = str(value).strip().lower()
    if value in ["yes", "y", "1"]:
        return "Yes"
    if value in ["no", "n", "0"]:
        return "No"
    return np.nan

df["Returned?"] = df["Returned?"].apply(clean_return)

# Remove duplicate orders
df = df.drop_duplicates(subset=["Order No"], keep="first")

# Remove rows missing essential fields
df = df.dropna(
    subset=["Order No", "Category", "MRP", "Disc", "Returned?"]
)

df = df.reset_index(drop=True)

# ---------------- SIDEBAR FILTERS ----------------
st.sidebar.divider()
st.sidebar.header("🔎 Dashboard Filters")

categories = sorted(df["Category"].dropna().unique())

selected_categories = st.sidebar.multiselect(
    "Select Categories",
    categories,
    default=categories
)

selected_status = st.sidebar.multiselect(
    "Return Status",
    ["Yes", "No"],
    default=["Yes", "No"]
)

filtered_df = df[
    df["Category"].isin(selected_categories)
    & df["Returned?"].isin(selected_status)
].copy()

if filtered_df.empty:
    st.warning("No records match the selected filters.")
    st.stop()

# ---------------- KPI METRICS ----------------
total_orders = len(filtered_df)
returned_orders = (filtered_df["Returned?"] == "Yes").sum()
not_returned = (filtered_df["Returned?"] == "No").sum()
return_rate = returned_orders / total_orders * 100

st.markdown("### 📊 Key Performance Indicators")

c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Orders", f"{total_orders:,}")
c2.metric("Returned Orders", f"{returned_orders:,}")
c3.metric("Non-Returned Orders", f"{not_returned:,}")
c4.metric("Return Rate", f"{return_rate:.2f}%")

st.divider()

# ---------------- CATEGORY RETURN RATE ----------------
st.subheader("1. Category-wise Return Rate")

category_data = (
    filtered_df.groupby("Category")["Returned?"]
    .apply(lambda x: (x == "Yes").mean() * 100)
    .reset_index(name="Return Rate")
)

fig1 = px.bar(
    category_data,
    x="Category",
    y="Return Rate",
    color="Category",
    text_auto=".2f",
    title="Return Rate by Product Category",
    color_discrete_sequence=px.colors.qualitative.Bold
)
fig1.update_layout(template="plotly_dark", yaxis_title="Return Rate (%)")
st.plotly_chart(fig1, use_container_width=True)

# ---------------- RETURN DISTRIBUTION ----------------
st.subheader("2. Return Status Distribution")

status_data = filtered_df["Returned?"].value_counts().reset_index()
status_data.columns = ["Status", "Count"]

fig2 = px.pie(
    status_data,
    names="Status",
    values="Count",
    hole=0.5,
    title="Returned vs Non-Returned Orders",
    color="Status",
    color_discrete_map={"Yes": "#a78bfa", "No": "#38bdf8"}
)
fig2.update_layout(template="plotly_dark")
st.plotly_chart(fig2, use_container_width=True)

# ---------------- CATEGORY-WISE COUNT ----------------
st.subheader("3. Category-wise Order Status")

stacked_data = (
    filtered_df.groupby(["Category", "Returned?"])
    .size()
    .reset_index(name="Orders")
)

fig3 = px.bar(
    stacked_data,
    x="Category",
    y="Orders",
    color="Returned?",
    barmode="stack",
    text="Orders",
    title="Returned and Non-Returned Orders by Category",
    color_discrete_map={"Yes": "#a78bfa", "No": "#38bdf8"}
)
fig3.update_layout(template="plotly_dark")
st.plotly_chart(fig3, use_container_width=True)

# ---------------- DISCOUNT ANALYSIS ----------------
st.subheader("4. Discount Analysis")

discount_data = (
    filtered_df.groupby("Returned?")["Disc"]
    .mean()
    .reset_index(name="Average Discount")
)

fig4 = px.bar(
    discount_data,
    x="Returned?",
    y="Average Discount",
    color="Returned?",
    text_auto=".2f",
    title="Average Discount by Return Status",
    color_discrete_map={"Yes": "#a78bfa", "No": "#38bdf8"}
)
fig4.update_layout(template="plotly_dark", yaxis_title="Average Discount (%)")
st.plotly_chart(fig4, use_container_width=True)

# ---------------- DELIVERY ANALYSIS ----------------
st.subheader("5. Delivery Duration Analysis")

delivery_data = (
    filtered_df.dropna(subset=["Delivery"])
    .groupby("Returned?")["Delivery"]
    .mean()
    .reset_index(name="Average Delivery")
)

fig5 = px.bar(
    delivery_data,
    x="Returned?",
    y="Average Delivery",
    color="Returned?",
    text_auto=".2f",
    title="Average Delivery Days by Return Status",
    color_discrete_map={"Yes": "#a78bfa", "No": "#38bdf8"}
)
fig5.update_layout(template="plotly_dark", yaxis_title="Average Delivery (Days)")
st.plotly_chart(fig5, use_container_width=True)

# ---------------- CORRELATION ANALYSIS ----------------
st.subheader("6. Correlation Heatmap")

correlation_df = filtered_df[
    ["MRP", "Disc", "Delivery", "Returned?"]
].copy()

correlation_df["Returned_Binary"] = (
    correlation_df["Returned?"].map({"Yes": 1, "No": 0})
)

correlation = correlation_df[
    ["MRP", "Disc", "Delivery", "Returned_Binary"]
].corr()

fig6 = px.imshow(
    correlation,
    text_auto=".2f",
    aspect="auto",
    color_continuous_scale="Purples",
    title="Correlation Between Numerical Variables"
)
fig6.update_layout(template="plotly_dark")
st.plotly_chart(fig6, use_container_width=True)

# ---------------- DATA TABLE ----------------
st.divider()
st.subheader("📋 Cleaned Dataset")

st.dataframe(filtered_df, use_container_width=True)

csv = filtered_df.to_csv(index=False).encode("utf-8")

st.download_button(
    label="⬇️ Download Cleaned Dataset",
    data=csv,
    file_name="cleaned_return_data.csv",
    mime="text/csv"
)

# ---------------- CLEANING SUMMARY ----------------
st.divider()
st.subheader("🧹 Data Cleaning Summary")

m1, m2, m3 = st.columns(3)
m1.metric("Original Rows", f"{raw_rows:,}")
m2.metric("Cleaned Rows", f"{len(df):,}")
m3.metric("Rows Removed", f"{raw_rows - len(df):,}")

st.caption(
    "Note: This dashboard shows patterns and associations in the dataset. "
    "Correlation does not prove that discounts or delivery duration cause returns."
)

st.success("Dashboard loaded successfully!")
