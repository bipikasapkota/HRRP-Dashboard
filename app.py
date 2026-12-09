"""
HRRP Hospital Readmission & Penalty Dashboard
Research question: Do hospitals facing greater financial penalties under HRRP
show better readmission performance in subsequent years?
 
Run:  streamlit run app.py
Data: "Hospital Data.xlsx" in the same folder (or upload it from the sidebar).
Theme: dark theme is set in .streamlit/config.toml
"""
from pathlib import Path
 
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st
 
import hrrp_data as H
 
# --------------------------------------------------------------------------
# Page setup, dark colour palette
# --------------------------------------------------------------------------
st.set_page_config(page_title="HRRP Penalty & Readmission Dashboard",
                   page_icon="🏥", layout="wide")
 
BG, CARD, BORDER, TEXT, MUTED = "#061A30", "#12355B", "#1F4A78", "#FFFFFF", "#C9D8EA"
BLUE, AMBER, GREEN, RED, SLATE = "#1E9BF0", "#F5C542", "#2ECC71", "#FF6B6B", "#7F9BBD"
GROUP_COLORS = {"None": "#7F9BBD", "Low (0-0.5%)": "#1E9BF0",
                "Medium (0.5-1%)": "#5BC0FF", "High (>1%)": "#B3E0FF"}
PERIOD_COLORS = {"Period 1": "#7F9BBD", "Period 2": BLUE}
TWO_COLORS = [BLUE, "#4DD0E1"]
STATUS_COLORS = {"Penalized in Period 1": BLUE, "Not penalized in Period 1": SLATE}
 
# Plotly dark template that matches the app
pio.templates["hrrp_dark"] = go.layout.Template(pio.templates["plotly_dark"])
pio.templates["hrrp_dark"].layout.update(
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color=TEXT, size=13), title=dict(font=dict(size=16, color=TEXT)),
    legend=dict(font=dict(color=TEXT)),
    xaxis=dict(gridcolor="#143A61", zerolinecolor="#2A5C8F", tickfont=dict(color=MUTED),
               title=dict(font=dict(color=TEXT))),
    yaxis=dict(gridcolor="#143A61", zerolinecolor="#2A5C8F", tickfont=dict(color=MUTED),
               title=dict(font=dict(color=TEXT))),
    colorway=[BLUE, "#4DD0E1", "#5BC0FF", GREEN, AMBER, RED])
pio.templates.default = "hrrp_dark"
 
st.markdown(f"""
<style>
div[data-testid="stMetric"] {{background:{CARD};border:1px solid {BORDER};
    border-radius:8px;padding:12px 16px;box-shadow:0 2px 6px rgba(0,0,0,0.35);}}
div[data-testid="stMetricLabel"] p {{font-size:0.95rem;font-weight:600;color:{MUTED} !important;}}
div[data-testid="stMetricValue"] {{color:#FFFFFF !important;font-weight:700;}}
/* Force dark background everywhere, even if the light theme is selected */
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{background-color:{BG} !important;}}
[data-testid="stHeader"] {{background-color:{BG} !important;}}
section[data-testid="stSidebar"], section[data-testid="stSidebar"] > div {{background:linear-gradient(180deg,#0E3563,#0A2445) !important;}}
.stApp, .stApp p, .stApp li, .stApp label, .stApp span {{color:{TEXT};}}
div[data-baseweb="select"] > div {{background-color:{CARD} !important;border-color:{BORDER} !important;}}
div[data-baseweb="select"] * {{color:{TEXT} !important;}}
div[data-baseweb="popover"] ul, div[data-baseweb="popover"] li {{background-color:{CARD} !important;color:{TEXT} !important;}}
span[data-baseweb="tag"] {{background-color:{BLUE} !important;}}
div[data-testid="stExpander"] details {{background-color:{CARD} !important;border-color:{BORDER} !important;}}
div[role="radiogroup"] label p {{color:{TEXT} !important;}}
hr {{border-color:{BORDER} !important;}}
h1, h2, h3, h4, h5 {{color:#FFFFFF !important;}}
button[data-baseweb="tab"] p {{color:{TEXT} !important;font-size:1rem;font-weight:600;}}
button[data-baseweb="tab"][aria-selected="true"] p {{color:{AMBER} !important;}}
section[data-testid="stSidebar"] * {{color:{TEXT};}}
div[data-testid="stExpander"] summary p {{color:#FFFFFF !important;font-weight:600;}}
.rq {{background:linear-gradient(90deg,#12355B,#0B2746);border-left:6px solid {AMBER};
    border-radius:10px;padding:14px 18px;margin:4px 0 14px 0;font-size:1.15rem;color:{TEXT};}}
.rq b {{color:{AMBER};}}
.insight {{background:#0B2A3F;border-left:5px solid {GREEN};padding:10px 14px;
    border-radius:8px;margin:6px 0 16px 0;color:{TEXT};}}
.caution {{background:#2B2614;border-left:5px solid {AMBER};padding:10px 14px;
    border-radius:8px;margin:6px 0 16px 0;color:{TEXT};}}
.note {{color:{MUTED};font-size:0.85rem;margin-top:-6px;}}
.kpi-section {{color:{AMBER};font-size:0.8rem;font-weight:700;letter-spacing:0.08em;
    text-transform:uppercase;margin:18px 0 8px 2px;}}
.kpi-grid {{display:grid;gap:14px;margin-bottom:6px;}}
.kpi-card {{background:{CARD};border:1px solid {BORDER};border-top:3px solid {BLUE};
    border-radius:10px;padding:14px 16px;min-height:118px;box-shadow:0 2px 8px rgba(0,0,0,0.35);
    display:flex;flex-direction:column;justify-content:space-between;}}
.kpi-label {{color:{MUTED};font-size:0.88rem;font-weight:600;line-height:1.25;}}
.kpi-value {{color:#FFFFFF;font-size:1.9rem;font-weight:700;line-height:1.2;margin-top:6px;}}
.kpi-sub {{display:inline-block;align-self:flex-start;margin-top:8px;padding:2px 10px;
    border:1px solid;border-radius:999px;background:rgba(0,0,0,0.25);
    font-size:0.82rem;font-weight:600;}}
</style>""", unsafe_allow_html=True)
 
 
def kpi_row(cards):
    """cards: list of dicts with icon, label, value, and optional sub + tone (good/bad/neutral)."""
    tone_col = {"good": GREEN, "bad": RED, "neutral": MUTED}
    html = f'<div class="kpi-grid" style="grid-template-columns:repeat({len(cards)},1fr);">'
    for c in cards:
        sub = ""
        if c.get("sub"):
            col = tone_col.get(c.get("tone", "neutral"), MUTED)
            sub = (f'<div class="kpi-sub" style="color:{col};border-color:{col}55;">'
                   f'{c["sub"]}</div>')
        html += (f'<div class="kpi-card"><div class="kpi-label">{c.get("icon", "")} '
                 f'{c["label"]}</div><div class="kpi-value">{c["value"]}</div>{sub}</div>')
    st.markdown(html + "</div>", unsafe_allow_html=True)
 
 
def section(title):
    st.markdown(f'<div class="kpi-section">{title}</div>', unsafe_allow_html=True)
 
 
def insight(text):
    st.markdown(f'<div class="insight">💡 {text}</div>', unsafe_allow_html=True)
 
 
def caution(text):
    st.markdown(f'<div class="caution">⚠️ {text}</div>', unsafe_allow_html=True)
 
 
def note(text):
    st.markdown(f'<div class="note">{text}</div>', unsafe_allow_html=True)
 
 
def show(fig, height=380):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=60, b=10),
                      legend_title_text="", title_font=dict(color=TEXT, size=16),
                      font=dict(color=TEXT))
    st.plotly_chart(fig, use_container_width=True, theme=None)
 
 
def pct(x, d=1):
    return "–" if pd.isna(x) else f"{x:.{d}f}%"
 
 
def num(x, d=3):
    return "–" if pd.isna(x) else f"{x:.{d}f}"
 
 
# Friendly axis labels (Period 1 / Period 2 instead of P1 / P2)
LABELS = {"Penalty P1 (%)": "Penalty, Period 1 (%)",
          "Penalty P2 (%)": "Penalty, Period 2 (%)",
          "ERR P1 Avg": "Average ERR, Period 1",
          "ERR P2 Avg": "Average ERR, Period 2",
          "ERR Improvement": "ERR improvement (Period 1 − Period 2)",
          "MSPB Score": "Spending score (MSPB, 1.00 = national average)",
          "Penalty Group": "Period 1 penalty group",
          "Rating Label": "Star rating",
          "Pct_Improved": "% of hospitals improved",
          "Improvement": "Avg ERR improvement"}
 
COND_LABELS = {0: "None", 1: "1 condition", 2: "2 conditions", 3: "3 conditions",
               4: "4 conditions", 5: "5 conditions", 6: "All 6"}
 
# --------------------------------------------------------------------------
# Load data
# --------------------------------------------------------------------------
@st.cache_data(show_spinner="Loading hospital data…")
def load(source):
    return H.prepare(H.load_raw(source))
 
 
default_file = Path(__file__).parent / "Hospital Data.xlsx"
st.sidebar.title("🏥 HRRP Dashboard")
if not default_file.exists():
    st.error("Data file 'Hospital Data.xlsx' was not found next to app.py.")
    st.stop()
