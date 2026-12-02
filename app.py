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
 
BG, CARD, BORDER, TEXT, MUTED = "#0B1220", "#152238", "#24324D", "#E6EDF7", "#94A3B8"
BLUE, AMBER, GREEN, RED, SLATE = "#4FA3FF", "#F5B041", "#34D399", "#F87171", "#64748B"
GROUP_COLORS = {"None": "#64748B", "Low (0-0.5%)": "#4FA3FF",
                "Medium (0.5-1%)": "#A78BFA", "High (>1%)": "#F5B041"}
PERIOD_COLORS = {"Period 1": "#64748B", "Period 2": BLUE}
TWO_COLORS = [BLUE, AMBER]
STATUS_COLORS = {"Penalized in Period 1": BLUE, "Not penalized in Period 1": SLATE}
 
# Plotly dark template that matches the app
pio.templates["hrrp_dark"] = go.layout.Template(pio.templates["plotly_dark"])
pio.templates["hrrp_dark"].layout.update(
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color=TEXT, size=12), title=dict(font=dict(size=15, color=TEXT)),
    xaxis=dict(gridcolor="#1F2C45", zerolinecolor="#2C3B5A"),
    yaxis=dict(gridcolor="#1F2C45", zerolinecolor="#2C3B5A"),
    colorway=[BLUE, AMBER, "#A78BFA", GREEN, RED, "#22D3EE"])
pio.templates.default = "hrrp_dark"
 
st.markdown(f"""
<style>
div[data-testid="stMetric"] {{background:{CARD};border:1px solid {BORDER};
    border-radius:12px;padding:12px 16px;}}
div[data-testid="stMetricLabel"] p {{font-size:0.85rem;color:{MUTED};}}
div[data-testid="stMetricValue"] {{color:{TEXT};}}
.rq {{background:linear-gradient(90deg,#1B2A47,#152238);border-left:6px solid {AMBER};
    border-radius:10px;padding:14px 18px;margin:4px 0 14px 0;font-size:1.15rem;color:{TEXT};}}
.rq b {{color:{AMBER};}}
.insight {{background:#0F2A22;border-left:5px solid {GREEN};padding:10px 14px;
    border-radius:8px;margin:6px 0 16px 0;color:{TEXT};}}
.caution {{background:#2A2112;border-left:5px solid {AMBER};padding:10px 14px;
    border-radius:8px;margin:6px 0 16px 0;color:{TEXT};}}
.note {{color:{MUTED};font-size:0.85rem;margin-top:-6px;}}
h1, h2, h3 {{color:{TEXT};}}
</style>""", unsafe_allow_html=True)
 
 
def insight(text):
    st.markdown(f'<div class="insight">💡 {text}</div>', unsafe_allow_html=True)
 
 
def caution(text):
    st.markdown(f'<div class="caution">⚠️ {text}</div>', unsafe_allow_html=True)
 
 
def note(text):
    st.markdown(f'<div class="note">{text}</div>', unsafe_allow_html=True)
 
 
def show(fig, height=380):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=55, b=10),
                      legend_title_text="")
    st.plotly_chart(fig, use_container_width=True)
 
 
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
uploaded = st.sidebar.file_uploader("Data file (Hospital Data.xlsx)", type=["xlsx"])
if uploaded is not None:
    data = load(uploaded)
elif default_file.exists():
    data = load(str(default_file))
else:
    st.title("HRRP Penalty & Readmission Dashboard")
    st.info("Upload **Hospital Data.xlsx** in the sidebar, or place it in the same "
            "folder as app.py.")
    st.stop()
 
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
st.sidebar.caption(
    f"**Showing:** {len(d):,} hospitals · {len(a):,} in analysis sample\n\n"
    "**Period 1:** Jul 2016 – Jun 2019 (FY 2021 penalties)\n\n"
    "**Period 2:** Jul 2019 – Jun 2022 (FY 2024 penalties)\n\n"
    "**ERR improvement** = ERR Period 1 − ERR Period 2 (positive = better)\n\n"
    "Source: CMS Provider Data Catalog & HRRP Supplemental Files")
 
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
with st.expander("ℹ️ How to read this dashboard"):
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
                "🔍 Hospital Explorer", "📝 Key Findings"])
 
