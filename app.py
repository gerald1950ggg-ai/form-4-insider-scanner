"""
Form 4 Insider Trading Scanner
Market-wide scanner — who's buying, who's selling, and what it means.
"""

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from datetime import datetime, timedelta
import threading

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Insider Trading Scanner",
    page_icon="📡",
    layout="wide",
)

# ── Styles ─────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  [data-testid="stAppViewContainer"] { background: #0d1117; }
  [data-testid="stSidebar"]          { background: #161b22; border-right: 1px solid #21262d; }
  .main .block-container             { padding-top: 1rem; max-width: 1600px; }

  h1,h2,h3,h4 { color: #e6edf3 !important; }
  p,li,label   { color: #8b949e; }

  /* Metric cards */
  [data-testid="metric-container"] {
    background: #161b22; border: 1px solid #21262d;
    border-radius: 12px; padding: 1rem 1.25rem;
  }
  [data-testid="stMetricValue"] { color: #e6edf3 !important; font-size: 1.6rem !important; }
  [data-testid="stMetricLabel"] { color: #8b949e !important; font-size: 0.78rem !important; letter-spacing: .04em; text-transform: uppercase; }
  [data-testid="stMetricDelta"] { font-size: 0.82rem !important; }

  /* Ticker badge */
  .ticker-badge {
    display: inline-block; background: #1a1f2e; border: 1px solid #30363d;
    border-radius: 6px; padding: 1px 8px; font-size: 0.8rem;
    font-weight: 700; color: #58a6ff; font-family: monospace;
  }

  /* Row cards in leaderboard */
  .lead-row {
    display: flex; justify-content: space-between; align-items: center;
    padding: .5rem .75rem; border-radius: 8px; margin-bottom: .3rem;
    background: #161b22; border: 1px solid #21262d;
  }
  .lead-row:hover { border-color: #30363d; }

  .buy-glow  { border-left: 3px solid #3fb950 !important; }
  .sell-glow { border-left: 3px solid #f85149 !important; }

  /* Feed rows */
  .feed-row {
    display: flex; align-items: center; gap: .75rem;
    padding: .45rem .75rem; border-bottom: 1px solid #21262d;
    font-size: .82rem;
  }
  .feed-row:last-child { border-bottom: none; }

  .pill {
    display: inline-block; padding: 1px 9px; border-radius: 20px;
    font-size: .7rem; font-weight: 700; white-space: nowrap;
  }
  .pill-buy    { background: #0d2818; color: #3fb950; border: 1px solid #3fb95060; }
  .pill-sell   { background: #2d1216; color: #f85149; border: 1px solid #f8514960; }
  .pill-auto   { background: #1c2128; color: #8b949e; border: 1px solid #30363d; }
  .pill-grant  { background: #0d1a2e; color: #58a6ff; border: 1px solid #58a6ff60; }

  /* Section headers */
  .section-label {
    font-size: .7rem; font-weight: 700; letter-spacing: .1em;
    text-transform: uppercase; color: #484f58; margin-bottom: .5rem;
  }

  /* Source badge */
  .source-pill {
    display: inline-flex; align-items: center; gap: 5px;
    background: #1a1f2e; border: 1px solid #30363d;
    border-radius: 20px; padding: 3px 12px;
    font-size: .72rem; color: #58a6ff;
  }

  /* Hide streamlit default elements */
  #MainMenu, footer, [data-testid="stToolbar"] { display: none; }

  [data-testid="stDataFrame"] { border-radius: 10px; overflow: hidden; }

  /* Sidebar labels */
  [data-testid="stSidebar"] label { color: #8b949e !important; }
</style>
""", unsafe_allow_html=True)

# ── Transaction code defs ──────────────────────────────────────────────────────
TX_INFO = {
    "P": ("🟢 Open Market Buy",  "buy",   "#3fb950", "pill-buy"),
    "S": ("🔴 Open Market Sell", "sell",  "#f85149", "pill-sell"),
    "A": ("🔵 Grant / Award",    "grant", "#58a6ff", "pill-grant"),
    "M": ("⚙️ Option Exercise",  "auto",  "#8b949e", "pill-auto"),
    "F": ("⚙️ Tax Withholding",  "auto",  "#8b949e", "pill-auto"),
    "D": ("⚙️ Disposition",      "auto",  "#8b949e", "pill-auto"),
    "G": ("⚙️ Gift",             "auto",  "#8b949e", "pill-auto"),
    "J": ("⚙️ Other",            "auto",  "#8b949e", "pill-auto"),
    "C": ("⚙️ Conversion",       "auto",  "#8b949e", "pill-auto"),
    "X": ("⚙️ Option Exercise",  "auto",  "#8b949e", "pill-auto"),
}

def tx_info(code):
    return TX_INFO.get(str(code).strip().upper(),
                       (f"⚙️ {code}", "auto", "#8b949e", "pill-auto"))

# ── Format helpers ─────────────────────────────────────────────────────────────
def fmt_currency(v, signed=False):
    if v is None or (isinstance(v, float) and pd.isna(v)): return "—"
    v = float(v)
    prefix = "+" if signed and v > 0 else ("-" if v < 0 else "")
    av = abs(v)
    if av >= 1_000_000_000: return f"{prefix}${av/1e9:.1f}B"
    if av >= 1_000_000:     return f"{prefix}${av/1e6:.1f}M"
    if av >= 1_000:         return f"{prefix}${av/1e3:.0f}K"
    return f"{prefix}${av:,.0f}"

def fmt_shares(v):
    if v is None or (isinstance(v, float) and pd.isna(v)): return "—"
    return f"{float(v):,.0f}"

# ── Data loading ───────────────────────────────────────────────────────────────
@st.cache_data(ttl=1800, show_spinner=False)
def load_scan_data(days: int, max_filings: int) -> pd.DataFrame:
    from scanner import scan
    return scan(days=days, max_filings=max_filings, workers=6)

# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 📡 Scanner Settings")
    st.markdown("---")

    days = st.select_slider(
        "Lookback period",
        options=[3, 7, 14, 30],
        value=7,
        format_func=lambda x: f"Last {x} day{'s' if x != 1 else ''}",
    )

    max_filings = st.select_slider(
        "Filings to scan",
        options=[100, 200, 400, 600, 800],
        value=200,
        format_func=lambda x: f"{x} filings (~{x//100} min)",
    )

    min_value = st.select_slider(
        "Min transaction value",
        options=[0, 10_000, 50_000, 100_000, 500_000, 1_000_000],
        value=0,
        format_func=lambda x: "Any size" if x == 0 else fmt_currency(x),
    )

    tx_types = st.multiselect(
        "Transaction types",
        options=["Open Market Buy", "Open Market Sell", "Grant / Award", "Automated"],
        default=["Open Market Buy", "Open Market Sell"],
    )

    role_filter = st.multiselect(
        "Insider role",
        options=["CEO/Officer", "Director", "10%+ Owner", "Any"],
        default=["Any"],
    )

    scan_btn = st.button("🔍 Run Scan", use_container_width=True, type="primary")

    st.markdown("---")
    st.markdown("""
    <div style='font-size:.72rem;color:#484f58;line-height:1.6'>
    📄 Data: <a href='https://www.sec.gov' style='color:#58a6ff'>SEC EDGAR</a> Form 4 filings<br>
    Updated: Live from EDGAR index<br>
    Not financial advice.
    </div>
    """, unsafe_allow_html=True)

# ── Header ─────────────────────────────────────────────────────────────────────
col_icon, col_hdr = st.columns([1, 14])
with col_icon:
    st.markdown("<div style='font-size:2.5rem;padding-top:.3rem'>📡</div>", unsafe_allow_html=True)
with col_hdr:
    st.markdown("# Insider Trading Scanner")
    st.markdown("<p style='color:#8b949e;margin-top:-.5rem'>Market-wide Form 4 monitor — tracking every insider buy, sell, and grant filed with the SEC.</p>", unsafe_allow_html=True)

# ── Explainer ──────────────────────────────────────────────────────────────────
with st.expander("📖 What am I looking at?"):
    st.markdown("""
    <div style='color:#c9d1d9;font-size:.9rem;line-height:1.8'>
    <b style='color:#e6edf3'>Form 4</b> is an SEC-mandated filing. Every corporate insider — CEO, CFO, Director,
    or 10%+ shareholder — must report any stock transaction <b>within 2 business days</b> of it happening.
    That means this data is as close to real-time insider intelligence as you can get legally.<br><br>

    <b style='color:#e6edf3'>The signal hierarchy:</b><br>
    🟢 <b>Open Market Purchase (P)</b> — Insider bought with their own money. The strongest conviction signal.<br>
    🔴 <b>Open Market Sale (S)</b> — Insider sold. Could mean many things: diversification, taxes, or concern.<br>
    ⚙️ <b>Automated / 10b5-1 Plan</b> — Pre-scheduled trade set up months ago. Lower signal value.<br>
    🔵 <b>Grant / Award (A)</b> — Shares granted by the company. Not their own money — lower signal.<br><br>

    <b style='color:#e6edf3'>What makes it interesting:</b> Insiders are legally prohibited from trading on non-public information.
    But their collective behavior — especially clusters of open market buying — is one of the most historically
    predictive signals in the market.

    <a href='https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&type=4' style='color:#58a6ff' target='_blank'>
    → View raw filings on SEC.gov</a>
    </div>
    """, unsafe_allow_html=True)

st.divider()

# ── Main scan logic ────────────────────────────────────────────────────────────
if scan_btn or "scan_df" not in st.session_state:
    if scan_btn:
        st.cache_data.clear()

    progress_bar = st.progress(0, text=f"📥 Fetching Form 4 index from SEC EDGAR...")
    status_text  = st.empty()

    with st.spinner(""):
        try:
            df_raw = load_scan_data(days, max_filings)
            if df_raw is None:
                df_raw = pd.DataFrame()
            st.session_state["scan_df"] = df_raw
            st.session_state["scan_days"] = days
        except Exception as e:
            st.error(f"Scan failed: {e}")
            st.stop()

    progress_bar.empty()
    status_text.empty()

if "scan_df" not in st.session_state:
    st.info("👈 Configure your scan settings and click **Run Scan** to start.")
    st.stop()

df_raw = st.session_state["scan_df"]

if df_raw.empty:
    st.warning("No Form 4 data returned. Try expanding the lookback window or filing count.")
    st.stop()

# ── Apply derived columns ──────────────────────────────────────────────────────
df = df_raw.copy()
df["code"]     = df["code"].fillna("?").astype(str).str.strip().str.upper()
df["tx_label"] = df["code"].apply(lambda c: tx_info(c)[0])
df["tx_type"]  = df["code"].apply(lambda c: tx_info(c)[1])
df["tx_color"] = df["code"].apply(lambda c: tx_info(c)[2])
df["tx_pill"]  = df["code"].apply(lambda c: tx_info(c)[3])
df["insider"]  = df["insider"].fillna("Unknown")
df["ticker"]   = df["ticker"].fillna("").str.upper()
df["value"]    = pd.to_numeric(df["value"], errors="coerce")
df["shares"]   = pd.to_numeric(df["shares"], errors="coerce").fillna(0)
df["tx_date"]  = pd.to_datetime(df["tx_date"], errors="coerce")

# ── Apply sidebar filters ──────────────────────────────────────────────────────
# Transaction type filter
type_map = {
    "Open Market Buy":  "buy",
    "Open Market Sell": "sell",
    "Grant / Award":    "grant",
    "Automated":        "auto",
}
selected_types = [type_map[t] for t in tx_types if t in type_map]
df = df[df["tx_type"].isin(selected_types)]

# Min value filter
if min_value > 0:
    df = df[df["value"].fillna(0) >= min_value]

# Role filter
if "Any" not in role_filter:
    masks = []
    if "CEO/Officer" in role_filter: masks.append(df["is_officer"] == True)
    if "Director"    in role_filter: masks.append(df["is_director"] == True)
    if "10%+ Owner"  in role_filter: masks.append(df["title"].str.contains("10%", na=False))
    if masks:
        combined = masks[0]
        for m in masks[1:]: combined = combined | m
        df = df[combined]

if df.empty:
    st.warning("No transactions match your current filters. Try adjusting them.")
    st.stop()

# ── Key aggregates ─────────────────────────────────────────────────────────────
buys   = df[df["tx_type"] == "buy"]
sells  = df[df["tx_type"] == "sell"]

buy_val  = buys["value"].sum()
sell_val = sells["value"].sum()
net_val  = buy_val - sell_val

n_tickers  = df[df["ticker"] != ""]["ticker"].nunique()
n_insiders = df["insider"].nunique()
n_filings  = df["accession"].nunique() if "accession" in df.columns else len(df)

# ── Market Pulse banner ────────────────────────────────────────────────────────
st.markdown(f"<div class='section-label'>MARKET PULSE · LAST {days} DAY{'S' if days != 1 else ''} · {len(df):,} TRANSACTIONS · {n_tickers} TICKERS · {n_insiders} INSIDERS</div>", unsafe_allow_html=True)

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Open Market Buys",  len(buys),   delta=fmt_currency(buy_val),  delta_color="normal")
c2.metric("Open Market Sells", len(sells),  delta=fmt_currency(-sell_val) if sell_val else None, delta_color="inverse")
c3.metric("Net Insider Flow",  fmt_currency(net_val, signed=True),
          delta="Buyers Dominant" if net_val > 0 else "Sellers Dominant",
          delta_color="normal" if net_val > 0 else "inverse")
c4.metric("Active Tickers",    n_tickers)
c5.metric("Unique Insiders",   n_insiders)

st.markdown("")

# ── Main 3-column layout ───────────────────────────────────────────────────────
left, mid, right = st.columns([1.4, 1.4, 1.2])

# ── LEFT: Hot Buys Leaderboard ────────────────────────────────────────────────
with left:
    st.markdown("### 🔥 Top Open Market Buyers")
    st.markdown("<p style='color:#8b949e;font-size:.8rem'>Ranked by total dollar value of open market purchases — their own money.</p>", unsafe_allow_html=True)

    if not buys.empty:
        buy_lead = (
            buys.dropna(subset=["value"])
            .groupby(["ticker","insider","title"])
            .agg(total_value=("value","sum"), n_tx=("value","count"),
                 latest=("tx_date","max"))
            .reset_index()
            .sort_values("total_value", ascending=False)
            .head(15)
        )

        for _, row in buy_lead.iterrows():
            ticker_disp = f"<span class='ticker-badge'>{row['ticker']}</span>" if row['ticker'] else ""
            st.markdown(f"""
            <div class='lead-row buy-glow'>
              <div>
                {ticker_disp}
                <span style='color:#e6edf3;font-weight:600;margin-left:6px'>{row['insider']}</span><br>
                <span style='color:#8b949e;font-size:.72rem'>{row['title'] or 'Insider'} · {row['n_tx']} trade{"s" if row['n_tx']>1 else ""} · {row["latest"].strftime("%b %d") if pd.notna(row["latest"]) else ""}</span>
              </div>
              <div style='text-align:right;white-space:nowrap'>
                <span style='color:#3fb950;font-weight:700;font-size:.95rem'>{fmt_currency(row["total_value"])}</span>
              </div>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.info("No open market buys in current filter window.")

# ── MID: Top Sellers ──────────────────────────────────────────────────────────
with mid:
    st.markdown("### 🚪 Top Open Market Sellers")
    st.markdown("<p style='color:#8b949e;font-size:.8rem'>Largest open market sales — worth watching, but context matters.</p>", unsafe_allow_html=True)

    if not sells.empty:
        sell_lead = (
            sells.dropna(subset=["value"])
            .groupby(["ticker","insider","title"])
            .agg(total_value=("value","sum"), n_tx=("value","count"),
                 latest=("tx_date","max"))
            .reset_index()
            .sort_values("total_value", ascending=False)
            .head(15)
        )

        for _, row in sell_lead.iterrows():
            ticker_disp = f"<span class='ticker-badge'>{row['ticker']}</span>" if row['ticker'] else ""
            st.markdown(f"""
            <div class='lead-row sell-glow'>
              <div>
                {ticker_disp}
                <span style='color:#e6edf3;font-weight:600;margin-left:6px'>{row['insider']}</span><br>
                <span style='color:#8b949e;font-size:.72rem'>{row['title'] or 'Insider'} · {row['n_tx']} trade{"s" if row['n_tx']>1 else ""} · {row["latest"].strftime("%b %d") if pd.notna(row["latest"]) else ""}</span>
              </div>
              <div style='text-align:right;white-space:nowrap'>
                <span style='color:#f85149;font-weight:700;font-size:.95rem'>{fmt_currency(row["total_value"])}</span>
              </div>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.info("No open market sells in current filter window.")

# ── RIGHT: Hottest Tickers ─────────────────────────────────────────────────────
with right:
    st.markdown("### 📊 Hottest Tickers")
    st.markdown("<p style='color:#8b949e;font-size:.8rem'>Most active by net insider buying pressure.</p>", unsafe_allow_html=True)

    ticker_agg = (
        df[df["ticker"] != ""]
        .groupby("ticker")
        .apply(lambda g: pd.Series({
            "buy_val":  g.loc[g["tx_type"]=="buy",  "value"].sum(),
            "sell_val": g.loc[g["tx_type"]=="sell", "value"].sum(),
            "n_buy":    (g["tx_type"]=="buy").sum(),
            "n_sell":   (g["tx_type"]=="sell").sum(),
            "n_total":  len(g),
        }), include_groups=False)
        .reset_index()
    )
    ticker_agg["net"] = ticker_agg["buy_val"] - ticker_agg["sell_val"]
    ticker_agg = ticker_agg.sort_values("net", ascending=False).head(20)

    for _, row in ticker_agg.iterrows():
        net    = row["net"]
        color  = "#3fb950" if net >= 0 else "#f85149"
        arrow  = "▲" if net >= 0 else "▼"
        label  = fmt_currency(abs(net), signed=False) if abs(net) > 0 else f"{int(row['n_total'])} tx"

        bar_pct = min(100, int(abs(net) / max(ticker_agg["net"].abs().max(), 1) * 100))

        st.markdown(f"""
        <div style='display:flex;justify-content:space-between;align-items:center;
             padding:.35rem 0;border-bottom:1px solid #21262d'>
          <div style='display:flex;align-items:center;gap:.5rem'>
            <span class='ticker-badge'>{row['ticker']}</span>
            <div style='width:{bar_pct}px;height:4px;background:{color};border-radius:2px;opacity:.6'></div>
          </div>
          <span style='color:{color};font-weight:700;font-size:.85rem'>{arrow} {label}</span>
        </div>
        """, unsafe_allow_html=True)

st.divider()

# ── Buy/Sell flow chart ────────────────────────────────────────────────────────
st.markdown("### 📈 Insider Flow Over Time")
st.markdown("<p style='color:#8b949e;font-size:.8rem'>Daily aggregate dollar value of open market buys vs sells. A rising green trend is historically bullish.</p>", unsafe_allow_html=True)

chart_df = df[df["tx_type"].isin(["buy","sell"])].copy()
chart_df["date_only"] = chart_df["tx_date"].dt.date

daily = chart_df.groupby(["date_only","tx_type"])["value"].sum().reset_index()
buy_daily  = daily[daily["tx_type"]=="buy"].rename(columns={"value":"buy_val"})
sell_daily = daily[daily["tx_type"]=="sell"].rename(columns={"value":"sell_val"})

merged = pd.merge(buy_daily[["date_only","buy_val"]],
                  sell_daily[["date_only","sell_val"]],
                  on="date_only", how="outer").fillna(0)
merged = merged.sort_values("date_only")

if not merged.empty:
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=merged["date_only"], y=merged["buy_val"],
        name="Open Market Buys", marker_color="#3fb950", opacity=0.85,
    ))
    fig.add_trace(go.Bar(
        x=merged["date_only"], y=-merged["sell_val"],
        name="Open Market Sells", marker_color="#f85149", opacity=0.85,
    ))
    fig.update_layout(
        barmode="group",
        plot_bgcolor="#0d1117", paper_bgcolor="#161b22",
        font=dict(color="#8b949e", size=11),
        legend=dict(bgcolor="#161b22", bordercolor="#30363d", orientation="h", y=1.05),
        xaxis=dict(gridcolor="#21262d"),
        yaxis=dict(gridcolor="#21262d", tickprefix="$", tickformat=".2s",
                   title="Transaction Value (sells shown negative)"),
        margin=dict(l=10, r=10, t=10, b=10),
        height=260,
    )
    st.plotly_chart(fig, use_container_width=True)

st.divider()

# ── Whale Watch: Biggest single transactions ───────────────────────────────────
col_whale, col_donut = st.columns([1.6, 1])

with col_whale:
    st.markdown("### 🐋 Whale Watch — Biggest Single Transactions")
    st.markdown("<p style='color:#8b949e;font-size:.8rem'>The largest individual transactions. CEOs writing million-dollar checks for their own stock are the loudest signal in the market.</p>", unsafe_allow_html=True)

    whales = (
        df[df["tx_type"].isin(["buy","sell"])]
        .dropna(subset=["value"])
        .nlargest(12, "value")
    )

    if not whales.empty:
        for _, row in whales.iterrows():
            ttype  = row["tx_type"]
            color  = "#3fb950" if ttype == "buy" else "#f85149"
            label  = "🟢 BUY" if ttype == "buy" else "🔴 SELL"
            pill   = "pill-buy" if ttype == "buy" else "pill-sell"
            tick   = f"<span class='ticker-badge'>{row['ticker']}</span>" if row['ticker'] else ""
            date_s = row['tx_date'].strftime("%b %d, %Y") if pd.notna(row['tx_date']) else "—"
            st.markdown(f"""
            <div class='feed-row' style='background:#161b22;border-radius:8px;margin-bottom:.3rem;border:1px solid #21262d'>
              <span class='pill {pill}'>{label}</span>
              {tick}
              <div style='flex:1'>
                <span style='color:#e6edf3;font-weight:600'>{row['insider']}</span>
                <span style='color:#8b949e;font-size:.75rem'> · {row['title'] or 'Insider'}</span>
              </div>
              <div style='text-align:right'>
                <span style='color:{color};font-weight:700'>{fmt_currency(row["value"])}</span><br>
                <span style='color:#8b949e;font-size:.72rem'>{fmt_shares(row["shares"])} shares · {date_s}</span>
              </div>
            </div>
            """, unsafe_allow_html=True)

with col_donut:
    st.markdown("### 🎯 Transaction Mix")
    st.markdown("<p style='color:#8b949e;font-size:.8rem'>Composition of all insider activity in the scan window.</p>", unsafe_allow_html=True)

    counts = df["tx_type"].value_counts()
    labels_map = {"buy": "Open Market Buys", "sell": "Open Market Sells",
                  "grant": "Grants/Awards",  "auto": "Automated"}
    colors_map = {"buy": "#3fb950", "sell": "#f85149", "grant": "#58a6ff", "auto": "#484f58"}

    if not counts.empty:
        fig_d = go.Figure(go.Pie(
            labels=[labels_map.get(k, k) for k in counts.index],
            values=counts.values,
            hole=0.55,
            marker=dict(colors=[colors_map.get(k, "#8b949e") for k in counts.index]),
            textinfo="percent",
            hovertemplate="%{label}: %{value}<extra></extra>",
        ))
        fig_d.update_layout(
            plot_bgcolor="#0d1117", paper_bgcolor="#161b22",
            font=dict(color="#8b949e"),
            legend=dict(bgcolor="#161b22", font=dict(size=10), orientation="h", y=-0.1),
            margin=dict(l=0, r=0, t=10, b=10),
            height=280,
        )
        st.plotly_chart(fig_d, use_container_width=True)

st.divider()

# ── Full Live Feed ─────────────────────────────────────────────────────────────
st.markdown("### 📋 Live Feed — All Transactions")
st.markdown("<p style='color:#8b949e;font-size:.8rem'>Every Form 4 transaction captured in this scan, newest first. Filter and sort below.</p>", unsafe_allow_html=True)

fc1, fc2, fc3 = st.columns([2, 2, 1])
with fc1:
    tfilter = st.multiselect("Type", df["tx_label"].unique(), default=df["tx_label"].unique(), label_visibility="collapsed")
with fc2:
    search  = st.text_input("Search ticker or insider", placeholder="e.g. NVDA or Jensen Huang", label_visibility="collapsed")
with fc3:
    sort_by = st.selectbox("Sort", ["Date (newest)", "Value (largest)", "Shares (most)"], label_visibility="collapsed")

feed = df[df["tx_label"].isin(tfilter)].copy()
if search:
    mask = (feed["ticker"].str.contains(search.upper(), na=False) |
            feed["insider"].str.contains(search, case=False, na=False))
    feed = feed[mask]

sort_col = {"Date (newest)": "tx_date", "Value (largest)": "value", "Shares (most)": "shares"}[sort_by]
feed = feed.sort_values(sort_col, ascending=False)

display = feed[[
    "tx_date", "ticker", "insider", "title", "tx_label", "shares", "price", "value", "shares_after"
]].copy()
display.columns = ["Date", "Ticker", "Insider", "Title", "Transaction", "Shares", "Price", "Value", "Shares After"]
display["Date"]        = pd.to_datetime(display["Date"]).dt.strftime("%b %d, %Y")
display["Shares"]      = display["Shares"].apply(fmt_shares)
display["Price"]       = display["Price"].apply(lambda x: f"${float(x):,.2f}" if pd.notna(x) and x else "—")
display["Value"]       = display["Value"].apply(fmt_currency)
display["Shares After"]= display["Shares After"].apply(lambda x: fmt_shares(x) if pd.notna(x) else "—")

st.dataframe(display, use_container_width=True, hide_index=True, height=450)

# ── Footer ─────────────────────────────────────────────────────────────────────
st.divider()
st.markdown(f"""
<div style='text-align:center;color:#484f58;font-size:.75rem;padding:.5rem 0'>
  📄 Data pulled live from <a href='https://www.sec.gov' style='color:#58a6ff' target='_blank'>SEC EDGAR</a> Form 4 filings
  via <a href='https://github.com/dgunning/edgartools' style='color:#58a6ff' target='_blank'>edgartools</a> (open source, no API key). &nbsp;·&nbsp;
  Not financial advice. Always verify at <a href='https://efts.sec.gov/LATEST/search-index?forms=4' style='color:#58a6ff' target='_blank'>EDGAR EFTS</a>.
</div>
""", unsafe_allow_html=True)