data = load(str(default_file))
 
# --------------------------------------------------------------------------
# Sidebar filters
# --------------------------------------------------------------------------
st.sidebar.markdown("### Filters")
states = sorted(data["State"].dropna().unique())
f_state = st.sidebar.multiselect("State", states, placeholder="All states")
f_own = st.sidebar.multiselect("Ownership", ["Non-Government", "Government"],
                               placeholder="All")
f_er = st.sidebar.multiselect("Emergency services", ["Has ER", "No ER"], placeholder="All")
f_rating = st.sidebar.multiselect("Star rating", H.RATING_ORDER, placeholder="All")
f_group = st.sidebar.multiselect("Period 1 penalty group", H.GROUP_ORDER, placeholder="All")
 
d = data.copy()
if f_state:
    d = d[d["State"].isin(f_state)]
if f_own:
    d = d[d["Ownership"].isin(f_own)]
if f_er:
    d = d[d["Emergency"].isin(f_er)]
if f_rating:
    d = d[d["Rating Label"].isin(f_rating)]
if f_group:
    d = d[d["Penalty Group"].isin(f_group)]
a = H.analysis_sample(d)
 
st.sidebar.markdown("---")
st.sidebar.markdown(
    "**Period 1:** Jul 2016 – Jun 2019 (FY 2021 penalties)\n\n"
    "**Period 2:** Jul 2019 – Jun 2022 (FY 2024 penalties)\n\n"
    "**ERR improvement:** ERR Period 1 − ERR Period 2 (positive = better)")
 
if len(a) < 10:
    st.warning("Too few hospitals match these filters. Please widen your selection.")
    st.stop()
 
# --------------------------------------------------------------------------
# Header
# --------------------------------------------------------------------------
st.title("Hospital Readmission Performance & HRRP Penalty Dashboard")
st.markdown('<div class="rq"><b>Research question:</b> Do hospitals facing greater '
            'financial penalties under HRRP show better readmission performance in '
            'subsequent years?</div>', unsafe_allow_html=True)
with st.expander("📘 Key terms used in this dashboard"):
    st.markdown("""
- **ERR (Excess Readmission Ratio)** = a hospital's predicted readmission rate ÷ expected rate.
  **Above 1.00** = more readmissions than expected (worse). **Below 1.00** = better.
- **ERR improvement** = ERR in Period 1 − ERR in Period 2. **Positive = the hospital improved.**
- **Penalty** = % of Medicare base payments CMS took away under HRRP (maximum 3%).
- **Penalty groups:** None (0%), Low (0–0.5%), Medium (0.5–1%), High (above 1%).
- **Analysis sample** = hospitals with a Period 1 penalty value and ERR in both periods.
""")
 
tabs = st.tabs(["🏥 Overview", "🎯 Main Question", "⭐ Rating & Spending",
                "📋 Conditions Penalized & Ownership", "🩺 By Condition",
                "📝 Key Findings"])
 
# ==========================================================================
# TAB 1: OVERVIEW
# ==========================================================================
with tabs[0]:
    p1, p2 = a["Penalty P1 (%)"].mean(), a["Penalty P2 (%)"].mean()
    e1, e2 = a["ERR P1 Avg"].mean(), a["ERR P2 Avg"].mean()
    n1, n2 = a["Conditions Penalized P1"].mean(), a["Conditions Penalized P2"].mean()
    q1 = (a["Penalty P1 (%)"] > 0).mean() * 100
    q2 = (a["Penalty P2 (%)"] > 0).mean() * 100
 
    section("Hospital overview")
    kpi_row([
        {"icon": "🏥", "label": "Hospitals", "value": f"{len(d):,}",
         "sub": "In both CMS periods"},
        {"icon": "🔬", "label": "Analysis sample", "value": f"{len(a):,}",
         "sub": f"{len(a) / len(d) * 100:.0f}% of hospitals"},
        {"icon": "🏛️", "label": "Government-owned",
         "value": pct((d["Ownership"] == "Government").mean() * 100)},
        {"icon": "🏢", "label": "Non-government owned",
         "value": pct((d["Ownership"] == "Non-Government").mean() * 100)},
        {"icon": "🚑", "label": "Have emergency services",
         "value": pct((d["Emergency"] == "Has ER").mean() * 100)},
    ])
 
    section("HRRP penalties")
    kpi_row([
        {"icon": "💲", "label": "Avg penalty, Period 1", "value": pct(p1, 2)},
        {"icon": "💲", "label": "Avg penalty, Period 2", "value": pct(p2, 2),
         "sub": f"{p2 - p1:+.2f} pts vs Period 1", "tone": "good" if p2 < p1 else "bad"},
        {"icon": "⚠️", "label": "Hospitals penalized, Period 1", "value": pct(q1)},
        {"icon": "⚠️", "label": "Hospitals penalized, Period 2", "value": pct(q2),
         "sub": f"{q2 - q1:+.1f} pts vs Period 1", "tone": "good" if q2 < q1 else "bad"},
    ])
 
    section("Readmission performance")
    kpi_row([
        {"icon": "📉", "label": "Avg ERR, Period 1 → Period 2",
         "value": f"{e1:.3f} → {e2:.3f}",
         "sub": f"{e2 - e1:+.4f} change", "tone": "good" if e2 < e1 else "bad"},
        {"icon": "✅", "label": "Hospitals that improved",
         "value": pct(a["Improved"].mean() * 100), "sub": "ERR went down"},
        {"icon": "📋", "label": "Conditions penalized, Period 1 (avg)", "value": num(n1, 2),
         "sub": "out of 6"},
        {"icon": "📋", "label": "Conditions penalized, Period 2 (avg)", "value": num(n2, 2),
         "sub": f"{n2 - n1:+.2f} vs Period 1", "tone": "good" if n2 < n1 else "bad"},
    ])
 
    st.markdown("---")
    col1, col2 = st.columns([1, 2])
    with col1:
        ic = a["Improved"].map({1.0: "Improved", 0.0: "Same or worse"}).value_counts().reset_index()
        ic.columns = ["Result", "Hospitals"]
        fig = px.pie(ic, names="Result", values="Hospitals", hole=0.5,
                     title="ERR result, Period 1 → Period 2", color="Result",
                     color_discrete_map={"Improved": GREEN, "Same or worse": RED})
        fig.update_traces(textinfo="percent+label", textfont_size=13)
        fig.update_layout(showlegend=False)
        show(fig, 380)
    with col2:
        long = pd.concat([
            pd.DataFrame({"Penalty (%)": a["Penalty P1 (%)"], "Period": "Period 1"}),
            pd.DataFrame({"Penalty (%)": a["Penalty P2 (%)"], "Period": "Period 2"})])
        fig = px.histogram(long, x="Penalty (%)", color="Period", barmode="overlay",
                           nbins=30, opacity=0.75, color_discrete_map=PERIOD_COLORS,
                           title="Distribution of HRRP penalties: Period 1 vs Period 2")
        fig.update_traces(marker_line_width=0.5, marker_line_color=BG)
        fig.update_yaxes(title="Number of hospitals")
        fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
        show(fig, 380)
        insight("Penalties shifted toward zero in Period 2. Most hospitals faced small "
                "penalties, and only a few hit the 3% maximum.")
 
    fig = px.histogram(a, x="ERR Improvement", nbins=60, color_discrete_sequence=[BLUE],
                       labels=LABELS, title="Distribution of ERR improvement (Period 1 − Period 2)")
    fig.update_traces(marker_line_width=0.5, marker_line_color=BG)
    fig.add_vline(x=0, line_dash="dash", line_color=RED,
                  annotation_text="No change", annotation_position="top")
    fig.update_yaxes(title="Number of hospitals")
    show(fig, 360)
    insight("Average ERR barely changed overall, but individual hospitals moved in both "
            "directions.")
 
    col1, col2 = st.columns([3, 2])
    with col1:
        sm = a.groupby("State").agg(Penalty=("Penalty P1 (%)", "mean"),
                                    Improvement=("ERR Improvement", "mean"),
                                    Hospitals=("Hospital ID", "count")).reset_index()
        metric = st.radio("Map metric", ["Average penalty, Period 1 (%)",
                                         "Average ERR improvement"], horizontal=True)
        col = "Penalty" if metric.startswith("Average penalty") else "Improvement"
        fig = px.choropleth(sm, locations="State", locationmode="USA-states", color=col,
                            scope="usa", hover_data={"Hospitals": True},
                            color_continuous_scale="Blues" if col == "Penalty" else "RdYlGn",
                            title=f"{metric} by state")
        fig.update_geos(bgcolor="rgba(0,0,0,0)", lakecolor=BG, landcolor="#12355B",
                        subunitcolor=BORDER)
        show(fig, 430)
    with col2:
        top = sm[sm["Hospitals"] >= 5].sort_values("Penalty", ascending=False).head(15)
        fig = px.bar(top.sort_values("Penalty"), x="Penalty", y="State", orientation="h",
                     color="Penalty", color_continuous_scale="Blues", text="Penalty",
                     title="Top 15 states by average Period 1 penalty")
        fig.update_traces(texttemplate="%{text:.2f}%")
        fig.update_xaxes(title="Average penalty, Period 1 (%)")
        fig.update_layout(coloraxis_showscale=False)
        show(fig, 470)
        note("States with at least 5 hospitals.")
 
