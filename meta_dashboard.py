import streamlit as st
import requests
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime

st.set_page_config(page_title="Meta KPI Dashboard", page_icon="📊", layout="wide")

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700&family=Space+Mono:wght@400;700&display=swap');
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
    .block-container { padding: 2rem 3rem; }
    .kpi-card {
        background: linear-gradient(135deg, #12121e 0%, #1a1a2e 100%);
        border: 1px solid #2a2a4a;
        border-radius: 12px;
        padding: 1.4rem 1.6rem;
        margin-bottom: 1rem;
    }
    .kpi-label {
        font-family: 'Space Mono', monospace;
        font-size: 0.65rem;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        color: #6b7db3;
        margin-bottom: 0.3rem;
    }
    .kpi-value { font-size: 2rem; font-weight: 700; color: #e8eaf6; line-height: 1; }
    .kpi-delta-pos { font-family: 'Space Mono', monospace; font-size: 0.75rem; color: #4ade80; margin-top: 0.3rem; }
    .kpi-delta-neg { font-family: 'Space Mono', monospace; font-size: 0.75rem; color: #f87171; margin-top: 0.3rem; }
    .section-title {
        font-family: 'Space Mono', monospace;
        font-size: 0.7rem;
        letter-spacing: 0.15em;
        text-transform: uppercase;
        color: #4f5b8a;
        margin: 2rem 0 1rem 0;
        border-bottom: 1px solid #1e2040;
        padding-bottom: 0.5rem;
    }
    .header-title { font-size: 2.2rem; font-weight: 700; color: #e8eaf6; letter-spacing: -0.02em; }
    .header-sub { font-family: 'Space Mono', monospace; font-size: 0.7rem; color: #4f5b8a; letter-spacing: 0.1em; }
    .note-box {
        background: #12121e;
        border-left: 3px solid #3730a3;
        border-radius: 0 8px 8px 0;
        padding: 0.8rem 1rem;
        font-size: 0.8rem;
        color: #6b7db3;
        margin-top: 1rem;
    }
    .success-box {
        background: #0f1a0f;
        border: 1px solid #1a3a1a;
        border-radius: 8px;
        padding: 1rem 1.2rem;
        font-size: 0.8rem;
        color: #4ade80;
        margin-bottom: 1.5rem;
        font-family: 'Space Mono', monospace;
    }
    .error-box {
        background: #1a0f0f;
        border: 1px solid #3a1a1a;
        border-radius: 8px;
        padding: 1rem 1.2rem;
        font-size: 0.8rem;
        color: #f87171;
        margin-bottom: 1.5rem;
    }
</style>
""", unsafe_allow_html=True)


# base config
CIK_META     = "0001326801"
SEC_HEADERS  = {"User-Agent": "Jose Research jose@gmail.com"}  # update to your email
BASE_URL     = "https://data.sec.gov"
PRIMARY      = "#6366f1"
POSITIVE     = "#4ade80"
NEGATIVE     = "#f87171"
GRID         = "#1e2040"

LAYOUT_BASE = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Inter", color="#94a3b8", size=12),
    xaxis=dict(gridcolor=GRID, linecolor=GRID, tickfont=dict(size=11)),
    yaxis=dict(gridcolor=GRID, linecolor=GRID, tickfont=dict(size=11)),
    margin=dict(l=10, r=10, t=40, b=10),
    hoverlabel=dict(bgcolor="#1a1a2e", bordercolor="#3730a3", font_size=12),
)


# --- SEC EDGAR functions ---

@st.cache_data(ttl=86400, show_spinner=False)
def fetch_company_facts(cik: str) -> dict:
    url = f"{BASE_URL}/api/xbrl/companyfacts/CIK{cik}.json"
    r = requests.get(url, headers=SEC_HEADERS, timeout=30)
    r.raise_for_status()
    return r.json()


def extract_annual_concept(facts: dict, concept: str, unit: str = "USD") -> pd.Series:
    try:
        data = facts["facts"]["us-gaap"][concept]["units"][unit]
    except KeyError:
        return pd.Series(dtype=float)

    df = pd.DataFrame(data)
    df = df[df["form"] == "10-K"].copy()
    df["end"] = pd.to_datetime(df["end"])
    df["year"] = df["end"].dt.year

    # keep the most recently filed value when there are duplicates for the same year
    df = df.sort_values("filed").drop_duplicates(subset="year", keep="last")
    df = df.sort_values("year")

    return df.set_index("year")["val"]


def extract_first_available(facts: dict, concepts: list, unit: str = "USD") -> pd.Series:
    # different companies use slightly different XBRL concept names,
    # so we try a list of alternatives until we find one with data
    for concept in concepts:
        series = extract_annual_concept(facts, concept, unit)
        if not series.empty:
            return series
    return pd.Series(dtype=float)


def build_dataframe(facts: dict) -> pd.DataFrame:
    revenue = extract_first_available(facts, [
        "SalesRevenueNet",
        "SalesRevenueGoodsNet",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
        "Revenues",
        "Revenue",
    ])

    op_income = extract_first_available(facts, [
        "OperatingIncomeLoss",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
    ])

    capex = extract_first_available(facts, [
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "PaymentsForCapitalImprovements",
        "CapitalExpendituresIncurredButNotYetPaid",
        "PaymentsToAcquireProductiveAssets",
    ])

    cfo = extract_first_available(facts, [
        "NetCashProvidedByUsedInOperatingActivities",
        "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
    ])

    df = pd.DataFrame({
        "revenue":    revenue,
        "op_income":  op_income,
        "capex":      capex,
        "cfo":        cfo,
    })

    for col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce") / 1e9

    df["capex"] = df["capex"].abs()
    df["fcf"]   = df["cfo"] - df["capex"]

    df["revenue_growth"]  = df["revenue"].pct_change() * 100
    df["op_margin"]       = (df["op_income"] / df["revenue"]) * 100
    df["capex_pct"]       = (df["capex"] / df["revenue"]) * 100

    df = df[df.index >= 2020]
    return df.reset_index().rename(columns={"index": "year"})


# DAU, MAU and ARPU are not available in structured format on SEC EDGAR.
# Source: Meta quarterly earnings press releases — update 4x per year
USER_DATA = {
    2020: {"dau": 1.84, "mau": 2.80, "arpu": 32.03},
    2021: {"dau": 1.93, "mau": 2.91, "arpu": 41.53},
    2022: {"dau": 1.98, "mau": 2.96, "arpu": 40.07},
    2023: {"dau": 2.11, "mau": 3.07, "arpu": 44.71},
    2024: {"dau": 2.29, "mau": 3.27, "arpu": 51.98},
    2025: {"dau": 2.40, "mau": 3.43, "arpu": 55.20},
}


def enrich_user_metrics(df: pd.DataFrame) -> pd.DataFrame:
    df["dau"]       = df["year"].map(lambda y: USER_DATA.get(y, {}).get("dau"))
    df["mau"]       = df["year"].map(lambda y: USER_DATA.get(y, {}).get("mau"))
    df["arpu"]      = df["year"].map(lambda y: USER_DATA.get(y, {}).get("arpu"))
    df["dau_mau"]   = (df["dau"] / df["mau"]) * 100
    return df


# EPS, shares, D&A and equity come from annual 10-K filings — update once per year
VALUATION_DATA = {
    2020: {"eps": 10.09, "shares": 2847, "net_income": 29.15, "da": 6.84,  "equity": 128.29, "avg_price": 273.0},
    2021: {"eps": 13.77, "shares": 2825, "net_income": 39.37, "da": 7.90,  "equity": 124.88, "avg_price": 331.0},
    2022: {"eps": 8.59,  "shares": 2687, "net_income": 23.20, "da": 8.69,  "equity": 125.81, "avg_price": 178.0},
    2023: {"eps": 14.87, "shares": 2574, "net_income": 39.10, "da": 11.07, "equity": 153.17, "avg_price": 296.0},
    2024: {"eps": 23.86, "shares": 2530, "net_income": 62.36, "da": 13.97, "equity": 182.64, "avg_price": 550.0},
    2025: {"eps": 28.50, "shares": 2490, "net_income": 72.00, "da": 18.50, "equity": 210.00, "avg_price": 620.0},
}


# --- UI helpers ---

def delta_html(current, previous, fmt=".1f", suffix="", inverse=False):
    if previous is None or pd.isna(previous) or previous == 0:
        return ""
    diff = current - previous
    positive = (diff > 0) if not inverse else (diff < 0)
    arrow = "▲" if diff > 0 else "▼"
    css = "kpi-delta-pos" if positive else "kpi-delta-neg"
    return f'<div class="{css}">{arrow} {abs(diff):{fmt}}{suffix}</div>'


def kpi_card(col, label, value, delta=""):
    with col:
        st.markdown(f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {delta}
        </div>""", unsafe_allow_html=True)


def valuation_card(col, label, value, interpretation, color):
    with col:
        st.markdown(f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value" style="font-size:1.6rem">{value}</div>
            <div style="font-size:0.7rem; color:{color}; margin-top:0.3rem; font-family:'Space Mono',monospace">
                {interpretation}
            </div>
        </div>""", unsafe_allow_html=True)


@st.cache_data(ttl=300, show_spinner=False)
def fetch_current_price() -> float:
    try:
        import yfinance as yf
        return round(yf.Ticker("META").fast_info["last_price"], 2)
    except Exception:
        return None


def calculate_valuation(df_base: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, row in df_base.iterrows():
        year = int(row["year"])
        v = VALUATION_DATA.get(year, {})
        if not v:
            continue

        shares = v["shares"]
        eps    = v["eps"]
        da     = v["da"]
        equity = v["equity"]
        price  = v["avg_price"]

        market_cap = (price * shares) / 1000
        ebitda     = row["op_income"] + da
        bvps       = (equity * 1e9) / (shares * 1e6)

        rows.append({
            "year":       year,
            "price":      price,
            "market_cap": market_cap,
            "pe":         price / eps if eps > 0 else None,
            "ps":         market_cap / row["revenue"] if row["revenue"] > 0 else None,
            "ev_ebitda":  market_cap / ebitda if ebitda > 0 else None,
            "pb":         price / bvps if bvps > 0 else None,
            "fcf_yield":  (row["fcf"] / market_cap) * 100 if market_cap > 0 else None,
        })

    return pd.DataFrame(rows)


# --- header ---

st.markdown('<div class="header-title">Meta Platforms — KPI Dashboard</div>', unsafe_allow_html=True)
st.markdown('<div class="header-sub">Data via SEC EDGAR (official source) · 24h auto-cache · Free and unlimited</div>', unsafe_allow_html=True)
st.markdown("---")


# --- load data ---

with st.spinner("Loading data from SEC EDGAR..."):
    try:
        facts = fetch_company_facts(CIK_META)
        df    = build_dataframe(facts)
        df    = enrich_user_metrics(df)

        st.markdown(f"""
        <div class="success-box">
        ✓ Data loaded successfully · Source: SEC EDGAR (10-K filings) ·
        {len(df)} years available · Last updated: {datetime.now().strftime("%Y-%m-%d %H:%M")}
        </div>
        """, unsafe_allow_html=True)

        with st.expander("🔍 Debug — Available XBRL concepts for Meta"):
            us_gaap = facts["facts"].get("us-gaap", {})
            keywords = ["revenue", "sales", "operating", "capital", "expenditure", "cash"]
            relevant = {k: list(v["units"].keys()) for k, v in us_gaap.items() if any(kw in k.lower() for kw in keywords)}
            st.json(relevant)
            st.caption("If any value shows as NaN, find the correct XBRL concept name here and update extract_first_available()")

    except requests.exceptions.HTTPError as e:
        st.markdown(f"""
        <div class="error-box">
        ❌ <b>Error accessing SEC EDGAR:</b> {str(e)}<br>
        Check your internet connection.
        </div>
        """, unsafe_allow_html=True)
        st.stop()

    except Exception as e:
        st.markdown(f"""
        <div class="error-box">
        ❌ <b>Unexpected error:</b> {str(e)}
        </div>
        """, unsafe_allow_html=True)
        st.stop()


# --- year selector ---

available_years = sorted(df["year"].tolist(), reverse=True)
selected_year = st.selectbox("Reference year", options=available_years, index=0)

d     = df[df["year"] == selected_year].iloc[0]
d_prev = df[df["year"] == selected_year - 1].iloc[0] if (selected_year - 1) in df["year"].values else None


# --- kpi cards ---

st.markdown('<div class="section-title">Overview</div>', unsafe_allow_html=True)

c1, c2, c3, c4, c5, c6 = st.columns(6)

kpi_card(c1, "Revenue",
    f"${d['revenue']:.1f}B",
    delta_html(d['revenue'], d_prev['revenue'] if d_prev is not None else None, fmt=".1f", suffix="B"))

kpi_card(c2, "Revenue Growth YoY",
    f"{d['revenue_growth']:+.1f}%" if not pd.isna(d['revenue_growth']) else "—")

kpi_card(c3, "Operating Margin",
    f"{d['op_margin']:.1f}%",
    delta_html(d['op_margin'], d_prev['op_margin'] if d_prev is not None else None, fmt=".1f", suffix="pp"))

kpi_card(c4, "CAPEX",
    f"${d['capex']:.1f}B",
    delta_html(d['capex'], d_prev['capex'] if d_prev is not None else None, fmt=".1f", suffix="B", inverse=True))

kpi_card(c5, "DAU / MAU Ratio",
    f"{d['dau_mau']:.1f}%" if not pd.isna(d['dau_mau']) else "—",
    delta_html(d['dau_mau'], d_prev['dau_mau'] if d_prev is not None else None, fmt=".1f", suffix="pp"))

kpi_card(c6, "ARPU",
    f"${d['arpu']:.2f}" if not pd.isna(d['arpu']) else "—",
    delta_html(d['arpu'], d_prev['arpu'] if d_prev is not None else None, fmt=".2f", suffix="$"))


# --- revenue growth ---

st.markdown('<div class="section-title">Revenue Growth</div>', unsafe_allow_html=True)

fig1 = make_subplots(specs=[[{"secondary_y": True}]])
fig1.add_trace(go.Bar(
    x=df["year"], y=df["revenue"], name="Revenue (B$)",
    marker_color=PRIMARY, marker_opacity=0.85,
    hovertemplate="<b>%{x}</b><br>Revenue: $%{y:.1f}B<extra></extra>",
), secondary_y=False)
fig1.add_trace(go.Scatter(
    x=df["year"], y=df["revenue_growth"], name="YoY Growth (%)",
    line=dict(color=POSITIVE, width=2.5),
    mode="lines+markers", marker=dict(size=7),
    hovertemplate="<b>%{x}</b><br>Growth: %{y:.1f}%<extra></extra>",
), secondary_y=True)
fig1.update_layout(**LAYOUT_BASE, title="Annual Revenue & YoY Growth",
                   showlegend=True, legend=dict(bgcolor="rgba(0,0,0,0)"))
fig1.update_yaxes(title_text="Revenue (B$)", secondary_y=False, gridcolor=GRID)
fig1.update_yaxes(title_text="YoY Growth (%)", secondary_y=True, gridcolor=GRID)
st.plotly_chart(fig1, width="stretch")


# --- capex & profitability ---

st.markdown('<div class="section-title">CAPEX & Profitability</div>', unsafe_allow_html=True)
cg2, cg3 = st.columns(2)

with cg2:
    fig2 = go.Figure()
    fig2.add_trace(go.Bar(
        x=df["year"], y=df["capex"], name="CAPEX (B$)",
        marker_color=PRIMARY,
        hovertemplate="<b>%{x}</b><br>CAPEX: $%{y:.1f}B<extra></extra>",
    ))
    fig2.add_trace(go.Scatter(
        x=df["year"], y=df["capex_pct"], name="CAPEX % Revenue",
        line=dict(color="#f59e0b", width=2.5, dash="dot"),
        mode="lines+markers", marker=dict(size=7),
        yaxis="y2",
        hovertemplate="<b>%{x}</b><br>CAPEX/Revenue: %{y:.1f}%<extra></extra>",
    ))
    fig2.update_layout(
        **LAYOUT_BASE, title="Annual CAPEX & % of Revenue",
        showlegend=True, legend=dict(bgcolor="rgba(0,0,0,0)"),
        yaxis2=dict(overlaying="y", side="right", gridcolor=GRID, ticksuffix="%", showgrid=False),
    )
    st.plotly_chart(fig2, width="stretch")

with cg3:
    fig3 = go.Figure()
    fig3.add_trace(go.Scatter(
        x=df["year"], y=df["op_margin"],
        fill="tozeroy", fillcolor="rgba(99,102,241,0.15)",
        line=dict(color=PRIMARY, width=2.5),
        mode="lines+markers", marker=dict(size=7),
        hovertemplate="<b>%{x}</b><br>Margin: %{y:.1f}%<extra></extra>",
    ))
    fig3.update_layout(**LAYOUT_BASE, title="Operating Margin (%)")
    fig3.update_yaxes(ticksuffix="%")
    st.plotly_chart(fig3, width="stretch")


# --- users & monetization ---

st.markdown('<div class="section-title">Users & Monetization</div>', unsafe_allow_html=True)
cg4, cg5 = st.columns(2)

with cg4:
    df_u = df.dropna(subset=["dau", "mau", "dau_mau"])
    fig4 = make_subplots(specs=[[{"secondary_y": True}]])
    fig4.add_trace(go.Bar(
        x=df_u["year"], y=df_u["dau"], name="DAU (B)",
        marker_color=PRIMARY, marker_opacity=0.8,
        hovertemplate="<b>%{x}</b><br>DAU: %{y:.2f}B<extra></extra>",
    ), secondary_y=False)
    fig4.add_trace(go.Bar(
        x=df_u["year"], y=df_u["mau"], name="MAU (B)",
        marker_color="#818cf8", marker_opacity=0.4,
        hovertemplate="<b>%{x}</b><br>MAU: %{y:.2f}B<extra></extra>",
    ), secondary_y=False)
    fig4.add_trace(go.Scatter(
        x=df_u["year"], y=df_u["dau_mau"], name="DAU/MAU (%)",
        line=dict(color=POSITIVE, width=2.5),
        mode="lines+markers", marker=dict(size=7),
        hovertemplate="<b>%{x}</b><br>Ratio: %{y:.1f}%<extra></extra>",
    ), secondary_y=True)
    fig4.update_layout(**LAYOUT_BASE, title="DAU vs MAU & Engagement Ratio",
                       barmode="overlay", showlegend=True, legend=dict(bgcolor="rgba(0,0,0,0)"))
    fig4.update_yaxes(title_text="Users (B)", secondary_y=False, gridcolor=GRID)
    fig4.update_yaxes(title_text="DAU/MAU (%)", secondary_y=True, gridcolor=GRID)
    st.plotly_chart(fig4, width="stretch")

with cg5:
    df_a = df.dropna(subset=["arpu"])
    fig5 = go.Figure()
    fig5.add_trace(go.Scatter(
        x=df_a["year"], y=df_a["arpu"],
        fill="tozeroy", fillcolor="rgba(74,222,128,0.1)",
        line=dict(color=POSITIVE, width=2.5),
        mode="lines+markers", marker=dict(size=7),
        hovertemplate="<b>%{x}</b><br>ARPU: $%{y:.2f}<extra></extra>",
    ))
    fig5.update_layout(**LAYOUT_BASE, title="ARPU — Average Revenue Per User (USD)")
    fig5.update_yaxes(tickprefix="$")
    st.plotly_chart(fig5, width="stretch")


# --- free cash flow vs capex ---

st.markdown('<div class="section-title">Free Cash Flow vs CAPEX</div>', unsafe_allow_html=True)

fig6 = go.Figure()
fig6.add_trace(go.Bar(
    x=df["year"], y=df["fcf"], name="Free Cash Flow (B$)",
    marker_color="#818cf8", marker_opacity=0.85,
    hovertemplate="<b>%{x}</b><br>FCF: $%{y:.1f}B<extra></extra>",
))
fig6.add_trace(go.Bar(
    x=df["year"], y=df["capex"], name="CAPEX (B$)",
    marker_color=NEGATIVE, marker_opacity=0.6,
    hovertemplate="<b>%{x}</b><br>CAPEX: $%{y:.1f}B<extra></extra>",
))
fig6.update_layout(**LAYOUT_BASE, title="Free Cash Flow vs CAPEX (B$)",
                   barmode="group", showlegend=True, legend=dict(bgcolor="rgba(0,0,0,0)"))
st.plotly_chart(fig6, width="stretch")


# --- full data table ---

st.markdown('<div class="section-title">Full Data Table</div>', unsafe_allow_html=True)

df_display = df[[
    "year", "revenue", "revenue_growth", "op_margin",
    "capex", "fcf", "dau", "mau", "dau_mau", "arpu"
]].rename(columns={
    "year": "Year", "revenue": "Revenue (B$)", "revenue_growth": "YoY Growth (%)",
    "op_margin": "Op. Margin (%)", "capex": "CAPEX (B$)", "fcf": "FCF (B$)",
    "dau": "DAU (B)", "mau": "MAU (B)", "dau_mau": "DAU/MAU (%)", "arpu": "ARPU ($)",
})

st.dataframe(
    df_display.style
        .format({
            "Revenue (B$)": "${:.1f}",
            "YoY Growth (%)": lambda v: f"{v:+.1f}%" if not pd.isna(v) else "—",
            "Op. Margin (%)": "{:.1f}%",
            "CAPEX (B$)": "${:.1f}",
            "FCF (B$)": "${:.1f}",
            "DAU (B)": "{:.2f}",
            "MAU (B)": "{:.2f}",
            "DAU/MAU (%)": "{:.1f}%",
            "ARPU ($)": "${:.2f}",
        })
        .background_gradient(subset=["YoY Growth (%)"], cmap="RdYlGn")
        .background_gradient(subset=["Op. Margin (%)"], cmap="Blues")
        .set_properties(**{"background-color": "#12121e", "color": "#e8eaf6"}),
    width="stretch",
    hide_index=True,
)

st.markdown("""
<div class="note-box">
📌 <b>Sources:</b><br>
• Revenue, CAPEX, FCF, Operating Margin → SEC EDGAR (10-K filings via XBRL)<br>
• DAU, MAU, ARPU → Meta Investor Relations (quarterly press releases)<br><br>
⚡ Financial data cached for 24h. Restart the app to force a refresh.
</div>
""", unsafe_allow_html=True)


# --- valuation ratios ---

st.markdown('<div class="section-title">Valuation Ratios</div>', unsafe_allow_html=True)

with st.spinner("Fetching current price via yfinance..."):
    current_price = fetch_current_price()

df_val = calculate_valuation(df)

latest_year   = df_val["year"].max()
v_latest      = VALUATION_DATA.get(latest_year, {})
current_shares = v_latest.get("shares", 2490)

if current_price:
    current_mktcap  = (current_price * current_shares) / 1000
    row_latest      = df[df["year"] == latest_year].iloc[0]
    eps_latest      = v_latest.get("eps", 1)
    da_latest       = v_latest.get("da", 1)
    equity_latest   = v_latest.get("equity", 1)
    ebitda_latest   = row_latest["op_income"] + da_latest
    bvps_latest     = (equity_latest * 1e9) / (current_shares * 1e6)

    pe      = current_price / eps_latest
    ps      = current_mktcap / row_latest["revenue"]
    ev_ebitda = current_mktcap / ebitda_latest
    pb      = current_price / bvps_latest
    fcf_yield = (row_latest["fcf"] / current_mktcap) * 100

    st.markdown("#### Current Valuation (Live Price)")
    cv1, cv2, cv3, cv4, cv5, cv6 = st.columns(6)

    valuation_card(cv1, "Current Price", f"${current_price:.2f}", "via yfinance", "#6b7db3")
    valuation_card(cv2, "P/E Ratio", f"{pe:.1f}x",
        "expensive" if pe > 30 else "fair" if pe > 20 else "cheap",
        "#f87171" if pe > 30 else "#fbbf24" if pe > 20 else "#4ade80")
    valuation_card(cv3, "P/S Ratio", f"{ps:.1f}x",
        "expensive" if ps > 10 else "fair" if ps > 6 else "cheap",
        "#f87171" if ps > 10 else "#fbbf24" if ps > 6 else "#4ade80")
    valuation_card(cv4, "EV/EBITDA", f"{ev_ebitda:.1f}x",
        "expensive" if ev_ebitda > 20 else "fair" if ev_ebitda > 12 else "cheap",
        "#f87171" if ev_ebitda > 20 else "#fbbf24" if ev_ebitda > 12 else "#4ade80")
    valuation_card(cv5, "P/B Ratio", f"{pb:.1f}x",
        "expensive" if pb > 8 else "fair" if pb > 4 else "cheap",
        "#f87171" if pb > 8 else "#fbbf24" if pb > 4 else "#4ade80")
    valuation_card(cv6, "FCF Yield", f"{fcf_yield:.1f}%",
        "attractive" if fcf_yield > 4 else "fair" if fcf_yield > 2 else "weak",
        "#4ade80" if fcf_yield > 4 else "#fbbf24" if fcf_yield > 2 else "#f87171")

    st.markdown("""
    <div class="note-box">
    ℹ️ P/E &lt;20 cheap · 20-30 fair · &gt;30 expensive &nbsp;|&nbsp;
    FCF Yield &gt;4% attractive &nbsp;|&nbsp;
    Compare only within the same sector (Big Tech).
    </div>
    """, unsafe_allow_html=True)

else:
    st.markdown("""
    <div class="error-box">
    ⚠️ Could not fetch current price. Install yfinance: <code>pip install yfinance</code>
    </div>
    """, unsafe_allow_html=True)


# historical valuation charts

st.markdown("#### Historical Valuation Trends")
cval1, cval2 = st.columns(2)

with cval1:
    fig_pe = go.Figure()
    fig_pe.add_trace(go.Scatter(
        x=df_val["year"], y=df_val["pe"],
        line=dict(color=PRIMARY, width=2.5),
        mode="lines+markers", marker=dict(size=7),
        fill="tozeroy", fillcolor="rgba(99,102,241,0.1)",
        hovertemplate="<b>%{x}</b><br>P/E: %{y:.1f}x<extra></extra>",
    ))
    fig_pe.add_hline(y=25, line_dash="dot", line_color="#f59e0b",
                     annotation_text="25x reference", annotation_position="right")
    fig_pe.update_layout(**LAYOUT_BASE, title="Historical P/E Ratio")
    fig_pe.update_yaxes(ticksuffix="x")
    st.plotly_chart(fig_pe, width="stretch")

with cval2:
    fig_multi = go.Figure()
    fig_multi.add_trace(go.Scatter(
        x=df_val["year"], y=df_val["ps"], name="P/S",
        line=dict(color=PRIMARY, width=2), mode="lines+markers", marker=dict(size=6),
        hovertemplate="<b>%{x}</b><br>P/S: %{y:.1f}x<extra></extra>",
    ))
    fig_multi.add_trace(go.Scatter(
        x=df_val["year"], y=df_val["ev_ebitda"], name="EV/EBITDA",
        line=dict(color=POSITIVE, width=2), mode="lines+markers", marker=dict(size=6),
        hovertemplate="<b>%{x}</b><br>EV/EBITDA: %{y:.1f}x<extra></extra>",
    ))
    fig_multi.add_trace(go.Scatter(
        x=df_val["year"], y=df_val["pb"], name="P/B",
        line=dict(color="#f59e0b", width=2), mode="lines+markers", marker=dict(size=6),
        hovertemplate="<b>%{x}</b><br>P/B: %{y:.1f}x<extra></extra>",
    ))
    fig_multi.update_layout(**LAYOUT_BASE, title="P/S · EV/EBITDA · P/B Historical",
                            showlegend=True, legend=dict(bgcolor="rgba(0,0,0,0)"))
    fig_multi.update_yaxes(ticksuffix="x")
    st.plotly_chart(fig_multi, width="stretch")

fig_fcf = go.Figure()
fig_fcf.add_trace(go.Bar(
    x=df_val["year"], y=df_val["fcf_yield"],
    marker_color=[POSITIVE if v > 4 else "#fbbf24" if v > 2 else NEGATIVE
                  for v in df_val["fcf_yield"]],
    hovertemplate="<b>%{x}</b><br>FCF Yield: %{y:.1f}%<extra></extra>",
))
fig_fcf.add_hline(y=4, line_dash="dot", line_color=POSITIVE,
                  annotation_text="4% attractive", annotation_position="right")
fig_fcf.update_layout(**LAYOUT_BASE, title="Historical FCF Yield (%)")
fig_fcf.update_yaxes(ticksuffix="%")
st.plotly_chart(fig_fcf, width="stretch")

st.markdown("""
<div class="note-box">
📌 <b>Valuation Sources:</b><br>
• Current price → yfinance (real-time)<br>
• EPS, Shares, D&A, Equity → Meta 10-K (update once per year after annual report)<br><br>
⚠️ This dashboard is for personal and educational use only. Not financial advice.
</div>
""", unsafe_allow_html=True)