# ==========================================================================
# TAB 1: OVERVIEW
# ==========================================================================
with tabs[0]:
    st.subheader("Hospital overview")
    c = st.columns(5)
    c[0].metric("Hospitals", f"{len(d):,}", help="Hospitals in both CMS periods")
    c[1].metric("Analysis sample", f"{len(a):,}",
                help="Hospitals with a Period 1 penalty and ERR in both periods")
    c[2].metric("Government-owned", pct((d["Ownership"] == "Government").mean() * 100))
    c[3].metric("Non-government owned", pct((d["Ownership"] == "Non-Government").mean() * 100))
    c[4].metric("Have emergency services", pct((d["Emergency"] == "Has ER").mean() * 100))
 
    st.subheader("Penalties & performance")
    p1, p2 = a["Penalty P1 (%)"].mean(), a["Penalty P2 (%)"].mean()
    e1, e2 = a["ERR P1 Avg"].mean(), a["ERR P2 Avg"].mean()
    n1, n2 = a["Conditions Penalized P1"].mean(), a["Conditions Penalized P2"].mean()
    c = st.columns(5)
    c[0].metric("Avg penalty, Period 1", pct(p1, 2))
    c[1].metric("Avg penalty, Period 2", pct(p2, 2), f"{p2 - p1:+.2f} pts", delta_color="inverse")
    c[2].metric("Hospitals penalized, Period 1", pct((a["Penalty P1 (%)"] > 0).mean() * 100))
    c[3].metric("Hospitals penalized, Period 2", pct((a["Penalty P2 (%)"] > 0).mean() * 100))
    c[4].metric("Avg ERR, Period 1 → Period 2", f"{e1:.3f} → {e2:.3f}", f"{e2 - e1:+.4f}",
                delta_color="inverse")
    c = st.columns(5)
    c[0].metric("Hospitals that improved", pct(a["Improved"].mean() * 100))
    c[1].metric("Conditions penalized, Period 1 (avg)", num(n1, 2))
    c[2].metric("Conditions penalized, Period 2 (avg)", num(n2, 2), f"{n2 - n1:+.2f}",
                delta_color="inverse")
    c[3].metric("Hit the max 3% penalty, Period 1",
                f"{(a['Penalty P1 (%)'] >= 2.999).sum():,}",
                help="Number of hospitals that received the highest possible penalty (3%)")
    c[4].metric("Hit the max 3% penalty, Period 2",
                f"{(a['Penalty P2 (%)'] >= 2.999).sum():,}",
                help="Number of hospitals that received the highest possible penalty (3%)")
 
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
        fig.update_geos(bgcolor="rgba(0,0,0,0)", lakecolor=BG, landcolor="#1B2A47",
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
    st.subheader("Do bigger penalties lead to better readmission performance?")
    gs = H.group_summary(a, "Penalty Group")
 
    c = st.columns(4)
    for i, g in enumerate(H.GROUP_ORDER):
        row = gs[gs["Penalty Group"] == g]
        if row.empty:
            continue
        r = row.iloc[0]
        c[i].metric(f"{g}: % improved", pct(r["Pct_Improved"]),
                    f"Avg improvement {r['Improvement']:+.3f}")
 
    col1, col2 = st.columns(2)
    with col1:
        gs["Direction"] = np.where(gs["Improvement"] > 0, "Improved", "Got worse")
        fig = px.bar(gs, x="Penalty Group", y="Improvement", error_y="CI",
                     color="Direction", text="Improvement", labels=LABELS,
                     color_discrete_map={"Improved": GREEN, "Got worse": RED},
                     category_orders={"Penalty Group": H.GROUP_ORDER},
                     title="Average ERR improvement by Period 1 penalty group")
        fig.update_traces(texttemplate="%{text:+.3f}", textposition="outside")
        fig.add_hline(y=0, line_color=MUTED)
        show(fig, 430)
        note("Bars above 0 = improved; below 0 = got worse. Error bars = 95% confidence intervals.")
    with col2:
        fig = px.bar(gs, x="Penalty Group", y="Pct_Improved", text="Pct_Improved",
                     color="Penalty Group", color_discrete_map=GROUP_COLORS, labels=LABELS,
                     category_orders={"Penalty Group": H.GROUP_ORDER},
                     title="% of hospitals that improved, by Period 1 penalty group")
        fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig.update_yaxes(range=[0, 100])
        fig.update_layout(showlegend=False)
        show(fig, 430)
 
    sc = a[["Penalty P1 (%)", "ERR Improvement", "Penalty Group", "Hospital Name"]].dropna(
        subset=["Penalty P1 (%)", "ERR Improvement"])
    fig = px.scatter(sc, x="Penalty P1 (%)", y="ERR Improvement", color="Penalty Group",
                     opacity=0.55, color_discrete_map=GROUP_COLORS, labels=LABELS,
                     category_orders={"Penalty Group": H.GROUP_ORDER},
                     hover_name="Hospital Name",
                     title="Each hospital: Period 1 penalty vs ERR improvement")
    m, b = np.polyfit(sc["Penalty P1 (%)"], sc["ERR Improvement"], 1)
    xs = np.linspace(0, sc["Penalty P1 (%)"].max(), 50)
    fig.add_trace(go.Scatter(x=xs, y=m * xs + b, mode="lines", name="Trend line",
                             line=dict(color=TEXT, width=3)))
    fig.add_hline(y=0, line_dash="dash", line_color=MUTED)
    show(fig, 460)
    insight("The trend line slopes upward: hospitals with bigger Period 1 penalties tended "
            "to improve more by Period 2.")
 
# ==========================================================================
# TAB 3: RATING & SPENDING (Q1, Q2, Q3)
# ==========================================================================
with tabs[2]:
    st.subheader("Q1. Do higher-rated hospitals have lower (better) ERR?")
    ra = a.dropna(subset=["Rating Label"])
    rs = H.group_summary(ra, "Rating Label")
    col1, col2 = st.columns(2)
    with col1:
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
        show(fig)
    with col2:
        fig = px.bar(rs, x="Rating Label", y="Pct_Improved", text="Pct_Improved",
                     color_discrete_sequence=[BLUE], labels=LABELS,
                     category_orders={"Rating Label": H.RATING_ORDER},
                     title="% of hospitals that improved, by star rating")
        fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig.update_yaxes(range=[0, 100])
        show(fig)
 
    st.markdown("---")
    st.subheader("Q2. Do hospitals with higher Medicare spending per patient "
                 "(MSPB score) have worse or better ERR?")
    note("MSPB (Medicare Spending per Beneficiary) compares how much Medicare spends per "
         "patient at a hospital to the national average. 1.00 = average; above 1.00 = spends more.")
    sa = a.dropna(subset=["MSPB Score"])
    col1, col2 = st.columns(2)
    with col1:
        fig = px.scatter(sa, x="MSPB Score", y="ERR P1 Avg", opacity=0.5,
                         color_discrete_sequence=[BLUE], hover_name="Hospital Name",
                         labels=LABELS, title="Spending (MSPB) vs Period 1 ERR")
        m, b = np.polyfit(sa["MSPB Score"], sa["ERR P1 Avg"], 1)
        xs = np.linspace(sa["MSPB Score"].min(), sa["MSPB Score"].max(), 50)
        fig.add_trace(go.Scatter(x=xs, y=m * xs + b, mode="lines", name="Trend line",
                                 line=dict(color=AMBER, width=3)))
        fig.add_vline(x=1, line_dash="dot", line_color=MUTED,
                      annotation_text="National average")
        show(fig)
    with col2:
        ss = H.group_summary(sa, "Spending Group")
        long = ss.melt(id_vars="Spending Group", value_vars=["ERR_P1", "ERR_P2"],
                       var_name="Period", value_name="Average ERR")
        long["Period"] = long["Period"].map({"ERR_P1": "Period 1", "ERR_P2": "Period 2"})
        fig = px.bar(long, x="Spending Group", y="Average ERR", color="Period",
                     barmode="group", text="Average ERR", color_discrete_map=PERIOD_COLORS,
                     title="Average ERR by spending group")
        fig.update_traces(texttemplate="%{text:.3f}", textposition="outside")
        fig.update_yaxes(range=[0.94, 1.06])
        show(fig)
    insight("Higher spenders have slightly worse ERR. Spending has almost no link to improvement.")
 
    st.markdown("---")
    st.subheader("Q3. Did the penalty work differently for high- vs low-spending hospitals?")
    sg = H.group_summary(sa.dropna(subset=["Spending Group"]), ["Penalty Group", "Spending Group"])
    col1, col2 = st.columns(2)
    with col1:
        fig = px.bar(sg, x="Penalty Group", y="Improvement", color="Spending Group",
                     barmode="group", color_discrete_sequence=TWO_COLORS, labels=LABELS,
                     category_orders={"Penalty Group": H.GROUP_ORDER},
                     title="Avg ERR improvement by penalty group & spending")
        fig.add_hline(y=0, line_color=MUTED)
        fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
        show(fig)
    with col2:
        fig = px.line(sg, x="Penalty Group", y="Pct_Improved", color="Spending Group",
                      markers=True, color_discrete_sequence=TWO_COLORS, labels=LABELS,
                      category_orders={"Penalty Group": H.GROUP_ORDER},
                      title="% improved by penalty group & spending")
        fig.update_yaxes(range=[0, 100])
        fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
        show(fig)
    p_int = H.interaction_p(sa, "MSPB Score")
    insight("The penalty worked the same way for high- and low-spending hospitals: in both "
            "groups, the bigger the penalty, the more hospitals improved. A statistical test "
            f"found no meaningful difference between the two groups (p = {H.fmt_p(p_int)}).")
 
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
    col1, col2 = st.columns(2)
    with col1:
        fig = go.Figure()
        fig.add_bar(x=cp["Label"], y=cp["Hospitals"], name="Number of hospitals",
                    marker_color="#24324D", yaxis="y2",
                    text=cp["Hospitals"], textposition="inside")
        fig.add_scatter(x=cp["Label"], y=cp["Pct_Improved"],
                        mode="lines+markers+text", name="% improved",
                        text=[f"{v:.0f}%" for v in cp["Pct_Improved"]],
                        textposition="top center", line=dict(color=GREEN, width=3))
        fig.update_layout(title="% improved (line) and number of hospitals (bars)",
                          xaxis=dict(title="Conditions penalized in Period 1"),
                          yaxis=dict(title="% improved", range=[0, 105]),
                          yaxis2=dict(title="Number of hospitals", overlaying="y",
                                      side="right", showgrid=False),
                          legend=dict(orientation="h", y=1.1, x=1, xanchor="right"))
        show(fig, 420)
    with col2:
        cp["Direction"] = np.where(cp["Improvement"] > 0, "Improved", "Got worse")
        fig = px.bar(cp, x="Label", y="Improvement", color="Direction", text="Improvement",
                     color_discrete_map={"Improved": GREEN, "Got worse": RED}, labels=LABELS,
                     category_orders={"Label": list(COND_LABELS.values())},
                     title="Avg ERR improvement by number of conditions penalized")
        fig.update_traces(texttemplate="%{text:+.3f}", textposition="outside")
        fig.update_xaxes(title="Conditions penalized in Period 1")
        fig.add_hline(y=0, line_color=MUTED)
        show(fig, 420)
    lo = cp.loc[cp["Conditions Penalized P1"] == 0, "Pct_Improved"]
    hi = cp.loc[cp["Conditions Penalized P1"] == 6, "Pct_Improved"]
    if not lo.empty and not hi.empty:
        insight(f"The more conditions a hospital was penalized on, the more likely it was to "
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
    col1, col2, col3 = st.columns([2, 2, 1.4])
    with col1:
        fig = px.bar(og, x="Penalty Group", y="Pct_Improved", color="Ownership",
                     barmode="group", text="Pct_Improved", color_discrete_sequence=TWO_COLORS,
                     labels=LABELS, category_orders={"Penalty Group": H.GROUP_ORDER},
                     title="% improved by penalty group & ownership")
        fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside")
        fig.update_yaxes(range=[0, 100])
        fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
        show(fig)
    with col2:
        fig = px.line(og, x="Penalty Group", y="Improvement", color="Ownership",
                      markers=True, color_discrete_sequence=TWO_COLORS, labels=LABELS,
                      category_orders={"Penalty Group": H.GROUP_ORDER},
                      title="Avg ERR improvement by penalty group & ownership")
        fig.add_hline(y=0, line_color=MUTED)
        fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
        show(fig)
    with col3:
        po = oa["Ownership"].value_counts().reset_index()
        po.columns = ["Ownership", "Hospitals"]
        fig = px.pie(po, names="Ownership", values="Hospitals", hole=0.5,
                     color="Ownership",
                     color_discrete_map={"Non-Government": BLUE, "Government": AMBER},
                     title="Hospital ownership")
        fig.update_traces(textinfo="percent")
        fig.update_layout(legend=dict(orientation="h", y=-0.1))
        show(fig)
    p_own = H.interaction_p(oa, "Hospital Ownership")
    insight("Government and non-government hospitals followed the same pattern: the bigger "
            "the penalty, the more they improved. A statistical test found no meaningful "
            f"difference between them (p = {H.fmt_p(p_own)}).")
 
# ==========================================================================
# TAB 5: BY CONDITION (Q6)
# ==========================================================================
with tabs[4]:
    st.subheader("Q6. Did a penalty on a condition lead to improvement on that same condition?")
    rows = []
    for c_, name in H.CONDITIONS.items():
        rows.append({"Condition": name,
                     "Period 1": a[f"{c_} Penalty P1"].mean() * 100,
                     "Period 2": a[f"{c_} Penalty P2"].mean() * 100})
    cs = pd.DataFrame(rows)
    long = cs.melt(id_vars="Condition", value_vars=["Period 1", "Period 2"],
                   var_name="Period", value_name="% penalized")
    fig = px.bar(long, x="Condition", y="% penalized", color="Period", barmode="group",
                 text="% penalized", color_discrete_map=PERIOD_COLORS,
                 title="% of hospitals penalized on each condition")
    fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside")
    fig.update_yaxes(range=[0, 70], title="% of hospitals penalized")
    fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
    show(fig, 400)
 
    ce = H.condition_effects(a)
    col1, col2 = st.columns([3, 2])
    with col1:
        if not ce.empty:
            ces = ce.sort_values("Effect of Being Penalized").copy()
            ces["CI"] = ces["Std. Error"] * 1.96
            ces["Result"] = np.where(ces["p-value"] < 0.05, "Significant (p < .05)",
                                     "Not significant")
            fig = px.bar(ces, x="Effect of Being Penalized", y="Condition", orientation="h",
                         color="Result", error_x="CI",
                         color_discrete_map={"Significant (p < .05)": GREEN,
                                             "Not significant": SLATE},
                         title="Extra improvement if penalized on that condition (95% CI)")
            fig.add_vline(x=0, line_color=TEXT)
            fig.update_xaxes(title="Extra ERR improvement vs. similar non-penalized hospitals")
            fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
            show(fig, 400)
    with col2:
        if not ce.empty:
            tbl = ce[["Condition", "Hospitals", "Effect of Being Penalized", "p-value",
                      "Significant"]].copy()
            tbl["p-value"] = tbl["p-value"].map(H.fmt_p)
            st.dataframe(tbl.style.format({"Effect of Being Penalized": "{:+.4f}",
                                           "Hospitals": "{:,}"}),
                         hide_index=True, use_container_width=True)
        insight("Penalties were linked to improvement for <b>heart failure</b> and "
                "<b>pneumonia</b>. Heart attack was close. COPD and the two surgical "
                "conditions showed no clear effect.")
 
    st.markdown("#### Look closer at one condition")
    pick = st.selectbox("Condition", list(H.CONDITIONS.values()), index=3)
    code = [k for k, v in H.CONDITIONS.items() if v == pick][0]
    sub = a[[f"{code} Penalty P1", f"{code} Improvement", f"{code} ERR P1"]].dropna()
    sub["Status"] = sub[f"{code} Penalty P1"].map({1: "Penalized in Period 1",
                                                   0: "Not penalized in Period 1"})
    col1, col2 = st.columns(2)
    with col1:
        bs = sub.groupby("Status").agg(
            Improvement=(f"{code} Improvement", "mean"),
            Improved=(f"{code} Improvement", lambda x: (x > 0).mean() * 100),
            Hospitals=(f"{code} Improvement", "size")).reset_index()
        fig = px.bar(bs, x="Status", y="Improved", text="Improved", color="Status",
                     color_discrete_map=STATUS_COLORS,
                     hover_data={"Hospitals": True, "Improvement": ":.4f"},
                     title=f"{pick}: % that improved on this condition")
        fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig.update_yaxes(range=[0, 100], title="% improved")
        fig.update_layout(showlegend=False)
        show(fig, 380)
    with col2:
        fig = px.histogram(sub, x=f"{code} Improvement", color="Status", barmode="overlay",
                           nbins=50, opacity=0.7, color_discrete_map=STATUS_COLORS,
                           title=f"{pick}: distribution of ERR improvement")
        fig.add_vline(x=0, line_dash="dash", line_color=RED)
        fig.update_xaxes(title="ERR improvement (Period 1 − Period 2)")
        fig.update_yaxes(title="Number of hospitals")
        fig.update_layout(legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
        show(fig, 380)
 
# ==========================================================================
# TAB 6: HOSPITAL EXPLORER
# ==========================================================================
with tabs[5]:
    st.subheader("Find a hospital")
    names = (d["Hospital Name"].fillna("(name missing)") + " — " + d["State"].fillna("") +
             " (ID " + d["Hospital ID"].astype(int).astype(str) + ")")
    lookup = dict(zip(names, d.index))
    choice = st.selectbox("Search by name, state or ID", sorted(lookup), index=None,
                          placeholder="Start typing a hospital name…")
    if choice:
        h = d.loc[lookup[choice]]
        state_avg = a[a["State"] == h["State"]]
        c = st.columns(5)
        c[0].metric("Penalty, Period 1", pct(h["Penalty P1 (%)"], 2),
                    f"National avg {a['Penalty P1 (%)'].mean():.2f}%", delta_color="off")
        c[1].metric("Penalty, Period 2", pct(h["Penalty P2 (%)"], 2),
                    None if pd.isna(h["Penalty P2 (%)"]) or pd.isna(h["Penalty P1 (%)"])
                    else f"{h['Penalty P2 (%)'] - h['Penalty P1 (%)']:+.2f} pts",
                    delta_color="inverse")
        c[2].metric("Avg ERR, Period 1 → Period 2",
                    f"{num(h['ERR P1 Avg'])} → {num(h['ERR P2 Avg'])}")
        improved = pd.notna(h["ERR Improvement"]) and h["ERR Improvement"] > 0
        c[3].metric("ERR improvement", num(h["ERR Improvement"], 4),
                    "Improved" if improved else "Same or worse",
                    delta_color="normal" if improved else "inverse")
        c[4].metric("Star rating", "–" if pd.isna(h["Hospital Rating"])
                    else f"{int(h['Hospital Rating'])} ★")
        own = h["Ownership"] if pd.notna(h["Ownership"]) else "Ownership n/a"
        er = h["Emergency"] if pd.notna(h["Emergency"]) else ""
        ncp = "" if pd.isna(h["Conditions Penalized P1"]) else int(h["Conditions Penalized P1"])
        city = h.get("City", "")
        city = "" if pd.isna(city) else f"{city}, "
        st.caption(f"{city}{h['State']} · {own} · {er} · Penalty group: {h['Penalty Group']}"
                   f" · Conditions penalized in Period 1: {ncp}")
 
        rows = []
        for c_, name in H.CONDITIONS.items():
            pen = h[f"{c_} Penalty P1"]
            rows.append({"Condition": name,
                         "Penalized in Period 1": "Yes" if pen == 1 else ("No" if pen == 0 else "–"),
                         "ERR Period 1": h[f"{c_} ERR P1"], "ERR Period 2": h[f"{c_} ERR P2"],
                         "Improvement": h[f"{c_} Improvement"],
                         "State avg improvement": state_avg[f"{c_} Improvement"].mean()})
        hc = pd.DataFrame(rows)
        col1, col2 = st.columns([3, 2])
        with col1:
            long = hc.melt(id_vars="Condition", value_vars=["ERR Period 1", "ERR Period 2"],
                           var_name="Period", value_name="ERR").dropna()
            long["Period"] = long["Period"].str.replace("ERR ", "")
            fig = px.bar(long, x="Condition", y="ERR", color="Period", barmode="group",
                         color_discrete_map=PERIOD_COLORS, text="ERR",
                         title="This hospital's ERR by condition")
            fig.update_traces(texttemplate="%{text:.3f}", textposition="outside")
            fig.add_hline(y=1, line_dash="dot", line_color=RED,
                          annotation_text="1.00 = expected")
            show(fig, 380)
        with col2:
            st.dataframe(hc.style.format({"ERR Period 1": "{:.4f}", "ERR Period 2": "{:.4f}",
                                          "Improvement": "{:+.4f}",
                                          "State avg improvement": "{:+.4f}"}, na_rep="–"),
                         hide_index=True, use_container_width=True)
            st.caption("Blank (–) = CMS did not report the value (usually too few cases).")
 
# ==========================================================================
# TAB 7: KEY FINDINGS
# ==========================================================================
with tabs[6]:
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
 