# ==========================================================================
# TAB 2: MAIN QUESTION
# ==========================================================================
with tabs[1]:
    st.subheader("Are larger financial penalties associated with greater improvement "
                 "in readmission performance?")
    note("A hospital is considered <b>improved</b> if its ERR in Period 2 is lower than "
         "its ERR in Period 1.")
    st.markdown("")
    gs = H.group_summary(a, "Penalty Group")
    # Keep all four penalty groups on the x-axis, even if a filter empties one
    gs_all = gs.set_index("Penalty Group").reindex(H.GROUP_ORDER).reset_index()
 
    col1, col2 = st.columns(2)
    with col1:
        fig = px.bar(gs_all, x="Penalty Group", y="Pct_Improved", text="Pct_Improved",
                     color="Penalty Group", color_discrete_map=GROUP_COLORS, labels=LABELS,
                     category_orders={"Penalty Group": H.GROUP_ORDER},
                     title="Percentage of hospitals with improved ERR by penalty group")
        fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig.update_yaxes(range=[0, 100])
        fig.update_layout(showlegend=False)
        show(fig, 430)
    with col2:
        long = gs_all.melt(id_vars="Penalty Group", value_vars=["ERR_P1", "ERR_P2"],
                           var_name="Period", value_name="Average ERR")
        long["Period"] = long["Period"].map({"ERR_P1": "Period 1", "ERR_P2": "Period 2"})
        fig = px.bar(long, x="Penalty Group", y="Average ERR", color="Period",
                     barmode="group", text="Average ERR", color_discrete_map=PERIOD_COLORS,
                     labels=LABELS, category_orders={"Penalty Group": H.GROUP_ORDER},
                     title="Average ERR by penalty group: Period 1 vs. Period 2")
        fig.update_traces(texttemplate="%{text:.3f}", textposition="outside")
        vals = long["Average ERR"].dropna()
        if not vals.empty:
            y_lo = min(vals.min(), 1.0) - 0.03
            y_hi = max(vals.max(), 1.0) + 0.03
            fig.update_yaxes(range=[y_lo, y_hi])
        fig.add_hline(y=1, line_dash="dot", line_color=MUTED,
                      annotation_text="ERR = 1.00", annotation_position="top left",
                      annotation_font_color=MUTED)
        fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
        show(fig, 430)
        note("Lower ERR indicates better performance.")
 
    sc = a[["Penalty P1 (%)", "ERR Improvement", "Penalty Group", "Hospital Name"]].dropna(
        subset=["Penalty P1 (%)", "ERR Improvement"])
    fig = px.scatter(sc, x="Penalty P1 (%)", y="ERR Improvement", color="Penalty Group",
                     opacity=0.35, color_discrete_map=GROUP_COLORS,
                     labels={**LABELS,
                             "Penalty P1 (%)": "Period 1 financial penalty (%)",
                             "ERR Improvement": "ERR improvement (positive = better)"},
                     category_orders={"Penalty Group": H.GROUP_ORDER},
                     hover_name="Hospital Name",
                     title="Relationship between financial penalty and ERR improvement")
    m, b = np.polyfit(sc["Penalty P1 (%)"], sc["ERR Improvement"], 1)
    xs = np.linspace(0, sc["Penalty P1 (%)"].max(), 50)
    fig.add_trace(go.Scatter(x=xs, y=m * xs + b, mode="lines", name="Trend line",
                             line=dict(color="#000000", width=9), showlegend=False,
                             hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=xs, y=m * xs + b, mode="lines", name="Trend line",
                             line=dict(color="#FDE047", width=5)))
    fig.add_annotation(x=xs[-1], y=m * xs[-1] + b, text="Trend line", showarrow=True,
                       arrowcolor="#FDE047", font=dict(color="#FDE047", size=14),
                       ax=-60, ay=-40)
    lo_, hi_ = sc["ERR Improvement"].quantile([0.005, 0.995])
    fig.update_yaxes(range=[lo_ - 0.02, hi_ + 0.02])
    fig.add_hline(y=0, line_dash="dash", line_color=MUTED)
    show(fig, 480)
    g_none = gs.loc[gs["Penalty Group"] == "None", "Pct_Improved"]
    g_high = gs.loc[gs["Penalty Group"] == "High (>1%)", "Pct_Improved"]
    if not g_none.empty and not g_high.empty:
        insight(f"Hospitals with larger Period 1 penalties were more likely to improve: "
                f"{g_high.iloc[0]:.0f}% of high-penalty hospitals improved, compared to "
                f"{g_none.iloc[0]:.0f}% of hospitals with no penalty. Part of this is "
                "regression to the mean, because the high-penalty group also started with "
                "the worst ERR. This shows an association, not proof that penalties caused "
                "the improvement.")
    else:
        insight("Hospitals with larger Period 1 penalties tended to improve more by Period 2. "
                "This shows an association, not proof that penalties caused the improvement.")
 
# ==========================================================================
# TAB 3: RATING & SPENDING (Q1, Q2, Q3)
# ==========================================================================
with tabs[2]:
    st.subheader("Q1. Do higher-rated hospitals have lower (better) ERR?")
    ra = a.dropna(subset=["Rating Label"])
    rs = H.group_summary(ra, "Rating Label")
    long = rs.melt(id_vars="Rating Label", value_vars=["ERR_P1", "ERR_P2"],
                   var_name="Period", value_name="Average ERR")
    long["Period"] = long["Period"].map({"ERR_P1": "Period 1", "ERR_P2": "Period 2"})
    fig = px.bar(long, x="Rating Label", y="Average ERR", color="Period", barmode="group",
                 color_discrete_map=PERIOD_COLORS, text="Average ERR", labels=LABELS,
                 category_orders={"Rating Label": H.RATING_ORDER},
                 title="Average ERR by star rating")
    fig.update_traces(texttemplate="%{text:.3f}", textposition="outside")
    fig.update_yaxes(range=[0.94, 1.06])
    fig.add_hline(y=1, line_dash="dot", line_color=MUTED)
    fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
    show(fig, 400)
    note("Lower ERR indicates better performance. Dotted line = ERR 1.00 (as expected).")
    insight("<b>Yes.</b> ERR falls steadily from 1-star to 5-star hospitals in both periods, "
            "but star rating was not linked to how much hospitals improved."
            "<br><b>r = −0.04</b> means there is almost no relationship between star rating "
            "and improvement (r runs from −1 to +1, and 0 means no link)."
            "<br><b>p = .07</b> is above the .05 cutoff, so this tiny link could easily be due "
            "to chance and is not statistically significant.")
 
    st.markdown("---")
    st.subheader("Q2. Do hospitals with higher Medicare spending per patient "
                 "(MSPB score) have worse or better ERR?")
    note("MSPB (Medicare Spending per Beneficiary) compares how much Medicare spends per "
         "patient at a hospital to the national average. 1.00 = average; above 1.00 = spends more.")
    sa = a.dropna(subset=["MSPB Score"])
    ss = H.group_summary(sa, "Spending Group")
    long = ss.melt(id_vars="Spending Group", value_vars=["ERR_P1", "ERR_P2"],
                   var_name="Period", value_name="Average ERR")
    long["Period"] = long["Period"].map({"ERR_P1": "Period 1", "ERR_P2": "Period 2"})
    fig = px.bar(long, x="Spending Group", y="Average ERR", color="Period",
                 barmode="group", text="Average ERR", color_discrete_map=PERIOD_COLORS,
                 title="Average ERR by spending group")
    fig.update_traces(texttemplate="%{text:.3f}", textposition="outside")
    fig.update_yaxes(range=[0.94, 1.06])
    fig.add_hline(y=1, line_dash="dot", line_color=MUTED)
    fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
    show(fig, 400)
    insight("<b>Yes, slightly.</b> Higher-spending hospitals have slightly higher (worse) ERR, "
            "but spending has almost no link to how much hospitals improved."
            "<br><b>r = 0.20</b> means a weak positive link: as spending goes up, ERR tends to "
            "go up a little."
            "<br>Because the link is weak, spending explains only a small part of why hospitals "
            "differ in ERR.")
 
    st.markdown("---")
    st.subheader("Q3. Did the penalty work differently for high- vs low-spending hospitals?")
    sg = H.group_summary(sa.dropna(subset=["Spending Group"]), ["Penalty Group", "Spending Group"])
    fig = px.line(sg, x="Penalty Group", y="Pct_Improved", color="Spending Group",
                  markers=True, text="Pct_Improved", color_discrete_sequence=TWO_COLORS,
                  labels=LABELS, category_orders={"Penalty Group": H.GROUP_ORDER},
                  title="% of hospitals that improved, by penalty group & spending")
    fig.update_traces(texttemplate="%{text:.0f}%", textposition="top center",
                      line=dict(width=3), marker=dict(size=9))
    fig.update_yaxes(range=[0, 100])
    fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
    show(fig, 400)
    p_int = H.interaction_p(sa, "MSPB Score")
    insight("<b>No.</b> The two lines move together: in both spending groups, the bigger the "
            "penalty, the more hospitals improved."
            f"<br><b>p = {H.fmt_p(p_int)}</b> comes from a test of whether the penalty effect "
            "differs between high- and low-spending hospitals."
            "<br>Because it is far above the .05 cutoff, there is no evidence that spending "
            "changed how hospitals responded to penalties.")
 
