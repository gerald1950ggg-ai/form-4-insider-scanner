"""
Form 4 Insider Trading Scanner
Market-wide SEC Form 4 scanner — clean, data-first design.
"""

import streamlit as st
import plotly.graph_objects as go
import pandas as pd
from datetime import datetime, timedelta

st.set_page_config(
    page_title="Insider Trading Scanner",
    page_icon="📡",
    layout="wide",
)

# ── Design system ──────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500;600&display=swap');

* { margin:0; padding:0; box-sizing:border-box; }

:root {
  --bg:       #06080d;
  --card:     #0d1117;
  --card-alt: #111820;
  --hover:    #161b22;
  --border:   #21262d;
  --border-l: #30363d;
  --text:     #e6edf3;
  --muted:    #8b949e;
  --dim:      #484f58;
  --green:    #3fb950;
  --red:      #f85149;
  --blue:     #58a6ff;
  --orange:   #f0883e;
}

html, body, [data-testid="stAppViewContainer"],
[data-testid="stMain"], [data-testid="stMainBlockContainer"] {
  background: var(--bg) !important;
  font-family: 'Inter', -apple-system, sans-serif !important;
  color: var(--text) !important;
}

/* Kill Streamlit chrome */
#MainMenu, footer, [data-testid="stToolbar"],
[data-testid="stSidebar"], [data-testid="stHeader"],
[data-testid="stDecoration"], .stDeployButton { display:none !important; }

.main .block-container {
  padding: 0 !important;
  max-width: 100% !important;
}

/* ── Topbar ── */
.topbar {
  background: linear-gradient(180deg,#0d1117 0%,var(--bg) 100%);
  border-bottom: 1px solid var(--border);
  padding: 18px 32px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  position: sticky;
  top: 0;
  z-index: 100;
  backdrop-filter: blur(12px);
}
.topbar-left { display:flex; align-items:center; gap:16px; }
.logo {
  font-size: 26px; font-weight:900;
  background: linear-gradient(135deg,#f0883e 0%,#f0c040 50%,#3fb950 100%);
  -webkit-background-clip:text; -webkit-text-fill-color:transparent;
  letter-spacing:-1px;
}
.logo-sub { font-size:12px; color:var(--muted); }
.topbar-right { display:flex; align-items:center; gap:12px; }
.pill {
  display:inline-flex; align-items:center; gap:6px;
  padding:5px 12px; border-radius:20px;
  font-size:11px; font-weight:600; letter-spacing:.3px;
}
.pill-live { background:rgba(63,185,80,.12); color:var(--green); border:1px solid rgba(63,185,80,.3); }
.pill-sec  { background:rgba(88,166,255,.1);  color:var(--blue);  border:1px solid rgba(88,166,255,.25); }
.dot { width:6px; height:6px; border-radius:50%; background:currentColor; }
.dot.pulse { animation: pulse 2s infinite; }
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.3} }
.mono { font-family:'JetBrains Mono',monospace; font-size:11px; color:var(--dim); }

/* ── Controls bar ── */
.controls {
  background: var(--card);
  border-bottom: 1px solid var(--border);
  padding: 14px 32px;
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}
.ctrl-label { font-size:11px; font-weight:600; color:var(--dim); text-transform:uppercase; letter-spacing:.08em; }

/* ── Content wrapper ── */
.content { padding: 24px 32px; }

/* ── Stat cards ── */
.stats-row { display:grid; grid-template-columns:repeat(5,1fr); gap:12px; margin-bottom:24px; }
.stat-card {
  background:var(--card); border:1px solid var(--border);
  border-radius:12px; padding:16px 20px;
}
.stat-label { font-size:10px; font-weight:700; color:var(--dim); text-transform:uppercase; letter-spacing:.1em; margin-bottom:6px; }
.stat-value { font-size:26px; font-weight:800; color:var(--text); letter-spacing:-1px; }
.stat-sub   { font-size:11px; color:var(--muted); margin-top:4px; }
.stat-card.green { border-left:3px solid var(--green); }
.stat-card.red   { border-left:3px solid var(--red); }
.stat-card.blue  { border-left:3px solid var(--blue); }
.stat-card.orange{ border-left:3px solid var(--orange); }

