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
LOGO = "data:image/png;base64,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"  # PrepShots logo (embedded, so the app has no external image dependency)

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
      section[data-testid="stSidebar"] {{ background: linear-gradient(180deg, {BLUE} 0%, {NAVY} 100%); }}
      section[data-testid="stSidebar"] h3,
      section[data-testid="stSidebar"] label,
      section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {{ color: #fff !important; }}
      section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button,
      section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] svg {{ color: #fff !important; }}
      section[data-testid="stSidebar"] [data-baseweb="input"],
      section[data-testid="stSidebar"] [data-baseweb="select"] > div,
      section[data-testid="stSidebar"] [data-testid="stDateInputField"],
      section[data-testid="stSidebar"] [data-testid="stMultiSelect"] [role="group"] {{
        background: #fff !important; border-radius: 10px;
      }}
      section[data-testid="stSidebar"] span[data-baseweb="tag"],
      section[data-testid="stSidebar"] [data-tag] {{ background: {BLUE} !important; color: #fff !important; }}
      section[data-testid="stSidebar"] span[data-baseweb="tag"] *,
      section[data-testid="stSidebar"] [data-tag] * {{ color: #fff !important; fill: #fff !important; }}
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
      .lb-sel {{ background: #EAF0FB; border-radius: 8px; }}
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
    if url:
        return load_url(url)
    st.info(
        "No data source yet. Add `SHEET_CSV_URL` in Streamlit secrets "
        "(see README)."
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
    f'<div class="title-bar"><img src="{LOGO}" alt="PrepShots" style="height:44px">'
    "<h1>Creator Program Dashboard</h1></div>",
    unsafe_allow_html=True,
)

# ---- Filters (empty Creator / Week = everyone, i.e. the overall view)
creators = sorted(df_all["Creator"].unique())
weeks = sorted(df_all["Week"].unique()) if "Week" in df_all.columns else []
has_date = "Date" in df_all.columns and df_all["Date"].notna().any()
if has_date:
    dmin, dmax = df_all["Date"].min().date(), df_all["Date"].max().date()


def reset_filters():
    st.session_state["f_creators"] = []
    st.session_state["f_weeks"] = []
    if has_date:
        st.session_state["f_dates"] = (dmin, dmax)


with st.sidebar:
    st.markdown("### 🔎 Filters")
    df_dw = df_all  # after date + week filters: used by the leaderboards
    if has_date:
        picked = st.date_input("Date range", (dmin, dmax), min_value=dmin, max_value=dmax,
                               key="f_dates")
        if isinstance(picked, tuple) and len(picked) == 2:
            df_dw = df_dw[(df_dw["Date"].dt.date >= picked[0]) & (df_dw["Date"].dt.date <= picked[1])]
    sel_creators = st.multiselect("Creator", creators, key="f_creators", placeholder="All creators")
    if weeks:
        sel_weeks = st.multiselect("Week", weeks, key="f_weeks", placeholder="All weeks")
        if sel_weeks:
            df_dw = df_dw[df_dw["Week"].isin(sel_weeks)]
    st.button("✖ Clear filters", on_click=reset_filters, width="stretch")

df = df_dw[df_dw["Creator"].isin(sel_creators)] if sel_creators else df_dw

if df.empty:
    st.warning("No rows match these filters.")
    st.stop()

scope = ", ".join(sel_creators) if sel_creators else f"all {df['Creator'].nunique()} creators"
st.caption(f"Showing: **{scope}**")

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
    df_dw.groupby("Creator")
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
        hl = " lb-sel" if r.Creator in sel_creators else ""
        rows += (
            f'<div class="lb-row{hl}"><div class="lb-rank">{rank}</div>'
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
chart_src = by_creator[by_creator["Creator"].isin(sel_creators)] if sel_creators else by_creator
ordered = chart_src.sort_values("posts", ascending=False)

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