# ==========================================================================
# TAB 4: CONDITIONS PENALIZED & OWNERSHIP (Q4, Q5)
# ==========================================================================
with tabs[3]:
    st.subheader("Q4. Were hospitals penalized on more conditions more likely to improve?")
    note("HRRP checks six conditions: heart attack (AMI), heart failure, pneumonia, COPD, "
         "CABG surgery, and hip/knee replacement. The chart counts <b>how many</b> of these "
         "six a hospital was penalized on in Period 1 (any combination), not which ones.")
    cp = H.group_summary(a.dropna(subset=["Conditions Penalized P1"]), "Conditions Penalized P1")
    cp["Conditions Penalized P1"] = cp["Conditions Penalized P1"].astype(int)
    cp["Label"] = cp["Conditions Penalized P1"].map(COND_LABELS)
    fig = px.bar(cp, x="Label", y="Pct_Improved", text="Pct_Improved",
                 color_discrete_sequence=[BLUE], hover_data={"Hospitals": True},
                 labels=LABELS, category_orders={"Label": list(COND_LABELS.values())},
                 title="% of hospitals that improved, by number of conditions penalized")
    fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside")
    fig.update_xaxes(title="Conditions penalized in Period 1")
    fig.update_yaxes(range=[0, 105])
    show(fig, 400)
    lo = cp.loc[cp["Conditions Penalized P1"] == 0, "Pct_Improved"]
    hi = cp.loc[cp["Conditions Penalized P1"] == 6, "Pct_Improved"]
    if not lo.empty and not hi.empty:
        insight(f"Yes. The more conditions a hospital was penalized on, the more likely it was to "
                f"improve: {lo.iloc[0]:.0f}% improved when no conditions were penalized, "
                f"compared to {hi.iloc[0]:.0f}% when all six were penalized.")
    caution("These hospitals also started with the highest ERR. Hospitals that start far "
            "above average often move back toward average on their own over time (this is "
            "called <b>regression to the mean</b>), so part of this improvement may have "
            "happened naturally, not only because of the penalty.")
 
    st.markdown("---")
    st.subheader("Q5. Did government hospitals respond differently?")
    oa = a.dropna(subset=["Ownership"])
    og = H.group_summary(oa, ["Penalty Group", "Ownership"])
    fig = px.bar(og, x="Penalty Group", y="Pct_Improved", color="Ownership",
                 barmode="group", text="Pct_Improved", color_discrete_sequence=TWO_COLORS,
                 labels=LABELS, category_orders={"Penalty Group": H.GROUP_ORDER},
                 title="% of hospitals that improved, by penalty group & ownership")
    fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside")
    fig.update_yaxes(range=[0, 100])
    fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
    show(fig, 400)
    p_own = H.interaction_p(oa, "Hospital Ownership")
    insight("<b>No.</b> Government and non-government hospitals followed the same pattern: "
            "the bigger the penalty, the more they improved."
            f"<br><b>p = {H.fmt_p(p_own)}</b> comes from a test of whether the penalty effect "
            "differs between government and non-government hospitals."
            "<br>Because it is far above the .05 cutoff, there is no evidence that ownership "
            "changed how hospitals responded to penalties.")
 
# ==========================================================================
# TAB 5: BY CONDITION (Q6)
# ==========================================================================
with tabs[4]:
    st.subheader("Q6. Did a penalty on a condition lead to improvement on that same condition?")
    ce = H.condition_effects(a)
    if not ce.empty:
        ces = ce.sort_values("p-value").copy()
 
        def verdict(p):
            if p < 0.05:
                return "Significant", "good"
            if p < 0.10:
                return "Close", "neutral"
            return "No clear effect", "bad"
 
        section("Result for each condition (penalty on a condition → improvement on that condition)")
        cards = []
        for _, r in ces.iterrows():
            v, tone = verdict(r["p-value"])
            cards.append({"label": r["Condition"], "value": v,
                          "sub": f"p = {H.fmt_p(r['p-value'])}", "tone": tone})
        kpi_row(cards)
 
        ces["Result"] = ces["p-value"].map(lambda p: verdict(p)[0])
        ces = ces.sort_values("Effect of Being Penalized")
        fig = px.bar(ces, x="Effect of Being Penalized", y="Condition", orientation="h",
                     color="Result", text="Effect of Being Penalized",
                     hover_data={"Hospitals": True},
                     color_discrete_map={"Significant": GREEN, "Close": AMBER,
                                         "No clear effect": SLATE},
                     category_orders={"Result": ["Significant", "Close", "No clear effect"]},
                     title="Extra ERR improvement for hospitals penalized on that condition")
        fig.update_traces(texttemplate="%{text:+.4f}", textposition="outside",
                          cliponaxis=False)
        fig.add_vline(x=0, line_color=TEXT)
        fig.update_xaxes(title="Extra ERR improvement (bigger bar to the right = more improvement)")
        fig.update_yaxes(title="")
        fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
        show(fig, 400)
        note("Compared with hospitals that started at the same ERR for that condition "
             "but were not penalized on it.")
    insight("<b>Partly.</b> A penalty on <b>heart failure</b> or <b>pneumonia</b> was linked to "
            "more improvement on that same condition (p < .001). Heart attack was close "
            "(p = .065), and COPD, CABG and hip/knee showed no clear effect."
            "<br>The bars show how much more a penalized hospital improved on that condition "
            "than a similar hospital that was not penalized on it."
            "<br>Green = statistically significant (p below .05), amber = close (p between .05 "
            "and .10), grey = no clear effect (could be due to chance).")
 
# ==========================================================================
# TAB 6: KEY FINDINGS
# ==========================================================================
with tabs[5]:
    st.subheader("Answers to the research questions")
    note("Numbers below are from the full analysis sample (SAS results) and do not change "
         "with the sidebar filters.")
    st.markdown("")
 
    st.markdown('<div class="rq"><b>Main question: Yes, but less than it first appears.</b> '
                'Hospitals with larger penalties were more likely to improve: 81% of '
                'high-penalty hospitals improved, compared to 17% with no penalty. The link '
                'stayed statistically significant after accounting for each hospital\'s '
                'starting ERR (p < .0001), but it was about two-thirds smaller. This shows an '
                'association, not proof that penalties caused the improvement.</div>',
                unsafe_allow_html=True)
 
    st.markdown("""
| Question | Answer | Key evidence |
|---|---|---|
| **Q1.** Do higher-rated hospitals have lower ERR? | **Yes** | ERR falls from 1.037 (1-star) to 0.976 (5-star). Rating is not linked to improvement (r = −0.04, p = .07). |
| **Q2.** Do higher-spending hospitals have worse ERR? | **Yes, slightly** | High spenders 1.010 vs. low spenders 0.991. Weak link (r = 0.20). |
| **Q3.** Did the penalty work differently by spending? | **No** | Both spending groups follow the same pattern (p = .929). |
| **Q4.** Were hospitals penalized on more conditions more likely to improve? | **Yes** | 16% improved with no conditions penalized vs. 91% with all six. |
| **Q5.** Did government hospitals respond differently? | **No** | High-penalty group: 81% non-government vs. 79% government improved (p = .984). |
| **Q6.** Did a penalty on a condition lead to improvement on that condition? | **Partly** | Yes for heart failure (p = .0008) and pneumonia (p = .0009). Heart attack close (p = .065). No clear effect for COPD, CABG, hip/knee. |
""")
 
    st.markdown("")
    st.markdown("#### 💡 How to read the numbers")
    st.markdown("""
- **p-value:** below **.05** = statistically significant (unlikely to be chance). Above .05 = could be chance.
- **r (correlation):** runs from −1 to +1. **0 = no link**, around 0.2 = weak, around 0.5 = moderate.
- **ERR:** below 1.00 = fewer readmissions than expected (better). Above 1.00 = worse.
""")
 
    st.markdown("#### ⚠️ Limitations")
    st.markdown("""
- **Regression to the mean:** the worst hospitals got the biggest penalties and tend to drift back toward average on their own.
- **COVID-19:** Period 2 (Jul 2019 – Jun 2022) includes the pandemic, which changed hospital care.
- **Association, not cause:** this is an observational study.
- **Missing data:** CMS hides results for hospitals with too few cases, especially CABG and hip/knee.
- **Only two time periods:** we can see change, but not whether it lasts.
""")
 """
HRRP Hospital Readmission & Penalty Dashboard
Research question: Do hospitals facing greater financial penalties under HRRP
show better readmission performance in subsequent years?
 
Run:  streamlit run app.py
Data: "Hospital Data.xlsx" in the same folder (or upload it from the sidebar).
Theme: dark theme is set in .streamlit/config.toml
"""
from pathlib import Path
 
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st
 
import hrrp_data as H
 
# --------------------------------------------------------------------------
# Page setup, dark colour palette
# --------------------------------------------------------------------------
st.set_page_config(page_title="HRRP Penalty & Readmission Dashboard",
                   page_icon="🏥", layout="wide")
 