/* ── Section headers ── */
.section-hdr {
  font-size:10px; font-weight:700; color:var(--dim);
  text-transform:uppercase; letter-spacing:.1em;
  margin-bottom:12px; padding-bottom:8px;
  border-bottom:1px solid var(--border);
}

/* ── Leaderboard rows ── */
.lead-item {
  display:flex; justify-content:space-between; align-items:center;
  padding:10px 14px; border-radius:8px; margin-bottom:4px;
  background:var(--card); border:1px solid var(--border);
  transition:border-color .15s;
}
.lead-item:hover { border-color:var(--border-l); }
.lead-item.buy  { border-left:3px solid var(--green); }
.lead-item.sell { border-left:3px solid var(--red); }
.lead-name  { font-size:13px; font-weight:600; color:var(--text); }
.lead-meta  { font-size:11px; color:var(--muted); margin-top:2px; }
.lead-val   { font-size:14px; font-weight:800; white-space:nowrap; }
.lead-val.green { color:var(--green); }
.lead-val.red   { color:var(--red); }

/* ── Ticker chip ── */
.chip {
  display:inline-block; background:rgba(88,166,255,.1);
  border:1px solid rgba(88,166,255,.2);
  border-radius:5px; padding:1px 7px;
  font-size:10px; font-weight:700; color:var(--blue);
  font-family:'JetBrains Mono',monospace;
  margin-right:6px;
}

/* ── Whale rows ── */
.whale-row {
  display:flex; align-items:center; gap:12px;
  padding:10px 14px; border-radius:8px; margin-bottom:4px;
  background:var(--card); border:1px solid var(--border);
}
.whale-badge {
  font-size:10px; font-weight:700; padding:3px 8px;
  border-radius:4px; white-space:nowrap; text-transform:uppercase;
}
.badge-buy  { background:rgba(63,185,80,.15);  color:var(--green); }
.badge-sell { background:rgba(248,81,73,.15);   color:var(--red); }

/* ── Ticker leaderboard ── */
.ticker-row {
  display:flex; justify-content:space-between; align-items:center;
  padding:7px 0; border-bottom:1px solid var(--border);
}
.ticker-bar {
  height:3px; border-radius:2px; display:inline-block;
  margin:0 8px; opacity:.6; vertical-align:middle;
}

/* ── Feed table ── */
.feed-table { width:100%; border-collapse:collapse; font-size:12px; }
.feed-table th {
  font-size:10px; font-weight:700; color:var(--dim);
  text-transform:uppercase; letter-spacing:.08em;
  padding:8px 12px; border-bottom:1px solid var(--border);
  text-align:left;
}
.feed-table td { padding:9px 12px; border-bottom:1px solid rgba(33,38,45,.6); color:var(--muted); vertical-align:middle; }
.feed-table td.hi { color:var(--text); font-weight:600; }
.feed-table tr:hover td { background:var(--hover); }

/* ── Info box ── */
.info-box {
  background:var(--card); border:1px solid var(--border);
  border-radius:10px; padding:18px 20px; margin-bottom:20px;
}
.info-box p { font-size:12px; line-height:1.7; color:var(--muted); }
.info-box strong { color:var(--text); }

