"""PrepShots Creator Program Dashboard (Streamlit version).

Reads the same Google Sheet as the Looker Studio report and shows:
  - KPI cards (views, IG posts, creators, engagement rate)
  - Leaderboards: who posted the most, who got the most views
  - Posts vs target, weekly views, daily IG vs FB views
  - A reel-level table with links

Data source (first one that exists wins):
  1. Streamlit secret / env var  SHEET_CSV_URL  (a Google Sheet CSV link)
  2. A CSV uploaded in the sidebar
"""

import io
import os
import re

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

BLUE = "#1F5BF5"
NAVY = "#0E2A8C"
LIGHT_BLUE = "#5FA8FF"
ORANGE = "#F59E0B"
TEAL = "#00B8D9"
PALETTE = [BLUE, ORANGE, NAVY, LIGHT_BLUE, TEAL, "#8B5CF6", "#10B981", "#EF4444"]

st.set_page_config(
    page_title="PrepShots Creator Program Dashboard",
    page_icon="🏆",
    layout="wide",
)

# --------------------------------------------------------------------------
# Styling
# --------------------------------------------------------------------------
st.markdown(
    f"""
    <style>
      .stApp {{ background: #EAF0FB; }}
      header[data-testid="stHeader"] {{ background: transparent; }}
      .block-container {{ padding-top: 1.5rem; max-width: 1250px; }}
      h1, h2, h3, h4, p, label, span, div {{ font-family: 'Roboto', 'Segoe UI', sans-serif; }}
      div[data-testid="stMetric"] {{
        background: #fff; border-radius: 14px; padding: 14px 18px;
        box-shadow: 0 2px 8px rgba(20, 40, 100, .12);
      }}
      div[data-testid="stMetricLabel"] p {{ color: #5b6475; font-size: .95rem; }}
      div[data-testid="stMetricValue"] {{ color: #1c2333; }}
      .card {{
        background: #fff; border-radius: 14px; padding: 16px 18px 8px 18px;
        box-shadow: 0 2px 8px rgba(20, 40, 100, .12); margin-bottom: 14px;
      }}
      .card h4 {{ margin: 0 0 8px 0; color: #1c2333; font-size: 1.05rem; }}
      .lb-row {{
        display: flex; align-items: center; gap: 10px; padding: 7px 0;
        border-bottom: 1px solid #eef1f7;
      }}
      .lb-row:last-child {{ border-bottom: none; }}
      .lb-rank {{ width: 30px; font-size: 1.15rem; text-align: center; }}
      .lb-name {{ width: 110px; font-weight: 600; color: #1c2333; }}
      .lb-bar-wrap {{ flex: 1; background: #eef3ff; border-radius: 8px; height: 20px; }}
      .lb-bar {{ background: linear-gradient(90deg, {BLUE}, {LIGHT_BLUE});
                 height: 20px; border-radius: 8px; }}
      .lb-val {{ width: 80px; text-align: right; font-weight: 700; color: {NAVY}; }}
      .title-bar {{ display: flex; align-items: center; gap: 14px; margin-bottom: 6px; }}
      .title-bar h1 {{ margin: 0; font-size: 1.9rem; color: #1c2333; }}
      .brand {{ color: {BLUE}; font-weight: 800; font-size: 1.6rem; }}
    </style>
    """,
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------
# Canonical column name -> spellings we accept (compared lower-case, no spaces)
ALIASES = {
    "Creator": ["creator", "creatorname", "influencer", "name"],
    "Date": ["date", "posteddate", "postdate"],
    "Week": ["week"],
    "IG Post": ["igpost", "igposts", "instagrampost"],
    "FB Post": ["fbpost", "fbposts", "facebookpost"],
    "Posted IG": ["postedig"],
    "Posted FB": ["postedfb"],
    "IG Views": ["igviews", "instagramviews"],
    "FB Views": ["fbviews", "facebookviews"],
    "Total Views": ["totalviews", "views"],
    "Likes": ["likes", "iglikes"],
    "Comments": ["comments", "igcomments"],
    "Shares": ["shares"],
    "Saves": ["saves"],
    "FB Likes": ["fblikes"],
    "FB Comments": ["fbcomments"],
    "Engagement": ["engagement"],
    "IG Link": ["iglink", "link", "reellink"],
    "Reel Title": ["reeltitle", "title"],
    "Reel Type": ["reeltype", "type"],
    "Keywords": ["keywords"],
    "Remarks": ["remarks"],
    "Target 30": ["target30", "target"],
}
NUMERIC = [
    "IG Post", "FB Post", "IG Views", "FB Views", "Total Views", "Likes",
    "Comments", "Shares", "Saves", "FB Likes", "FB Comments", "Engagement",
    "Target 30",
]


def _key(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def normalise(df: pd.DataFrame) -> pd.DataFrame:
    lookup = {}
    for canon, names in ALIASES.items():
        for n in names:
            lookup[n] = canon
    rename = {}
    for col in df.columns:
        canon = lookup.get(_key(col))
        if canon and canon not in rename.values():
            rename[col] = canon
    df = df.rename(columns=rename)

    for col in NUMERIC:
        if col in df.columns:
            df[col] = pd.to_numeric(
                df[col].astype(str).str.replace(r"[,%\s]", "", regex=True),
                errors="coerce",
            )
    if "Date" in df.columns:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce", dayfirst=True)
    if "Creator" in df.columns:
        df["Creator"] = df["Creator"].astype(str).str.strip()
        df = df[df["Creator"].ne("") & df["Creator"].str.lower().ne("nan")]

    # Posts: use the IG Post column if there is one, otherwise infer it
    if "IG Post" not in df.columns:
        if "Posted IG" in df.columns:
            df["IG Post"] = df["Posted IG"].astype(str).str.strip().str.lower().isin(
                ["1", "yes", "y", "true", "posted", "done"]
            ).astype(int)
        elif "IG Link" in df.columns:
            df["IG Link"] = df["IG Link"].fillna("").astype(str)
            df["IG Post"] = df["IG Link"].str.startswith("http").astype(int)
    for col in ["IG Post", "FB Post", "IG Views", "FB Views"]:
        if col not in df.columns:
            df[col] = 0
        df[col] = df[col].fillna(0)
    if "Total Views" not in df.columns or df["Total Views"].isna().all():
        df["Total Views"] = df["IG Views"] + df["FB Views"]
    df["Total Views"] = df["Total Views"].fillna(df["IG Views"] + df["FB Views"])

    for col in ["Likes", "Comments", "Shares", "Saves"]:
        if col not in df.columns:
            df[col] = 0
        df[col] = df[col].fillna(0)

    if "Week" not in df.columns and "Date" in df.columns:
        iso = df["Date"].dt.isocalendar().week
        df["Week"] = "Wk " + iso.astype("Int64").astype(str)
    elif "Week" in df.columns:
        df["Week"] = df["Week"].astype(str)
    if "Week" in df.columns:
        # sheet stores 1, 2 ... ; show as "Week 1", "Week 2" like Looker
        df["Week"] = df["Week"].str.replace(r"\.0$", "", regex=True)
        df["Week"] = df["Week"].where(~df["Week"].str.fullmatch(r"\d+"), "Week " + df["Week"])
    return df.reset_index(drop=True)


@st.cache_data(ttl=300, show_spinner="Loading data from Google Sheets...")
def load_url(url: str) -> pd.DataFrame:
    return normalise(pd.read_csv(url))


def get_data():
    try:
        url = st.secrets.get("SHEET_CSV_URL", "")
    except Exception:  # no secrets file (e.g. first local run)
        url = ""
    url = url or os.environ.get("SHEET_CSV_URL", "")
    with st.sidebar:
        st.markdown("### Data")
        if url:
            if st.button("🔄 Refresh data now"):
                load_url.clear()
            st.caption("Live from Google Sheets · refreshes every 5 min")
        up = st.file_uploader("…or upload a CSV export", type="csv")
    if up is not None:
        return normalise(pd.read_csv(io.BytesIO(up.getvalue())))
    if url:
        return load_url(url)
    st.info(
        "No data source yet. Add `SHEET_CSV_URL` in Streamlit secrets "
        "(see README) or upload a CSV in the sidebar."
    )
    st.stop()


# --------------------------------------------------------------------------
# Page
# --------------------------------------------------------------------------
df_all = get_data()
if "Creator" not in df_all.columns:
    st.error("Couldn't find a 'Creator' column in the sheet. Check the header row.")
    st.stop()

st.markdown(
    '<div class="title-bar"><span class="brand">PrepShots</span>'
    "<h1>Creator Program Dashboard</h1></div>",
    unsafe_allow_html=True,
)

# ---- Filters
with st.sidebar:
    st.markdown("### Filters")
    df = df_all
    if "Date" in df.columns and df["Date"].notna().any():
        dmin, dmax = df["Date"].min().date(), df["Date"].max().date()
        picked = st.date_input("Date range", (dmin, dmax), min_value=dmin, max_value=dmax)
        if isinstance(picked, tuple) and len(picked) == 2:
            df = df[(df["Date"].dt.date >= picked[0]) & (df["Date"].dt.date <= picked[1])]
    creators = sorted(df_all["Creator"].unique())
    sel_creators = st.multiselect("Creator", creators, default=creators)
    df = df[df["Creator"].isin(sel_creators)]
    if "Week" in df.columns:
        weeks = sorted(df_all["Week"].unique())
        sel_weeks = st.multiselect("Week", weeks, default=weeks)
        df = df[df["Week"].isin(sel_weeks)]

if df.empty:
    st.warning("No rows match these filters.")
    st.stop()

# ---- KPIs
total_views = float(df["Total Views"].sum())
ig_posts = int(df["IG Post"].sum())
n_creators = df["Creator"].nunique()
interactions = float(df[["Likes", "Comments", "Shares", "Saves"]].sum().sum())
ig_views = float(df["IG Views"].sum())
eng_rate = interactions / ig_views * 100 if ig_views else 0.0

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Views", f"{total_views:,.0f}")
k2.metric("IG Posts", f"{ig_posts:,}")
k3.metric("Creators", n_creators)
k4.metric("Engagement Rate", f"{eng_rate:.2f}%")

# ---- Leaderboards
by_creator = (
    df.groupby("Creator")
    .agg(posts=("IG Post", "sum"), views=("Total Views", "sum"), ig_views=("IG Views", "sum"))
    .reset_index()
)


def leaderboard(title: str, col: str, fmt: str):
    data = by_creator.sort_values(col, ascending=False)
    top = float(data[col].max()) or 1.0
    medals = ["🥇", "🥈", "🥉"]
    rows = ""
    for i, r in enumerate(data.itertuples(index=False)):
        val = getattr(r, col)
        rank = medals[i] if i < 3 else f"{i + 1}."
        width = max(val / top * 100, 2)
        rows += (
            f'<div class="lb-row"><div class="lb-rank">{rank}</div>'
            f'<div class="lb-name">{r.Creator}</div>'
            f'<div class="lb-bar-wrap"><div class="lb-bar" style="width:{width:.0f}%"></div></div>'
            f'<div class="lb-val">{fmt.format(val)}</div></div>'
        )
    st.markdown(f'<div class="card"><h4>🏆 {title}</h4>{rows}</div>', unsafe_allow_html=True)


c1, c2 = st.columns(2)
with c1:
    leaderboard("Leaderboard: Most Posts", "posts", "{:,.0f}")
with c2:
    leaderboard("Leaderboard: Most Views", "views", "{:,.0f}")


# ---- Charts
def style(fig, h=340):
    fig.update_layout(
        height=h, margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Roboto, Segoe UI, sans-serif"),
        legend=dict(orientation="h", y=1.12),
    )
    fig.update_yaxes(gridcolor="#e8ecf5")
    return fig


target = df["Target 30"].max() if "Target 30" in df.columns and df["Target 30"].notna().any() else 30
ordered = by_creator.sort_values("posts", ascending=False)

c3, c4 = st.columns(2)
with c3:
    st.markdown('<div class="card"><h4>IG posts vs target</h4>', unsafe_allow_html=True)
    fig = go.Figure()
    fig.add_bar(x=ordered["Creator"], y=ordered["posts"], name="IG Post", marker_color=BLUE)
    fig.add_bar(x=ordered["Creator"], y=[target] * len(ordered), name=f"Target {target:.0f}",
                marker_color=ORANGE)
    fig.update_layout(barmode="group")
    st.plotly_chart(style(fig), width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

with c4:
    st.markdown('<div class="card"><h4>Views by week</h4>', unsafe_allow_html=True)
    wk = df.groupby(["Week", "Creator"])["Total Views"].sum().reset_index()
    week_order = sorted(wk["Week"].unique())
    fig = go.Figure()
    for i, name in enumerate(sorted(wk["Creator"].unique())):
        sub = wk[wk["Creator"] == name]
        fig.add_bar(x=sub["Week"], y=sub["Total Views"], name=name,
                    marker_color=PALETTE[i % len(PALETTE)])
    fig.update_layout(barmode="stack", xaxis=dict(categoryorder="array", categoryarray=week_order))
    st.plotly_chart(style(fig), width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

if "Date" in df.columns and df["Date"].notna().any():
    st.markdown('<div class="card"><h4>Daily IG vs FB views</h4>', unsafe_allow_html=True)
    daily = df.groupby(df["Date"].dt.date)[["IG Views", "FB Views"]].sum().reset_index()
    fig = go.Figure()
    fig.add_scatter(x=daily["Date"], y=daily["IG Views"], name="IG Views",
                    mode="lines+markers", line=dict(color=BLUE, width=3))
    fig.add_scatter(x=daily["Date"], y=daily["FB Views"], name="FB Views",
                    mode="lines+markers", line=dict(color=ORANGE, width=3))
    st.plotly_chart(style(fig, 300), width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

# ---- Reel table
st.markdown('<div class="card"><h4>All reels</h4>', unsafe_allow_html=True)
cols = [c for c in ["Creator", "Date", "Reel Title", "IG Link", "IG Views", "FB Views",
                    "Likes", "Comments", "Shares", "Saves"] if c in df.columns]
table = df[df["IG Post"] > 0][cols].sort_values("IG Views", ascending=False)  # posted reels only
config = {}
if "IG Link" in table.columns:
    config["IG Link"] = st.column_config.LinkColumn("IG Link", display_text="Open ↗")
if "Date" in table.columns:
    config["Date"] = st.column_config.DateColumn("Date", format="DD MMM YYYY")
st.dataframe(table, width="stretch", hide_index=True, column_config=config, height=380)
st.download_button("⬇️ Download filtered data (CSV)", table.to_csv(index=False).encode(),
                   "prepshots_creator_data.csv", "text/csv")
st.markdown("</div>", unsafe_allow_html=True)