BG, CARD, BORDER, TEXT, MUTED = "#061A30", "#12355B", "#1F4A78", "#FFFFFF", "#C9D8EA"
BLUE, AMBER, GREEN, RED, SLATE = "#1E9BF0", "#F5C542", "#2ECC71", "#FF6B6B", "#7F9BBD"
GROUP_COLORS = {"None": "#7F9BBD", "Low (0-0.5%)": "#1E9BF0",
                "Medium (0.5-1%)": "#5BC0FF", "High (>1%)": "#B3E0FF"}
PERIOD_COLORS = {"Period 1": "#7F9BBD", "Period 2": BLUE}
TWO_COLORS = [BLUE, "#4DD0E1"]
STATUS_COLORS = {"Penalized in Period 1": BLUE, "Not penalized in Period 1": SLATE}
 
# Plotly dark template that matches the app
pio.templates["hrrp_dark"] = go.layout.Template(pio.templates["plotly_dark"])
pio.templates["hrrp_dark"].layout.update(
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color=TEXT, size=13), title=dict(font=dict(size=16, color=TEXT)),
    legend=dict(font=dict(color=TEXT)),
    xaxis=dict(gridcolor="#143A61", zerolinecolor="#2A5C8F", tickfont=dict(color=MUTED),
               title=dict(font=dict(color=TEXT))),
    yaxis=dict(gridcolor="#143A61", zerolinecolor="#2A5C8F", tickfont=dict(color=MUTED),
               title=dict(font=dict(color=TEXT))),
    colorway=[BLUE, "#4DD0E1", "#5BC0FF", GREEN, AMBER, RED])
pio.templates.default = "hrrp_dark"
 
st.markdown(f"""
<style>
div[data-testid="stMetric"] {{background:{CARD};border:1px solid {BORDER};
    border-radius:8px;padding:12px 16px;box-shadow:0 2px 6px rgba(0,0,0,0.35);}}
div[data-testid="stMetricLabel"] p {{font-size:0.95rem;font-weight:600;color:{MUTED} !important;}}
div[data-testid="stMetricValue"] {{color:#FFFFFF !important;font-weight:700;}}
/* Force dark background everywhere, even if the light theme is selected */
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{background-color:{BG} !important;}}
[data-testid="stHeader"] {{background-color:{BG} !important;}}
section[data-testid="stSidebar"], section[data-testid="stSidebar"] > div {{background:linear-gradient(180deg,#0E3563,#0A2445) !important;}}
.stApp, .stApp p, .stApp li, .stApp label, .stApp span {{color:{TEXT};}}
div[data-baseweb="select"] > div {{background-color:{CARD} !important;border-color:{BORDER} !important;}}
div[data-baseweb="select"] * {{color:{TEXT} !important;}}
div[data-baseweb="popover"] ul, div[data-baseweb="popover"] li {{background-color:{CARD} !important;color:{TEXT} !important;}}
span[data-baseweb="tag"] {{background-color:{BLUE} !important;}}
div[data-testid="stExpander"] details {{background-color:{CARD} !important;border-color:{BORDER} !important;}}
div[role="radiogroup"] label p {{color:{TEXT} !important;}}
hr {{border-color:{BORDER} !important;}}
h1, h2, h3, h4, h5 {{color:#FFFFFF !important;}}
button[data-baseweb="tab"] p {{color:{TEXT} !important;font-size:1rem;font-weight:600;}}
button[data-baseweb="tab"][aria-selected="true"] p {{color:{AMBER} !important;}}
section[data-testid="stSidebar"] * {{color:{TEXT};}}
div[data-testid="stExpander"] summary p {{color:#FFFFFF !important;font-weight:600;}}
.rq {{background:linear-gradient(90deg,#12355B,#0B2746);border-left:6px solid {AMBER};
    border-radius:10px;padding:14px 18px;margin:4px 0 14px 0;font-size:1.15rem;color:{TEXT};}}
.rq b {{color:{AMBER};}}
.insight {{background:#0B2A3F;border-left:5px solid {GREEN};padding:10px 14px;
    border-radius:8px;margin:6px 0 16px 0;color:{TEXT};}}
.caution {{background:#2B2614;border-left:5px solid {AMBER};padding:10px 14px;
    border-radius:8px;margin:6px 0 16px 0;color:{TEXT};}}
.note {{color:{MUTED};font-size:0.85rem;margin-top:-6px;}}
.kpi-section {{color:{AMBER};font-size:0.8rem;font-weight:700;letter-spacing:0.08em;
    text-transform:uppercase;margin:18px 0 8px 2px;}}
.kpi-grid {{display:grid;gap:14px;margin-bottom:6px;}}
.kpi-card {{background:{CARD};border:1px solid {BORDER};border-top:3px solid {BLUE};
    border-radius:10px;padding:14px 16px;min-height:118px;box-shadow:0 2px 8px rgba(0,0,0,0.35);
    display:flex;flex-direction:column;justify-content:space-between;}}
.kpi-label {{color:{MUTED};font-size:0.88rem;font-weight:600;line-height:1.25;}}
.kpi-value {{color:#FFFFFF;font-size:1.9rem;font-weight:700;line-height:1.2;margin-top:6px;}}
.kpi-sub {{display:inline-block;align-self:flex-start;margin-top:8px;padding:2px 10px;
    border:1px solid;border-radius:999px;background:rgba(0,0,0,0.25);
    font-size:0.82rem;font-weight:600;}}
</style>""", unsafe_allow_html=True)
 
 
def kpi_row(cards):
    """cards: list of dicts with icon, label, value, and optional sub + tone (good/bad/neutral)."""
    tone_col = {"good": GREEN, "bad": RED, "neutral": MUTED}
    html = f'<div class="kpi-grid" style="grid-template-columns:repeat({len(cards)},1fr);">'
    for c in cards:
        sub = ""
        if c.get("sub"):
            col = tone_col.get(c.get("tone", "neutral"), MUTED)
            sub = (f'<div class="kpi-sub" style="color:{col};border-color:{col}55;">'
                   f'{c["sub"]}</div>')
        html += (f'<div class="kpi-card"><div class="kpi-label">{c.get("icon", "")} '
                 f'{c["label"]}</div><div class="kpi-value">{c["value"]}</div>{sub}</div>')
    st.markdown(html + "</div>", unsafe_allow_html=True)
 
 
def section(title):
    st.markdown(f'<div class="kpi-section">{title}</div>', unsafe_allow_html=True)
 
 
def insight(text):
    st.markdown(f'<div class="insight">💡 {text}</div>', unsafe_allow_html=True)
 
 
def caution(text):
    st.markdown(f'<div class="caution">⚠️ {text}</div>', unsafe_allow_html=True)
 
 
def note(text):
    st.markdown(f'<div class="note">{text}</div>', unsafe_allow_html=True)
 
 
def show(fig, height=380):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=60, b=10),
                      legend_title_text="", title_font=dict(color=TEXT, size=16),
                      font=dict(color=TEXT))
    st.plotly_chart(fig, use_container_width=True, theme=None)
 
 
def pct(x, d=1):
    return "–" if pd.isna(x) else f"{x:.{d}f}%"
 
 
def num(x, d=3):
    return "–" if pd.isna(x) else f"{x:.{d}f}"
 
 
# Friendly axis labels (Period 1 / Period 2 instead of P1 / P2)
LABELS = {"Penalty P1 (%)": "Penalty, Period 1 (%)",
          "Penalty P2 (%)": "Penalty, Period 2 (%)",
          "ERR P1 Avg": "Average ERR, Period 1",
          "ERR P2 Avg": "Average ERR, Period 2",
          "ERR Improvement": "ERR improvement (Period 1 − Period 2)",
          "MSPB Score": "Spending score (MSPB, 1.00 = national average)",
          "Penalty Group": "Period 1 penalty group",
          "Rating Label": "Star rating",
          "Pct_Improved": "% of hospitals improved",
          "Improvement": "Avg ERR improvement"}
 
COND_LABELS = {0: "None", 1: "1 condition", 2: "2 conditions", 3: "3 conditions",
               4: "4 conditions", 5: "5 conditions", 6: "All 6"}
 
# --------------------------------------------------------------------------
# Load data
# --------------------------------------------------------------------------
@st.cache_data(show_spinner="Loading hospital data…")
def load(source):
    return H.prepare(H.load_raw(source))
 
 
default_file = Path(__file__).parent / "Hospital Data.xlsx"
st.sidebar.title("🏥 HRRP Dashboard")
if not default_file.exists():
    st.error("Data file 'Hospital Data.xlsx' was not found next to app.py.")
    st.stop()
data = load(str(default_file))
 
# --------------------------------------------------------------------------
# Sidebar filters
# --------------------------------------------------------------------------
st.sidebar.markdown("### Filters")
states = sorted(data["State"].dropna().unique())
f_state = st.sidebar.multiselect("State", states, placeholder="All states")
f_own = st.sidebar.multiselect("Ownership", ["Non-Government", "Government"],
                               placeholder="All")
f_er = st.sidebar.multiselect("Emergency services", ["Has ER", "No ER"], placeholder="All")
f_rating = st.sidebar.multiselect("Star rating", H.RATING_ORDER, placeholder="All")
f_group = st.sidebar.multiselect("Period 1 penalty group", H.GROUP_ORDER, placeholder="All")
 