/* Override streamlit elements */
[data-testid="stDataFrame"]         { border-radius:10px; overflow:hidden; }
[data-testid="stSelectbox"] > div,
[data-testid="stMultiSelect"] > div { background:var(--card) !important; }
button[kind="primary"] {
  background: linear-gradient(135deg,#f0883e,#3fb950) !important;
  border:none !important; color:#000 !important;
  font-weight:700 !important; border-radius:8px !important;
}
</style>
""", unsafe_allow_html=True)

# ── Transaction codes ──────────────────────────────────────────────────────────
TX = {
    "P": ("BUY",   "buy",   "#3fb950", "badge-buy"),
    "S": ("SELL",  "sell",  "#f85149", "badge-sell"),
    "A": ("GRANT", "grant", "#58a6ff", "badge-buy"),
    "M": ("OPTS",  "auto",  "#8b949e", "badge-sell"),
    "F": ("TAX",   "auto",  "#8b949e", "badge-sell"),
    "D": ("DISP",  "auto",  "#8b949e", "badge-sell"),
    "G": ("GIFT",  "auto",  "#8b949e", "badge-sell"),
}
def tx(code):
    return TX.get(str(code).strip().upper(), ("OTH", "auto", "#8b949e", "badge-sell"))

def fmtv(v, signed=False):
    if v is None or (isinstance(v, float) and pd.isna(v)): return "—"
    v = float(v)
    pre = "+" if signed and v > 0 else ("-" if signed and v < 0 else "")
    a = abs(v)
    if a >= 1e9: return f"{pre}${a/1e9:.1f}B"
    if a >= 1e6: return f"{pre}${a/1e6:.1f}M"
    if a >= 1e3: return f"{pre}${a/1e3:.0f}K"
    return f"{pre}${a:,.0f}"

def fmts(v):
    if v is None or (isinstance(v, float) and pd.isna(v)): return "—"
    return f"{float(v):,.0f}"

# ── Data ───────────────────────────────────────────────────────────────────────
@st.cache_data(ttl=1800, show_spinner=False)
def load_data(days, max_filings):
    from scanner import scan
    return scan(days=days, max_filings=max_filings, workers=6)

# ── Topbar ─────────────────────────────────────────────────────────────────────
now_str = datetime.now().strftime("%b %d, %Y %H:%M")
st.markdown(f"""
<div class="topbar">
  <div class="topbar-left">
    <div>
      <div class="logo">FORM 4</div>
      <div class="logo-sub">Insider Trading Scanner</div>
    </div>
    <span class="pill pill-live"><span class="dot pulse"></span>LIVE</span>
    <span class="pill pill-sec">SEC EDGAR</span>
  </div>
  <div class="topbar-right">
    <span class="mono">{now_str} MDT</span>
  </div>
</div>
""", unsafe_allow_html=True)

# ── Controls bar ───────────────────────────────────────────────────────────────
ctrl_cols = st.columns([1.2, 1.2, 1.5, 1.5, 1])
with ctrl_cols[0]:
    days = st.selectbox("", [3, 7, 14, 30], index=1,
                        format_func=lambda x: f"Last {x} days",
                        label_visibility="collapsed")
with ctrl_cols[1]:
    max_filings = st.selectbox("", [100, 200, 400, 600], index=1,
                               format_func=lambda x: f"{x} filings",
                               label_visibility="collapsed")
with ctrl_cols[2]:
    min_val = st.selectbox("", [0, 10_000, 50_000, 100_000, 500_000], index=0,
                           format_func=lambda x: "Any size" if x == 0 else f"Min {fmtv(x)}",
                           label_visibility="collapsed")
with ctrl_cols[3]:
    role = st.selectbox("", ["All roles", "Officers only", "Directors only", "10%+ Owners"], index=0,
                        label_visibility="collapsed")
with ctrl_cols[4]:
    run = st.button("▶ Scan", use_container_width=True, type="primary")

st.divider()

# ── Run scan ───────────────────────────────────────────────────────────────────
if run:
    st.cache_data.clear()

if run or "df" not in st.session_state:
    with st.spinner(f"Scanning {max_filings} SEC EDGAR Form 4 filings..."):
        try:
            df_raw = load_data(days, max_filings)
            st.session_state["df"] = df_raw
        except Exception as e:
            st.error(f"Scan failed: {e}")
            st.stop()

if "df" not in st.session_state or st.session_state["df"].empty:
    st.markdown("""
    <div style='text-align:center;padding:80px 0'>
      <div style='font-size:3rem;margin-bottom:16px'>📡</div>
      <div style='font-size:18px;color:#e6edf3;font-weight:700'>Ready to scan</div>
      <div style='color:#8b949e;margin-top:8px'>Set your filters above and click ▶ Scan</div>
    </div>
    """, unsafe_allow_html=True)
    st.stop()

# ── Process data ───────────────────────────────────────────────────────────────
df = st.session_state["df"].copy()
df["code"]    = df["code"].fillna("?").astype(str).str.strip().str.upper()
df["tx_type"] = df["code"].apply(lambda c: tx(c)[1])
df["tx_color"]= df["code"].apply(lambda c: tx(c)[2])
df["tx_badge"]= df["code"].apply(lambda c: tx(c)[0])
df["tx_cls"]  = df["code"].apply(lambda c: tx(c)[3])
df["ticker"]  = df["ticker"].fillna("").str.upper()
df["insider"] = df["insider"].fillna("Unknown")
df["title"]   = df["title"].fillna("Insider")
df["value"]   = pd.to_numeric(df["value"],  errors="coerce")
df["shares"]  = pd.to_numeric(df["shares"], errors="coerce").fillna(0)
df["tx_date"] = pd.to_datetime(df["tx_date"], errors="coerce")

# Filters
if min_val > 0:
    df = df[df["value"].fillna(0) >= min_val]
if role == "Officers only":
    df = df[df["is_officer"] == True]
elif role == "Directors only":
    df = df[df["is_director"] == True]
elif role == "10%+ Owners":
    df = df[df["title"].str.contains("10%", na=False)]

buys  = df[df["tx_type"] == "buy"]
sells = df[df["tx_type"] == "sell"]
buy_val  = buys["value"].sum()
sell_val = sells["value"].sum()
net_val  = buy_val - sell_val
n_tickers = df[df["ticker"] != ""]["ticker"].nunique()

# ── Content ────────────────────────────────────────────────────────────────────
st.markdown('<div class="content">', unsafe_allow_html=True)

# ── Stat cards ─────────────────────────────────────────────────────────────────
net_color = "green" if net_val >= 0 else "red"
net_arrow = "↑" if net_val >= 0 else "↓"
st.markdown(f"""
<div class="stats-row">
  <div class="stat-card green">
    <div class="stat-label">Open Market Buys</div>
    <div class="stat-value">{len(buys)}</div>
    <div class="stat-sub" style="color:#3fb950">{fmtv(buy_val)} total value</div>
  </div>
  <div class="stat-card red">
    <div class="stat-label">Open Market Sells</div>
    <div class="stat-value">{len(sells)}</div>
    <div class="stat-sub" style="color:#f85149">{fmtv(sell_val)} total value</div>
  </div>
  <div class="stat-card {net_color}">
    <div class="stat-label">Net Insider Flow</div>
    <div class="stat-value">{fmtv(abs(net_val))}</div>
    <div class="stat-sub" style="color:{'#3fb950' if net_val>=0 else '#f85149'}">{net_arrow} {'Buyers' if net_val>=0 else 'Sellers'} dominant</div>
  </div>
  <div class="stat-card blue">
    <div class="stat-label">Active Tickers</div>
    <div class="stat-value">{n_tickers}</div>
    <div class="stat-sub">{df['insider'].nunique()} unique insiders</div>
  </div>
  <div class="stat-card orange">
    <div class="stat-label">Transactions</div>
    <div class="stat-value">{len(df):,}</div>
    <div class="stat-sub">Last {days} days · {max_filings} filings scanned</div>
  </div>
</div>
""", unsafe_allow_html=True)

# ── Flow chart ─────────────────────────────────────────────────────────────────
flow_df = df[df["tx_type"].isin(["buy","sell"])].copy()
flow_df["date_only"] = flow_df["tx_date"].dt.date
daily = flow_df.groupby(["date_only","tx_type"])["value"].sum().reset_index()
buy_d  = daily[daily["tx_type"]=="buy"].rename(columns={"value":"bv"})
sell_d = daily[daily["tx_type"]=="sell"].rename(columns={"value":"sv"})
merged = pd.merge(buy_d[["date_only","bv"]], sell_d[["date_only","sv"]], on="date_only", how="outer").fillna(0).sort_values("date_only")

if not merged.empty:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=merged["date_only"], y=merged["bv"],  name="Buys",  marker_color="#3fb950", opacity=.85))
    fig.add_trace(go.Bar(x=merged["date_only"], y=-merged["sv"], name="Sells", marker_color="#f85149", opacity=.85))
    fig.update_layout(
        barmode="group", height=200,
        plot_bgcolor="#06080d", paper_bgcolor="#0d1117",
        font=dict(color="#8b949e", size=10, family="Inter"),
        legend=dict(bgcolor="#0d1117", bordercolor="#21262d", orientation="h", y=1.1, x=0),
        xaxis=dict(gridcolor="#21262d", showgrid=True),
        yaxis=dict(gridcolor="#21262d", tickprefix="$", tickformat=".2s"),
        margin=dict(l=0, r=0, t=0, b=0),
    )
    st.plotly_chart(fig, use_container_width=True)

st.markdown("")

# ── Three columns: buyers / sellers / hottest tickers ─────────────────────────
c1, c2, c3 = st.columns([1, 1, 1])

with c1:
    st.markdown('<div class="section-hdr">🟢 Top Open Market Buyers</div>', unsafe_allow_html=True)
    if not buys.empty:
        lead = (buys.dropna(subset=["value"])
                .groupby(["ticker","insider","title"])
                .agg(v=("value","sum"), n=("value","count"), d=("tx_date","max"))
                .reset_index().sort_values("v", ascending=False).head(12))
        for _, r in lead.iterrows():
            chip = f'<span class="chip">{r["ticker"]}</span>' if r["ticker"] else ""
            date_s = r["d"].strftime("%b %d") if pd.notna(r["d"]) else ""
            st.markdown(f"""
            <div class="lead-item buy">
              <div>{chip}<span class="lead-name">{r["insider"]}</span>
                <div class="lead-meta">{r["title"]} · {r["n"]} trade{"s" if r["n"]>1 else ""} · {date_s}</div>
              </div>
              <div class="lead-val green">{fmtv(r["v"])}</div>
            </div>""", unsafe_allow_html=True)
    else:
        st.markdown('<div style="color:#484f58;font-size:12px;padding:20px 0">No open market buys in window</div>', unsafe_allow_html=True)

with c2:
    st.markdown('<div class="section-hdr">🔴 Top Open Market Sellers</div>', unsafe_allow_html=True)
    if not sells.empty:
        lead = (sells.dropna(subset=["value"])
                .groupby(["ticker","insider","title"])
                .agg(v=("value","sum"), n=("value","count"), d=("tx_date","max"))
                .reset_index().sort_values("v", ascending=False).head(12))
        for _, r in lead.iterrows():
            chip = f'<span class="chip">{r["ticker"]}</span>' if r["ticker"] else ""
            date_s = r["d"].strftime("%b %d") if pd.notna(r["d"]) else ""
            st.markdown(f"""
            <div class="lead-item sell">
              <div>{chip}<span class="lead-name">{r["insider"]}</span>
                <div class="lead-meta">{r["title"]} · {r["n"]} trade{"s" if r["n"]>1 else ""} · {date_s}</div>
              </div>
              <div class="lead-val red">{fmtv(r["v"])}</div>
            </div>""", unsafe_allow_html=True)
    else:
        st.markdown('<div style="color:#484f58;font-size:12px;padding:20px 0">No open market sells in window</div>', unsafe_allow_html=True)

with c3:
    st.markdown('<div class="section-hdr">📊 Hottest Tickers — Net Buying</div>', unsafe_allow_html=True)
    ta = (df[df["ticker"] != ""].groupby("ticker")
          .apply(lambda g: pd.Series({
              "buy":  g.loc[g["tx_type"]=="buy",  "value"].sum(),
              "sell": g.loc[g["tx_type"]=="sell", "value"].sum(),
          }), include_groups=False)
          .reset_index())
    ta["net"] = ta["buy"] - ta["sell"]
    ta = ta.sort_values("net", ascending=False).head(20)
    max_abs = ta["net"].abs().max() or 1
    for _, r in ta.iterrows():
        net = r["net"]
        color = "#3fb950" if net >= 0 else "#f85149"
        arrow = "▲" if net >= 0 else "▼"
        bar_w = int(abs(net) / max_abs * 80)
        st.markdown(f"""
        <div class="ticker-row">
          <div style="display:flex;align-items:center;gap:6px">
            <span class="chip">{r["ticker"]}</span>
            <div class="ticker-bar" style="width:{bar_w}px;background:{color}"></div>
          </div>
          <span style="color:{color};font-weight:700;font-size:12px">{arrow} {fmtv(abs(net))}</span>
        </div>""", unsafe_allow_html=True)

st.markdown("")
st.divider()

# ── Whale Watch + Signal Guide ─────────────────────────────────────────────────
w1, w2 = st.columns([2, 1])

with w1:
    st.markdown('<div class="section-hdr">🐋 Whale Watch — Biggest Single Transactions</div>', unsafe_allow_html=True)
    whales = df[df["tx_type"].isin(["buy","sell"])].dropna(subset=["value"]).nlargest(10, "value")
    if not whales.empty:
        for _, r in whales.iterrows():
            chip   = f'<span class="chip">{r["ticker"]}</span>' if r["ticker"] else ""
            cls    = "badge-buy" if r["tx_type"]=="buy" else "badge-sell"
            label  = "BUY" if r["tx_type"]=="buy" else "SELL"
            color  = "#3fb950" if r["tx_type"]=="buy" else "#f85149"
            date_s = r["tx_date"].strftime("%b %d, %Y") if pd.notna(r["tx_date"]) else "—"
            st.markdown(f"""
            <div class="whale-row">
              <span class="whale-badge {cls}">{label}</span>
              {chip}
              <div style="flex:1">
                <span style="color:#e6edf3;font-weight:600;font-size:13px">{r["insider"]}</span>
                <span style="color:#8b949e;font-size:11px"> · {r["title"]}</span>
              </div>
              <div style="text-align:right">
                <div style="color:{color};font-weight:800;font-size:14px">{fmtv(r["value"])}</div>
                <div style="color:#484f58;font-size:10px">{fmts(r["shares"])} shares · {date_s}</div>
              </div>
            </div>""", unsafe_allow_html=True)

with w2:
    st.markdown('<div class="section-hdr">📖 Signal Guide</div>', unsafe_allow_html=True)
    st.markdown("""
    <div class="info-box">
      <p>
        <strong>Form 4</strong> must be filed within 2 business days of any insider transaction. It's the closest thing to real-time intel on C-suite conviction.<br><br>
        <strong style="color:#3fb950">🟢 Open Market Buy (P)</strong><br>
        Insider bought with their own money. The strongest signal — no obligation, pure conviction.<br><br>
        <strong style="color:#f85149">🔴 Open Market Sell (S)</strong><br>
        Could be diversification, taxes, or concern. Context matters — is it clustered before earnings?<br><br>
        <strong style="color:#8b949e">⚙️ 10b5-1 / Automated</strong><br>
        Pre-scheduled plans. Lower signal — set up months ago, not a current view.<br><br>
        <strong style="color:#58a6ff">🔵 Grant / Award (A)</strong><br>
        Company-granted shares. Not their own money — filter these out when reading conviction.<br><br>
        <a href="https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&type=4" target="_blank" style="color:#58a6ff;font-size:11px">→ View raw filings on SEC.gov</a>
      </p>
    </div>
    """, unsafe_allow_html=True)

st.divider()

# ── Full feed ──────────────────────────────────────────────────────────────────
st.markdown('<div class="section-hdr">📋 Full Transaction Feed</div>', unsafe_allow_html=True)

fc1, fc2 = st.columns([2, 3])
with fc1:
    search = st.text_input("", placeholder="Search ticker or insider name...", label_visibility="collapsed")
with fc2:
    type_filter = st.multiselect("", df["tx_badge"].unique().tolist(), default=df["tx_badge"].unique().tolist(), label_visibility="collapsed")

feed = df.copy()
if search:
    feed = feed[feed["ticker"].str.contains(search.upper(), na=False) | feed["insider"].str.contains(search, case=False, na=False)]
feed = feed[feed["tx_badge"].isin(type_filter)]
feed = feed.sort_values("tx_date", ascending=False)

disp = feed[["tx_date","ticker","insider","title","tx_badge","shares","price","value"]].copy()
disp.columns = ["Date","Ticker","Insider","Title","Type","Shares","Price","Value"]
disp["Date"]   = pd.to_datetime(disp["Date"]).dt.strftime("%b %d, %Y")
disp["Shares"] = disp["Shares"].apply(fmts)
disp["Price"]  = disp["Price"].apply(lambda x: f"${float(x):,.2f}" if pd.notna(x) and x else "—")
disp["Value"]  = disp["Value"].apply(fmtv)

st.dataframe(disp, use_container_width=True, hide_index=True, height=420)

# ── Footer ─────────────────────────────────────────────────────────────────────
st.markdown(f"""
<div style="text-align:center;padding:24px 0 12px;color:#484f58;font-size:11px">
  Data sourced live from <a href="https://www.sec.gov" style="color:#58a6ff" target="_blank">SEC EDGAR</a> Form 4 filings
  via <a href="https://github.com/dgunning/edgartools" style="color:#58a6ff" target="_blank">edgartools</a>.
  Not financial advice. &nbsp;·&nbsp; Last scan: {datetime.now().strftime("%b %d, %Y %H:%M")} MDT
</div>
""", unsafe_allow_html=True)

st.markdown('</div>', unsafe_allow_html=True)