d = data.copy()
if f_state:
    d = d[d["State"].isin(f_state)]
if f_own:
    d = d[d["Ownership"].isin(f_own)]
if f_er:
    d = d[d["Emergency"].isin(f_er)]
if f_rating:
    d = d[d["Rating Label"].isin(f_rating)]
if f_group:
    d = d[d["Penalty Group"].isin(f_group)]
a = H.analysis_sample(d)
 
st.sidebar.markdown("---")
st.sidebar.markdown(
    "**Period 1:** Jul 2016 – Jun 2019 (FY 2021 penalties)\n\n"
    "**Period 2:** Jul 2019 – Jun 2022 (FY 2024 penalties)\n\n"
    "**ERR improvement:** ERR Period 1 − ERR Period 2 (positive = better)")
 
if len(a) < 10:
    st.warning("Too few hospitals match these filters. Please widen your selection.")
    st.stop()
 
# --------------------------------------------------------------------------
# Header
# --------------------------------------------------------------------------
st.title("Hospital Readmission Performance & HRRP Penalty Dashboard")
st.markdown('<div class="rq"><b>Research question:</b> Do hospitals facing greater '
            'financial penalties under HRRP show better readmission performance in '
            'subsequent years?</div>', unsafe_allow_html=True)
with st.expander("📘 Key terms used in this dashboard"):
    st.markdown("""
- **ERR (Excess Readmission Ratio)** = a hospital's predicted readmission rate ÷ expected rate.
  **Above 1.00** = more readmissions than expected (worse). **Below 1.00** = better.
- **ERR improvement** = ERR in Period 1 − ERR in Period 2. **Positive = the hospital improved.**
- **Penalty** = % of Medicare base payments CMS took away under HRRP (maximum 3%).
- **Penalty groups:** None (0%), Low (0–0.5%), Medium (0.5–1%), High (above 1%).
- **Analysis sample** = hospitals with a Period 1 penalty value and ERR in both periods.
""")
 
tabs = st.tabs(["🏥 Overview", "🎯 Main Question", "⭐ Rating & Spending",
                "📋 Conditions Penalized & Ownership", "🩺 By Condition",
                "📝 Key Findings"])
 
# ==========================================================================
# TAB 1: OVERVIEW
# ==========================================================================
with tabs[0]:
    p1, p2 = a["Penalty P1 (%)"].mean(), a["Penalty P2 (%)"].mean()
    e1, e2 = a["ERR P1 Avg"].mean(), a["ERR P2 Avg"].mean()
    n1, n2 = a["Conditions Penalized P1"].mean(), a["Conditions Penalized P2"].mean()
    q1 = (a["Penalty P1 (%)"] > 0).mean() * 100
    q2 = (a["Penalty P2 (%)"] > 0).mean() * 100
 
    section("Hospital overview")
    kpi_row([
        {"icon": "🏥", "label": "Hospitals", "value": f"{len(d):,}",
         "sub": "In both CMS periods"},
        {"icon": "🔬", "label": "Analysis sample", "value": f"{len(a):,}",
         "sub": f"{len(a) / len(d) * 100:.0f}% of hospitals"},
        {"icon": "🏛️", "label": "Government-owned",
         "value": pct((d["Ownership"] == "Government").mean() * 100)},
        {"icon": "🏢", "label": "Non-government owned",
         "value": pct((d["Ownership"] == "Non-Government").mean() * 100)},
        {"icon": "🚑", "label": "Have emergency services",
         "value": pct((d["Emergency"] == "Has ER").mean() * 100)},
    ])
 
    section("HRRP penalties")
    kpi_row([
        {"icon": "💲", "label": "Avg penalty, Period 1", "value": pct(p1, 2)},
        {"icon": "💲", "label": "Avg penalty, Period 2", "value": pct(p2, 2),
         "sub": f"{p2 - p1:+.2f} pts vs Period 1", "tone": "good" if p2 < p1 else "bad"},
        {"icon": "⚠️", "label": "Hospitals penalized, Period 1", "value": pct(q1)},
        {"icon": "⚠️", "label": "Hospitals penalized, Period 2", "value": pct(q2),
         "sub": f"{q2 - q1:+.1f} pts vs Period 1", "tone": "good" if q2 < q1 else "bad"},
    ])
 
    section("Readmission performance")
    kpi_row([
        {"icon": "📉", "label": "Avg ERR, Period 1 → Period 2",
         "value": f"{e1:.3f} → {e2:.3f}",
         "sub": f"{e2 - e1:+.4f} change", "tone": "good" if e2 < e1 else "bad"},
        {"icon": "✅", "label": "Hospitals that improved",
         "value": pct(a["Improved"].mean() * 100), "sub": "ERR went down"},
        {"icon": "📋", "label": "Conditions penalized, Period 1 (avg)", "value": num(n1, 2),
         "sub": "out of 6"},
        {"icon": "📋", "label": "Conditions penalized, Period 2 (avg)", "value": num(n2, 2),
         "sub": f"{n2 - n1:+.2f} vs Period 1", "tone": "good" if n2 < n1 else "bad"},
    ])
 
    st.markdown("---")
    col1, col2 = st.columns([1, 2])
    with col1:
        ic = a["Improved"].map({1.0: "Improved", 0.0: "Same or worse"}).value_counts().reset_index()
        ic.columns = ["Result", "Hospitals"]
        fig = px.pie(ic, names="Result", values="Hospitals", hole=0.5,
                     title="ERR result, Period 1 → Period 2", color="Result",
                     color_discrete_map={"Improved": GREEN, "Same or worse": RED})
        fig.update_traces(textinfo="percent+label", textfont_size=13)
        fig.update_layout(showlegend=False)
        show(fig, 380)
    with col2:
        long = pd.concat([
            pd.DataFrame({"Penalty (%)": a["Penalty P1 (%)"], "Period": "Period 1"}),
            pd.DataFrame({"Penalty (%)": a["Penalty P2 (%)"], "Period": "Period 2"})])
        fig = px.histogram(long, x="Penalty (%)", color="Period", barmode="overlay",
                           nbins=30, opacity=0.75, color_discrete_map=PERIOD_COLORS,
                           title="Distribution of HRRP penalties: Period 1 vs Period 2")
        fig.update_traces(marker_line_width=0.5, marker_line_color=BG)
        fig.update_yaxes(title="Number of hospitals")
        fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
        show(fig, 380)
        insight("Penalties shifted toward zero in Period 2. Most hospitals faced small "
                "penalties, and only a few hit the 3% maximum.")
 
    fig = px.histogram(a, x="ERR Improvement", nbins=60, color_discrete_sequence=[BLUE],
                       labels=LABELS, title="Distribution of ERR improvement (Period 1 − Period 2)")
    fig.update_traces(marker_line_width=0.5, marker_line_color=BG)
    fig.add_vline(x=0, line_dash="dash", line_color=RED,
                  annotation_text="No change", annotation_position="top")
    fig.update_yaxes(title="Number of hospitals")
    show(fig, 360)
    insight("Average ERR barely changed overall, but individual hospitals moved in both "
            "directions.")
 
    col1, col2 = st.columns([3, 2])
    with col1:
        sm = a.groupby("State").agg(Penalty=("Penalty P1 (%)", "mean"),
                                    Improvement=("ERR Improvement", "mean"),
                                    Hospitals=("Hospital ID", "count")).reset_index()
        metric = st.radio("Map metric", ["Average penalty, Period 1 (%)",
                                         "Average ERR improvement"], horizontal=True)
        col = "Penalty" if metric.startswith("Average penalty") else "Improvement"
        fig = px.choropleth(sm, locations="State", locationmode="USA-states", color=col,
                            scope="usa", hover_data={"Hospitals": True},
                            color_continuous_scale="Blues" if col == "Penalty" else "RdYlGn",
                            title=f"{metric} by state")
        fig.update_geos(bgcolor="rgba(0,0,0,0)", lakecolor=BG, landcolor="#12355B",
                        subunitcolor=BORDER)
        show(fig, 430)
    with col2:
        top = sm[sm["Hospitals"] >= 5].sort_values("Penalty", ascending=False).head(15)
        fig = px.bar(top.sort_values("Penalty"), x="Penalty", y="State", orientation="h",
                     color="Penalty", color_continuous_scale="Blues", text="Penalty",
                     title="Top 15 states by average Period 1 penalty")
        fig.update_traces(texttemplate="%{text:.2f}%")
        fig.update_xaxes(title="Average penalty, Period 1 (%)")
        fig.update_layout(coloraxis_showscale=False)
        show(fig, 470)
        note("States with at least 5 hospitals.")
 
# ==========================================================================
# TAB 2: MAIN QUESTION
# ==========================================================================
with tabs[1]:
    st.subheader("Are larger financial penalties associated with greater improvement "
                 "in readmission performance?")
    note("A hospital is considered <b>improved</b> if its ERR in Period 2 is lower than "
         "its ERR in Period 1.")
    st.markdown("")
    gs = H.group_summary(a, "Penalty Group")
    # Keep all four penalty groups on the x-axis, even if a filter empties one
    gs_all = gs.set_index("Penalty Group").reindex(H.GROUP_ORDER).reset_index()
 
    col1, col2 = st.columns(2)
    with col1:
        fig = px.bar(gs_all, x="Penalty Group", y="Pct_Improved", text="Pct_Improved",
                     color="Penalty Group", color_discrete_map=GROUP_COLORS, labels=LABELS,
                     category_orders={"Penalty Group": H.GROUP_ORDER},
                     title="Percentage of hospitals with improved ERR by penalty group")
        fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig.update_yaxes(range=[0, 100])
        fig.update_layout(showlegend=False)
        show(fig, 430)
    with col2:
        long = gs_all.melt(id_vars="Penalty Group", value_vars=["ERR_P1", "ERR_P2"],
                           var_name="Period", value_name="Average ERR")
        long["Period"] = long["Period"].map({"ERR_P1": "Period 1", "ERR_P2": "Period 2"})
        fig = px.bar(long, x="Penalty Group", y="Average ERR", color="Period",
                     barmode="group", text="Average ERR", color_discrete_map=PERIOD_COLORS,
                     labels=LABELS, category_orders={"Penalty Group": H.GROUP_ORDER},
                     title="Average ERR by penalty group: Period 1 vs. Period 2")
        fig.update_traces(texttemplate="%{text:.3f}", textposition="outside")
        vals = long["Average ERR"].dropna()
        if not vals.empty:
            y_lo = min(vals.min(), 1.0) - 0.03
            y_hi = max(vals.max(), 1.0) + 0.03
            fig.update_yaxes(range=[y_lo, y_hi])
        fig.add_hline(y=1, line_dash="dot", line_color=MUTED,
                      annotation_text="ERR = 1.00", annotation_position="top left",
                      annotation_font_color=MUTED)
        fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
        show(fig, 430)
        note("Lower ERR indicates better performance.")
 
    sc = a[["Penalty P1 (%)", "ERR Improvement", "Penalty Group", "Hospital Name"]].dropna(
        subset=["Penalty P1 (%)", "ERR Improvement"])
    fig = px.scatter(sc, x="Penalty P1 (%)", y="ERR Improvement", color="Penalty Group",
                     opacity=0.35, color_discrete_map=GROUP_COLORS,
                     labels={**LABELS,
                             "Penalty P1 (%)": "Period 1 financial penalty (%)",
                             "ERR Improvement": "ERR improvement (positive = better)"},
                     category_orders={"Penalty Group": H.GROUP_ORDER},
                     hover_name="Hospital Name",
                     title="Relationship between financial penalty and ERR improvement")
    m, b = np.polyfit(sc["Penalty P1 (%)"], sc["ERR Improvement"], 1)
    xs = np.linspace(0, sc["Penalty P1 (%)"].max(), 50)
    fig.add_trace(go.Scatter(x=xs, y=m * xs + b, mode="lines", name="Trend line",
                             line=dict(color="#000000", width=9), showlegend=False,
                             hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=xs, y=m * xs + b, mode="lines", name="Trend line",
                             line=dict(color="#FDE047", width=5)))
    fig.add_annotation(x=xs[-1], y=m * xs[-1] + b, text="Trend line", showarrow=True,
                       arrowcolor="#FDE047", font=dict(color="#FDE047", size=14),
                       ax=-60, ay=-40)
    lo_, hi_ = sc["ERR Improvement"].quantile([0.005, 0.995])
    fig.update_yaxes(range=[lo_ - 0.02, hi_ + 0.02])
    fig.add_hline(y=0, line_dash="dash", line_color=MUTED)
    show(fig, 480)
    g_none = gs.loc[gs["Penalty Group"] == "None", "Pct_Improved"]
    g_high = gs.loc[gs["Penalty Group"] == "High (>1%)", "Pct_Improved"]
    if not g_none.empty and not g_high.empty:
        insight(f"Hospitals with larger Period 1 penalties were more likely to improve: "
                f"{g_high.iloc[0]:.0f}% of high-penalty hospitals improved, compared to "
                f"{g_none.iloc[0]:.0f}% of hospitals with no penalty. Part of this is "
                "regression to the mean, because the high-penalty group also started with "
                "the worst ERR. This shows an association, not proof that penalties caused "
                "the improvement.")
    else:
        insight("Hospitals with larger Period 1 penalties tended to improve more by Period 2. "
                "This shows an association, not proof that penalties caused the improvement.")
 
# ==========================================================================
# TAB 3: RATING & SPENDING (Q1, Q2, Q3)
# ==========================================================================
with tabs[2]:
    st.subheader("Q1. Do higher-rated hospitals have lower (better) ERR?")
    ra = a.dropna(subset=["Rating Label"])
    rs = H.group_summary(ra, "Rating Label")
    long = rs.melt(id_vars="Rating Label", value_vars=["ERR_P1", "ERR_P2"],
                   var_name="Period", value_name="Average ERR")
    long["Period"] = long["Period"].map({"ERR_P1": "Period 1", "ERR_P2": "Period 2"})
    fig = px.bar(long, x="Rating Label", y="Average ERR", color="Period", barmode="group",
                 color_discrete_map=PERIOD_COLORS, text="Average ERR", labels=LABELS,
                 category_orders={"Rating Label": H.RATING_ORDER},
                 title="Average ERR by star rating")
    fig.update_traces(texttemplate="%{text:.3f}", textposition="outside")
    fig.update_yaxes(range=[0.94, 1.06])
    fig.add_hline(y=1, line_dash="dot", line_color=MUTED)
    fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
    show(fig, 400)
    note("Lower ERR indicates better performance. Dotted line = ERR 1.00 (as expected).")
    insight("<b>Yes.</b> ERR falls steadily from 1-star to 5-star hospitals in both periods, "
            "but star rating was not linked to how much hospitals improved."
            "<br><b>r = −0.04</b> means there is almost no relationship between star rating "
            "and improvement (r runs from −1 to +1, and 0 means no link)."
            "<br><b>p = .07</b> is above the .05 cutoff, so this tiny link could easily be due "
            "to chance and is not statistically significant.")
 
    st.markdown("---")
    st.subheader("Q2. Do hospitals with higher Medicare spending per patient "
                 "(MSPB score) have worse or better ERR?")
    note("MSPB (Medicare Spending per Beneficiary) compares how much Medicare spends per "
         "patient at a hospital to the national average. 1.00 = average; above 1.00 = spends more.")
    sa = a.dropna(subset=["MSPB Score"])
    ss = H.group_summary(sa, "Spending Group")
    long = ss.melt(id_vars="Spending Group", value_vars=["ERR_P1", "ERR_P2"],
                   var_name="Period", value_name="Average ERR")
    long["Period"] = long["Period"].map({"ERR_P1": "Period 1", "ERR_P2": "Period 2"})
    fig = px.bar(long, x="Spending Group", y="Average ERR", color="Period",
                 barmode="group", text="Average ERR", color_discrete_map=PERIOD_COLORS,
                 title="Average ERR by spending group")
    fig.update_traces(texttemplate="%{text:.3f}", textposition="outside")
    fig.update_yaxes(range=[0.94, 1.06])
    fig.add_hline(y=1, line_dash="dot", line_color=MUTED)
    fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
    show(fig, 400)
    insight("<b>Yes, slightly.</b> Higher-spending hospitals have slightly higher (worse) ERR, "
            "but spending has almost no link to how much hospitals improved."
            "<br><b>r = 0.20</b> means a weak positive link: as spending goes up, ERR tends to "
            "go up a little."
            "<br>Because the link is weak, spending explains only a small part of why hospitals "
            "differ in ERR.")
 
    st.markdown("---")
    st.subheader("Q3. Did the penalty work differently for high- vs low-spending hospitals?")
    sg = H.group_summary(sa.dropna(subset=["Spending Group"]), ["Penalty Group", "Spending Group"])
    fig = px.line(sg, x="Penalty Group", y="Pct_Improved", color="Spending Group",
                  markers=True, text="Pct_Improved", color_discrete_sequence=TWO_COLORS,
                  labels=LABELS, category_orders={"Penalty Group": H.GROUP_ORDER},
                  title="% of hospitals that improved, by penalty group & spending")
    fig.update_traces(texttemplate="%{text:.0f}%", textposition="top center",
                      line=dict(width=3), marker=dict(size=9))
    fig.update_yaxes(range=[0, 100])
    fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
    show(fig, 400)
    p_int = H.interaction_p(sa, "MSPB Score")
    insight("<b>No.</b> The two lines move together: in both spending groups, the bigger the "
            "penalty, the more hospitals improved."
            f"<br><b>p = {H.fmt_p(p_int)}</b> comes from a test of whether the penalty effect "
            "differs between high- and low-spending hospitals."
            "<br>Because it is far above the .05 cutoff, there is no evidence that spending "
            "changed how hospitals responded to penalties.")
 
# ==========================================================================
# TAB 4: CONDITIONS PENALIZED & OWNERSHIP (Q4, Q5)
# ==========================================================================
with tabs[3]:
    st.subheader("Q4. Were hospitals penalized on more conditions more likely to improve?")
    note("HRRP checks six conditions: heart attack (AMI), heart failure, pneumonia, COPD, "
         "CABG surgery, and hip/knee replacement. The chart counts <b>how many</b> of these "
         "six a hospital was penalized on in Period 1 (any combination), not which ones.")
    cp = H.group_summary(a.dropna(subset=["Conditions Penalized P1"]), "Conditions Penalized P1")
    cp["Conditions Penalized P1"] = cp["Conditions Penalized P1"].astype(int)
    cp["Label"] = cp["Conditions Penalized P1"].map(COND_LABELS)
    fig = px.bar(cp, x="Label", y="Pct_Improved", text="Pct_Improved",
                 color_discrete_sequence=[BLUE], hover_data={"Hospitals": True},
                 labels=LABELS, category_orders={"Label": list(COND_LABELS.values())},
                 title="% of hospitals that improved, by number of conditions penalized")
    fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside")
    fig.update_xaxes(title="Conditions penalized in Period 1")
    fig.update_yaxes(range=[0, 105])
    show(fig, 400)
    lo = cp.loc[cp["Conditions Penalized P1"] == 0, "Pct_Improved"]
    hi = cp.loc[cp["Conditions Penalized P1"] == 6, "Pct_Improved"]
    if not lo.empty and not hi.empty:
        insight(f"Yes. The more conditions a hospital was penalized on, the more likely it was to "
                f"improve: {lo.iloc[0]:.0f}% improved when no conditions were penalized, "
                f"compared to {hi.iloc[0]:.0f}% when all six were penalized.")
    caution("These hospitals also started with the highest ERR. Hospitals that start far "
            "above average often move back toward average on their own over time (this is "
            "called <b>regression to the mean</b>), so part of this improvement may have "
            "happened naturally, not only because of the penalty.")
 
    st.markdown("---")
    st.subheader("Q5. Did government hospitals respond differently?")
    oa = a.dropna(subset=["Ownership"])
    og = H.group_summary(oa, ["Penalty Group", "Ownership"])
    fig = px.bar(og, x="Penalty Group", y="Pct_Improved", color="Ownership",
                 barmode="group", text="Pct_Improved", color_discrete_sequence=TWO_COLORS,
                 labels=LABELS, category_orders={"Penalty Group": H.GROUP_ORDER},
                 title="% of hospitals that improved, by penalty group & ownership")
    fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside")
    fig.update_yaxes(range=[0, 100])
    fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
    show(fig, 400)
    p_own = H.interaction_p(oa, "Hospital Ownership")
    insight("<b>No.</b> Government and non-government hospitals followed the same pattern: "
            "the bigger the penalty, the more they improved."
            f"<br><b>p = {H.fmt_p(p_own)}</b> comes from a test of whether the penalty effect "
            "differs between government and non-government hospitals."
            "<br>Because it is far above the .05 cutoff, there is no evidence that ownership "
            "changed how hospitals responded to penalties.")
 
# ==========================================================================
# TAB 5: BY CONDITION (Q6)
# ==========================================================================
with tabs[4]:
    st.subheader("Q6. Did a penalty on a condition lead to improvement on that same condition?")
    ce = H.condition_effects(a)
    if not ce.empty:
        ces = ce.sort_values("p-value").copy()
 
        def verdict(p):
            if p < 0.05:
                return "Significant", "good"
            if p < 0.10:
                return "Close", "neutral"
            return "No clear effect", "bad"
 
        section("Result for each condition (penalty on a condition → improvement on that condition)")
        cards = []
        for _, r in ces.iterrows():
            v, tone = verdict(r["p-value"])
            cards.append({"label": r["Condition"], "value": v,
                          "sub": f"p = {H.fmt_p(r['p-value'])}", "tone": tone})
        kpi_row(cards)
 
        ces["Result"] = ces["p-value"].map(lambda p: verdict(p)[0])
        ces = ces.sort_values("Effect of Being Penalized")
        fig = px.bar(ces, x="Effect of Being Penalized", y="Condition", orientation="h",
                     color="Result", text="Effect of Being Penalized",
                     hover_data={"Hospitals": True},
                     color_discrete_map={"Significant": GREEN, "Close": AMBER,
                                         "No clear effect": SLATE},
                     category_orders={"Result": ["Significant", "Close", "No clear effect"]},
                     title="Extra ERR improvement for hospitals penalized on that condition")
        fig.update_traces(texttemplate="%{text:+.4f}", textposition="outside",
                          cliponaxis=False)
        fig.add_vline(x=0, line_color=TEXT)
        fig.update_xaxes(title="Extra ERR improvement (bigger bar to the right = more improvement)")
        fig.update_yaxes(title="")
        fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
        show(fig, 400)
        note("Compared with hospitals that started at the same ERR for that condition "
             "but were not penalized on it.")
    insight("<b>Partly.</b> A penalty on <b>heart failure</b> or <b>pneumonia</b> was linked to "
            "more improvement on that same condition (p < .001). Heart attack was close "
            "(p = .065), and COPD, CABG and hip/knee showed no clear effect."
            "<br>The bars show how much more a penalized hospital improved on that condition "
            "than a similar hospital that was not penalized on it."
            "<br>Green = statistically significant (p below .05), amber = close (p between .05 "
            "and .10), grey = no clear effect (could be due to chance).")
 
# ==========================================================================
# TAB 6: KEY FINDINGS
# ==========================================================================
with tabs[5]:
    st.subheader("Answers to the research questions")
    st.markdown("""
#### 🎯 Main question: Do hospitals facing greater HRRP penalties show better readmission performance later?
**Yes, but less than it first appears.** Only 17% of hospitals with no penalty improved, compared to
81% of hospitals with a high penalty. After accounting for each hospital's starting ERR, ownership and
emergency services, the penalty effect shrank by about two-thirds but was still statistically significant
(B = 0.013, p < .0001). This means that among hospitals that started at the same level, each 1-point higher
penalty was linked to a little more improvement. Part of the raw pattern is regression to the mean, so this
shows a relationship, not proof that penalties caused the improvement.
 
#### ⭐ Q1. Do higher-rated hospitals have lower ERR?
**Yes.** ERR falls steadily from 1-star hospitals (1.037) to 5-star hospitals (0.976), so better-rated
hospitals have fewer readmissions than expected. However, star rating is not linked to how much hospitals
improved between the two periods.
 
#### 💲 Q2. Do hospitals with higher Medicare spending per patient (MSPB) have worse ERR?
**Yes, slightly.** Hospitals that spend more per Medicare patient tend to have slightly higher ERR
(r = 0.20). An r of 0.20 is a weak positive link: as spending goes up, ERR tends to go up a little,
but spending explains only a small part of the differences between hospitals. Spending has almost no
link to how much hospitals improved.
 
#### 💲 Q3. Did the penalty work differently for high- and low-spending hospitals?
**No.** High- and low-spending hospitals followed the same pattern: in both groups, only about 17% of
hospitals with no penalty improved, compared to about 80% with a high penalty. The statistical test gave
p = .929. A p-value this far above the usual .05 cutoff means there is no evidence that spending changed
how hospitals responded to penalties.
 
#### 📋 Q4. Were hospitals penalized on more conditions more likely to improve?
**Yes.** Only 16% of hospitals penalized on no conditions improved, compared to 61% of those penalized on
three conditions and 91% of those penalized on all six. Hospitals penalized on more conditions faced more
pressure across more areas of care, which may have pushed them to make broader changes. However, these
hospitals also started with the highest ERR, so some of their improvement may be natural movement back
toward the average.
 
#### 🏛️ Q5. Did government hospitals respond differently?
**No.** Government and non-government hospitals improved at similar rates at every penalty level. For
example, in the high-penalty group, 81% of non-government and 79% of government hospitals improved. The
statistical test gave p = .984, which is far above the .05 cutoff, so there is no evidence that ownership
changed the effect of penalties. This suggests the penalty pressure works the same way regardless of who
owns the hospital.
 
#### 🩺 Q6. Did a condition-specific penalty lead to improvement on that condition?
**Partly.** Hospitals penalized on heart failure or pneumonia improved significantly more on those
conditions (p < .001). Heart attack was close but not quite significant (p = .065). There was no clear
effect for COPD, CABG surgery, or hip/knee replacement. Possible reasons:
- **Fewer hospitals with data:** CABG and hip/knee replacement are only done at some hospitals, and CMS
  does not report results for hospitals with too few cases, which makes an effect harder to detect.
- **Less room to improve:** surgical procedures usually have lower readmission rates to begin with.
- **Hospital focus:** heart failure and pneumonia are common conditions treated by almost every hospital,
  so they carry more weight in the overall penalty and may get more attention.
""")
    st.markdown("#### ⚠️ Limitations")
    st.markdown("""
- **COVID-19:** Period 2 (July 2019 – June 2022) includes the pandemic, which changed patient volumes and
  hospital care. CMS also adjusted HRRP rules for this time, so some changes in ERR may reflect COVID rather
  than penalties.
- **Regression to the mean:** hospitals with the worst ERR received the biggest penalties and were also the
  most likely to move back toward average naturally, which can make penalties look more effective than they are.
- **Relationship, not cause:** this is an observational study, so it shows that penalties are linked to
  improvement, not that they caused it.
- **Missing data:** CMS does not report results for hospitals with too few cases, so many hospitals are
  missing data for some conditions, especially CABG and hip/knee replacement.
- **Star ratings include readmissions:** CMS star ratings are partly based on readmission measures, so some
  link between rating and ERR is expected.
- **Only two time periods:** comparing two periods shows change, but not whether improvements last over time.
""")
