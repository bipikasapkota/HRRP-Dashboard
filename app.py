"""
HRRP Hospital Readmission & Penalty Dashboard
Research question: Do hospitals facing greater financial penalties under HRRP
show better readmission performance in subsequent years?

Run:  streamlit run app.py
Data: put "Hospital Data.xlsx" in the same folder as this file
      (or upload it from the sidebar).
"""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import hrrp_data as H

# --------------------------------------------------------------------------
# Page setup and colours
# --------------------------------------------------------------------------
st.set_page_config(page_title="HRRP Penalty & Readmission Dashboard",
                   page_icon="🏥", layout="wide")

BLUE, GREEN, RED, GREY, ORANGE = "#2E6FB7", "#2E9E5B", "#D1495B", "#8C8C8C", "#E59F3B"
GROUP_COLORS = {"None": "#9DB4D3", "Low (0-0.5%)": "#5B8CC6",
                "Medium (0.5-1%)": "#2E6FB7", "High (>1%)": "#163E6E"}
PERIOD_COLORS = {"Period 1": "#9DB4D3", "Period 2": BLUE}
TWO_COLORS = [BLUE, ORANGE]
STATUS_COLORS = {"Penalized in P1": BLUE, "Not penalized in P1": GREY}

st.markdown("""
<style>
div[data-testid="stMetric"] {background:#F4F7FB;border:1px solid #DCE4EF;
    border-radius:10px;padding:10px 14px;}
div[data-testid="stMetricLabel"] p {font-size:0.85rem;color:#4A5568;}
.insight {background:#EEF6EE;border-left:5px solid #2E9E5B;padding:10px 14px;
    border-radius:6px;margin:6px 0 14px 0;}
.caution {background:#FFF6E8;border-left:5px solid #E59F3B;padding:10px 14px;
    border-radius:6px;margin:6px 0 14px 0;}
</style>""", unsafe_allow_html=True)


def insight(text):
    st.markdown(f'<div class="insight">💡 {text}</div>', unsafe_allow_html=True)


def caution(text):
    st.markdown(f'<div class="caution">⚠️ {text}</div>', unsafe_allow_html=True)


def show(fig, height=380):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=50, b=10),
                      legend_title_text="", font=dict(size=12))
    st.plotly_chart(fig, use_container_width=True)


def pct(x, d=1):
    return "–" if pd.isna(x) else f"{x:.{d}f}%"


def num(x, d=3):
    return "–" if pd.isna(x) else f"{x:.{d}f}"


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
    "**ERR Improvement** = ERR P1 − ERR P2 (positive = better)\n\n"
    "Source: CMS Provider Data Catalog & HRRP Supplemental Files")

if len(a) < 10:
    st.warning("Too few hospitals match these filters. Please widen your selection.")
    st.stop()

# --------------------------------------------------------------------------
# Header
# --------------------------------------------------------------------------
st.title("Hospital Readmission Performance & HRRP Penalty Dashboard")
st.markdown("**Research question:** *Do hospitals facing greater financial penalties "
            "under HRRP show better readmission performance in subsequent years?*")
with st.expander("ℹ️ How to read this dashboard"):
    st.markdown("""
- **ERR (Excess Readmission Ratio)** = a hospital's predicted readmission rate ÷ expected rate.
  **Above 1.00** = more readmissions than expected (worse). **Below 1.00** = better.
- **ERR Improvement** = ERR in Period 1 − ERR in Period 2. **Positive = the hospital improved.**
- **Penalty** = % of Medicare base payments CMS took away under HRRP (maximum 3%).
- **Penalty groups:** None (0%), Low (0–0.5%), Medium (0.5–1%), High (>1%).
- **Analysis sample** = hospitals with a Period 1 penalty value and ERR in both periods.
- Filters in the sidebar update every chart. Statistical tests are re-calculated on the filtered data.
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
    c[1].metric("States / territories", f"{d['State'].nunique()}")
    c[2].metric("Analysis sample", f"{len(a):,}")
    c[3].metric("Government-owned", pct((d["Ownership"] == "Government").mean() * 100))
    c[4].metric("Have emergency services", pct((d["Emergency"] == "Has ER").mean() * 100))

    st.subheader("Penalties & performance")
    p1, p2 = a["Penalty P1 (%)"].mean(), a["Penalty P2 (%)"].mean()
    e1, e2 = a["ERR P1 Avg"].mean(), a["ERR P2 Avg"].mean()
    n1, n2 = a["Conditions Penalized P1"].mean(), a["Conditions Penalized P2"].mean()
    c = st.columns(5)
    c[0].metric("Avg penalty P1", pct(p1, 2))
    c[1].metric("Avg penalty P2", pct(p2, 2), f"{p2 - p1:+.2f} pts", delta_color="inverse")
    c[2].metric("Hospitals penalized (P1)", pct((a["Penalty P1 (%)"] > 0).mean() * 100))
    c[3].metric("Avg ERR P1 → P2", f"{e1:.3f} → {e2:.3f}", f"{e2 - e1:+.4f}",
                delta_color="inverse")
    c[4].metric("Hospitals that improved", pct(a["Improved"].mean() * 100))

    c = st.columns(5)
    c[0].metric("Conditions penalized P1 (avg)", num(n1, 2))
    c[1].metric("Conditions penalized P2 (avg)", num(n2, 2), f"{n2 - n1:+.2f}",
                delta_color="inverse")
    c[2].metric("Hit max 3% penalty (P1)", f"{(a['Penalty P1 (%)'] >= 2.999).sum():,}")
    c[3].metric("Median penalty P1", pct(a["Penalty P1 (%)"].median(), 2))
    c[4].metric("Avg star rating", num(a["Hospital Rating"].mean(), 2))

    st.markdown("---")
    col1, col2, col3 = st.columns(3)
    with col1:
        gc = a["Penalty Group"].value_counts().reindex(H.GROUP_ORDER).reset_index()
        gc.columns = ["Group", "Hospitals"]
        fig = px.pie(gc, names="Group", values="Hospitals", hole=0.45,
                     title="Period 1 penalty groups", color="Group",
                     color_discrete_map=GROUP_COLORS, category_orders={"Group": H.GROUP_ORDER})
        show(fig, 340)
    with col2:
        oc = d["Ownership"].value_counts().reset_index()
        oc.columns = ["Ownership", "Hospitals"]
        fig = px.pie(oc, names="Ownership", values="Hospitals", hole=0.45,
                     title="Hospital ownership", color_discrete_sequence=TWO_COLORS)
        show(fig, 340)
    with col3:
        ic = a["Improved"].map({1.0: "Improved", 0.0: "Same or worse"}).value_counts().reset_index()
        ic.columns = ["Result", "Hospitals"]
        fig = px.pie(ic, names="Result", values="Hospitals", hole=0.45,
                     title="ERR result, P1 → P2", color="Result",
                     color_discrete_map={"Improved": GREEN, "Same or worse": RED})
        show(fig, 340)

    col1, col2 = st.columns(2)
    with col1:
        long = pd.concat([
            pd.DataFrame({"Penalty (%)": a["Penalty P1 (%)"], "Period": "Period 1"}),
            pd.DataFrame({"Penalty (%)": a["Penalty P2 (%)"], "Period": "Period 2"})])
        fig = px.histogram(long, x="Penalty (%)", color="Period", barmode="overlay",
                           nbins=40, opacity=0.65, color_discrete_map=PERIOD_COLORS,
                           title="Distribution of HRRP penalties: Period 1 vs Period 2")
        fig.update_yaxes(title="Hospitals")
        show(fig)
        insight("Penalties shifted toward zero in Period 2: most hospitals pay small penalties, "
                "and only a few hit the 3% maximum.")
    with col2:
        fig = px.histogram(a, x="ERR Improvement", nbins=60, color_discrete_sequence=[BLUE],
                           title="Distribution of ERR improvement (P1 − P2)")
        fig.add_vline(x=0, line_dash="dash", line_color=RED,
                      annotation_text="No change", annotation_position="top")
        fig.update_yaxes(title="Hospitals")
        show(fig)
        insight("Average ERR barely changed overall, but individual hospitals moved in both "
                "directions. The next tabs show <b>which</b> hospitals improved.")

    col1, col2 = st.columns([3, 2])
    with col1:
        sm = a.groupby("State").agg(Penalty=("Penalty P1 (%)", "mean"),
                                    Improvement=("ERR Improvement", "mean"),
                                    Hospitals=("Hospital ID", "count")).reset_index()
        metric = st.radio("Map metric", ["Average penalty P1 (%)", "Average ERR improvement"],
                          horizontal=True)
        col = "Penalty" if metric.startswith("Average penalty") else "Improvement"
        fig = px.choropleth(sm, locations="State", locationmode="USA-states", color=col,
                            scope="usa", hover_data={"Hospitals": True},
                            color_continuous_scale="Blues" if col == "Penalty" else "RdYlGn",
                            title=f"{metric} by state")
        show(fig, 420)
    with col2:
        top = sm[sm["Hospitals"] >= 5].sort_values("Penalty", ascending=False).head(15)
        fig = px.bar(top.sort_values("Penalty"), x="Penalty", y="State", orientation="h",
                     color_discrete_sequence=[BLUE], text="Penalty",
                     title="Top 15 states by average P1 penalty (≥5 hospitals)")
        fig.update_traces(texttemplate="%{text:.2f}%")
        fig.update_xaxes(title="Average penalty (%)")
        show(fig, 420)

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
                     color="Direction", text="Improvement",
                     color_discrete_map={"Improved": GREEN, "Got worse": RED},
                     category_orders={"Penalty Group": H.GROUP_ORDER},
                     title="Average ERR improvement by Period 1 penalty group")
        fig.update_traces(texttemplate="%{text:+.3f}", textposition="outside")
        fig.add_hline(y=0, line_color=GREY)
        fig.update_yaxes(title="Avg ERR improvement (P1 − P2)")
        show(fig, 420)
    with col2:
        fig = px.bar(gs, x="Penalty Group", y="Pct_Improved", text="Pct_Improved",
                     color="Penalty Group", color_discrete_map=GROUP_COLORS,
                     category_orders={"Penalty Group": H.GROUP_ORDER},
                     title="% of hospitals that improved, by penalty group")
        fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig.update_yaxes(title="% improved", range=[0, 100])
        fig.update_layout(showlegend=False)
        show(fig, 420)

    col1, col2 = st.columns(2)
    with col1:
        slope = gs.melt(id_vars="Penalty Group", value_vars=["ERR_P1", "ERR_P2"],
                        var_name="Period", value_name="Average ERR")
        slope["Period"] = slope["Period"].map({"ERR_P1": "Period 1 (2016–19)",
                                               "ERR_P2": "Period 2 (2019–22)"})
        fig = px.line(slope, x="Period", y="Average ERR", color="Penalty Group",
                      markers=True, color_discrete_map=GROUP_COLORS,
                      category_orders={"Penalty Group": H.GROUP_ORDER},
                      title="Trend in average ERR from Period 1 to Period 2")
        fig.add_hline(y=1, line_dash="dot", line_color=GREY,
                      annotation_text="1.00 = expected", annotation_position="bottom right")
        show(fig, 420)
        insight("Groups move <b>toward 1.00</b>: high-penalty hospitals came down, "
                "no-penalty hospitals went up.")
    with col2:
        sc = a[["Penalty P1 (%)", "ERR Improvement", "Penalty Group", "Hospital Name"]].dropna(
            subset=["Penalty P1 (%)", "ERR Improvement"])
        fig = px.scatter(sc, x="Penalty P1 (%)", y="ERR Improvement", color="Penalty Group",
                         opacity=0.45, color_discrete_map=GROUP_COLORS,
                         category_orders={"Penalty Group": H.GROUP_ORDER},
                         hover_name="Hospital Name",
                         title="Each hospital: P1 penalty vs ERR improvement")
        m, b = np.polyfit(sc["Penalty P1 (%)"], sc["ERR Improvement"], 1)
        xs = np.linspace(0, sc["Penalty P1 (%)"].max(), 50)
        fig.add_trace(go.Scatter(x=xs, y=m * xs + b, mode="lines", name="Trend line",
                                 line=dict(color="black", width=3)))
        fig.add_hline(y=0, line_dash="dash", line_color=GREY)
        show(fig, 420)

    st.markdown("### Regression: does the penalty still matter after accounting for starting ERR?")
    models = {
        "Model 1: Penalty only": ["Penalty P1 (%)"],
        "Model 2: + Starting ERR": ["Penalty P1 (%)", "ERR P1 Avg"],
        "Model 3: + Ownership & ER (main)": ["Penalty P1 (%)", "ERR P1 Avg",
                                             "Hospital Ownership", "Emergency Services"],
    }
    rows, coef = [], []
    for name, xs_ in models.items():
        r = H.ols(a, "ERR Improvement", xs_)
        if r["table"].empty:
            continue
        t = r["table"].set_index("Variable")
        rows.append({"Model": name, "Penalty effect (B)": t.loc["Penalty P1 (%)", "Estimate"],
                     "p-value": H.fmt_p(t.loc["Penalty P1 (%)", "p-value"]),
                     "R²": r["r2"], "N": r["n"]})
        coef.append({"Model": name.split(":")[0], "B": t.loc["Penalty P1 (%)", "Estimate"],
                     "SE": t.loc["Penalty P1 (%)", "Std. Error"]})
    col1, col2 = st.columns([3, 2])
    with col1:
        st.dataframe(pd.DataFrame(rows).style.format({"Penalty effect (B)": "{:.4f}",
                                                      "R²": "{:.3f}", "N": "{:,}"}),
                     hide_index=True, use_container_width=True)
        if len(rows) == 3:
            drop = 1 - rows[2]["Penalty effect (B)"] / rows[0]["Penalty effect (B)"]
            insight(f"After controlling for starting ERR, the penalty effect shrinks by about "
                    f"<b>{drop:.0%}</b> but stays significant. Each 1-point higher penalty is linked "
                    f"to <b>{rows[2]['Penalty effect (B)']:.3f}</b> more ERR improvement.")
        caution("Part of the raw pattern is <b>regression to the mean</b>: hospitals with the worst "
                "starting ERR (who got the biggest penalties) tend to drift back toward average.")
    with col2:
        cf = pd.DataFrame(coef)
        fig = px.bar(cf, x="Model", y="B", error_y=cf["SE"] * 1.96, text="B",
                     color_discrete_sequence=[BLUE],
                     title="Penalty effect across models (95% CI)")
        fig.update_traces(texttemplate="%{text:.4f}", textposition="outside")
        fig.update_yaxes(title="Effect of +1% penalty on ERR improvement")
        show(fig, 360)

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
                     color_discrete_map=PERIOD_COLORS, text="Average ERR",
                     category_orders={"Rating Label": H.RATING_ORDER},
                     title="Average ERR by star rating")
        fig.update_traces(texttemplate="%{text:.3f}", textposition="outside")
        fig.update_yaxes(range=[0.94, 1.06])
        fig.add_hline(y=1, line_dash="dot", line_color=GREY)
        show(fig)
    with col2:
        fig = px.bar(rs, x="Rating Label", y="Pct_Improved", text="Pct_Improved",
                     color_discrete_sequence=[BLUE],
                     category_orders={"Rating Label": H.RATING_ORDER},
                     title="% of hospitals that improved, by star rating")
        fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig.update_yaxes(range=[0, 100], title="% improved")
        show(fig)
    r1 = ra[["Hospital Rating", "ERR P1 Avg", "ERR Improvement"]].corr()
    insight(f"Higher ratings go with <b>lower ERR</b> (r = {r1.loc['Hospital Rating','ERR P1 Avg']:.2f}), "
            f"but rating barely relates to <b>improvement</b> "
            f"(r = {r1.loc['Hospital Rating','ERR Improvement']:.2f}). "
            "Note: CMS star ratings partly include readmission measures.")

    st.markdown("---")
    st.subheader("Q2. Do hospitals that spend more have worse or better ERR?")
    sa = a.dropna(subset=["MSPB Score"])
    col1, col2 = st.columns(2)
    with col1:
        fig = px.scatter(sa, x="MSPB Score", y="ERR P1 Avg", opacity=0.4,
                         color_discrete_sequence=[BLUE], hover_name="Hospital Name",
                         title="Spending (MSPB) vs Period 1 ERR")
        m, b = np.polyfit(sa["MSPB Score"], sa["ERR P1 Avg"], 1)
        xs = np.linspace(sa["MSPB Score"].min(), sa["MSPB Score"].max(), 50)
        fig.add_trace(go.Scatter(x=xs, y=m * xs + b, mode="lines", name="Trend line",
                                 line=dict(color="black", width=3)))
        fig.add_vline(x=1, line_dash="dot", line_color=GREY,
                      annotation_text="National avg spending")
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
    r2 = sa[["MSPB Score", "ERR P1 Avg", "ERR Improvement"]].corr()
    insight(f"Higher spenders have <b>slightly worse ERR</b> "
            f"(r = {r2.loc['MSPB Score','ERR P1 Avg']:.2f}); spending has almost no link to "
            f"improvement (r = {r2.loc['MSPB Score','ERR Improvement']:.2f}).")

    st.markdown("---")
    st.subheader("Q3. Did the penalty work differently for high- vs low-spending hospitals?")
    sg = H.group_summary(sa.dropna(subset=["Spending Group"]), ["Penalty Group", "Spending Group"])
    col1, col2 = st.columns(2)
    with col1:
        fig = px.bar(sg, x="Penalty Group", y="Improvement", color="Spending Group",
                     barmode="group", color_discrete_sequence=TWO_COLORS,
                     category_orders={"Penalty Group": H.GROUP_ORDER},
                     title="Avg ERR improvement by penalty group & spending")
        fig.add_hline(y=0, line_color=GREY)
        show(fig)
    with col2:
        fig = px.line(sg, x="Penalty Group", y="Pct_Improved", color="Spending Group",
                      markers=True, color_discrete_sequence=TWO_COLORS,
                      category_orders={"Penalty Group": H.GROUP_ORDER},
                      title="% improved by penalty group & spending")
        fig.update_yaxes(range=[0, 100], title="% improved")
        show(fig)
    p_int = H.interaction_p(sa, "MSPB Score")
    insight(f"Both spending groups rise together. Interaction test (penalty × MSPB): "
            f"p = {H.fmt_p(p_int)} → "
            f"{'no significant difference' if p_int >= 0.05 else 'the effect differs'} "
            "between high- and low-spending hospitals.")

# ==========================================================================
# TAB 4: CONDITIONS PENALIZED & OWNERSHIP (Q4, Q5)
# ==========================================================================
with tabs[3]:
    st.subheader("Q4. Were hospitals penalized on more conditions more likely to improve?")
    cp = H.group_summary(a.dropna(subset=["Conditions Penalized P1"]), "Conditions Penalized P1")
    cp["Conditions Penalized P1"] = cp["Conditions Penalized P1"].astype(int)
    col1, col2 = st.columns(2)
    with col1:
        fig = go.Figure()
        fig.add_bar(x=cp["Conditions Penalized P1"], y=cp["Hospitals"], name="Hospitals",
                    marker_color="#C9D7EA", yaxis="y2")
        fig.add_scatter(x=cp["Conditions Penalized P1"], y=cp["Pct_Improved"],
                        mode="lines+markers+text", name="% improved",
                        text=[f"{v:.0f}%" for v in cp["Pct_Improved"]],
                        textposition="top center", line=dict(color=GREEN, width=3))
        fig.update_layout(title="% improved (line) and number of hospitals (bars)",
                          xaxis=dict(title="Conditions penalized in Period 1", dtick=1),
                          yaxis=dict(title="% improved", range=[0, 105]),
                          yaxis2=dict(title="Hospitals", overlaying="y", side="right",
                                      showgrid=False))
        show(fig, 400)
    with col2:
        cp["Direction"] = np.where(cp["Improvement"] > 0, "Improved", "Got worse")
        fig = px.bar(cp, x="Conditions Penalized P1", y="Improvement", color="Direction",
                     text="Improvement", color_discrete_map={"Improved": GREEN, "Got worse": RED},
                     title="Avg ERR improvement by number of conditions penalized")
        fig.update_traces(texttemplate="%{text:+.3f}", textposition="outside")
        fig.update_xaxes(dtick=1, title="Conditions penalized in Period 1")
        fig.add_hline(y=0, line_color=GREY)
        show(fig, 400)
    r4 = a[["Conditions Penalized P1", "ERR Improvement"]].corr().iloc[0, 1]
    insight(f"Every extra penalized condition goes with more improvement (r = {r4:.2f}).")
    caution("Hospitals penalized on more conditions also started with higher ERR, so part of "
            "this pattern is regression to the mean.")

    st.markdown("---")
    st.subheader("Q5. Did government hospitals respond differently?")
    oa = a.dropna(subset=["Ownership"])
    og = H.group_summary(oa, ["Penalty Group", "Ownership"])
    col1, col2, col3 = st.columns([2, 2, 1.4])
    with col1:
        fig = px.bar(og, x="Penalty Group", y="Pct_Improved", color="Ownership",
                     barmode="group", text="Pct_Improved", color_discrete_sequence=TWO_COLORS,
                     category_orders={"Penalty Group": H.GROUP_ORDER},
                     title="% improved by penalty group & ownership")
        fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside")
        fig.update_yaxes(range=[0, 100], title="% improved")
        show(fig)
    with col2:
        fig = px.line(og, x="Penalty Group", y="Improvement", color="Ownership",
                      markers=True, color_discrete_sequence=TWO_COLORS,
                      category_orders={"Penalty Group": H.GROUP_ORDER},
                      title="Avg ERR improvement by penalty group & ownership")
        fig.add_hline(y=0, line_color=GREY)
        show(fig)
    with col3:
        po = oa[oa["Penalty Group"] == "High (>1%)"]["Ownership"].value_counts().reset_index()
        po.columns = ["Ownership", "Hospitals"]
        fig = px.pie(po, names="Ownership", values="Hospitals", hole=0.45,
                     color_discrete_sequence=TWO_COLORS,
                     title="Ownership of high-penalty hospitals")
        show(fig)
    p_own = H.interaction_p(oa, "Hospital Ownership")
    insight(f"Both ownership types follow the same pattern. Interaction test "
            f"(penalty × ownership): p = {H.fmt_p(p_own)} → "
            f"{'no significant difference' if p_own >= 0.05 else 'the effect differs'}. "
            "Government groups are small, so their bars move around more.")

# ==========================================================================
# TAB 5: BY CONDITION (Q6)
# ==========================================================================
with tabs[4]:
    st.subheader("Q6. Did a penalty on a condition lead to improvement on that same condition?")
    rows = []
    for c_, name in H.CONDITIONS.items():
        rows.append({"Condition": name,
                     "Penalized P1 (%)": a[f"{c_} Penalty P1"].mean() * 100,
                     "Penalized P2 (%)": a[f"{c_} Penalty P2"].mean() * 100,
                     "ERR P1": a[f"{c_} ERR P1"].mean(), "ERR P2": a[f"{c_} ERR P2"].mean(),
                     "Hospitals with data": a[f"{c_} Improvement"].notna().sum()})
    cs = pd.DataFrame(rows)

    col1, col2 = st.columns(2)
    with col1:
        long = cs.melt(id_vars="Condition", value_vars=["Penalized P1 (%)", "Penalized P2 (%)"],
                       var_name="Period", value_name="% penalized")
        long["Period"] = long["Period"].str.replace(" (%)", "").str.replace("Penalized ", "Period ")
        long["Period"] = long["Period"].map({"Period P1": "Period 1", "Period P2": "Period 2"})
        fig = px.bar(long, x="Condition", y="% penalized", color="Period", barmode="group",
                     text="% penalized", color_discrete_map=PERIOD_COLORS,
                     title="% of hospitals penalized on each condition")
        fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside")
        fig.update_yaxes(range=[0, 70])
        show(fig, 400)
    with col2:
        long = cs.melt(id_vars="Condition", value_vars=["ERR P1", "ERR P2"],
                       var_name="Period", value_name="Average ERR")
        long["Period"] = long["Period"].map({"ERR P1": "Period 1", "ERR P2": "Period 2"})
        fig = px.line(long, x="Period", y="Average ERR", color="Condition", markers=True,
                      title="Average ERR trend by condition")
        fig.add_hline(y=1, line_dash="dot", line_color=GREY)
        show(fig, 400)

    ce = H.condition_effects(a)
    col1, col2 = st.columns([3, 2])
    with col1:
        if not ce.empty:
            ce["Result"] = np.where(ce["p-value"] < 0.05, "Significant (p < .05)",
                                    "Not significant")
            ces = ce.sort_values("Effect of Being Penalized").copy()
            ces["CI"] = ces["Std. Error"] * 1.96
            fig = px.bar(ces, x="Effect of Being Penalized",
                         y="Condition", orientation="h", color="Result", error_x="CI",
                         color_discrete_map={"Significant (p < .05)": GREEN,
                                             "Not significant": GREY},
                         title="Extra improvement if penalized on that condition (95% CI)")
            fig.add_vline(x=0, line_color="black")
            fig.update_xaxes(title="Extra ERR improvement vs. similar non-penalized hospitals")
            show(fig, 400)
    with col2:
        if not ce.empty:
            tbl = ce[["Condition", "Hospitals", "Effect of Being Penalized", "p-value", "Significant"]].copy()
            tbl["p-value"] = tbl["p-value"].map(H.fmt_p)
            st.dataframe(tbl.style.format({"Effect of Being Penalized": "{:+.4f}",
                                           "Hospitals": "{:,}"}),
                         hide_index=True, use_container_width=True)
        insight("Penalties were linked to improvement for <b>heart failure</b> and "
                "<b>pneumonia</b>; heart attack was close; COPD and the surgical conditions "
                "showed no clear effect.")
        st.caption("Each row is a separate regression controlling for that condition's "
                   "Period 1 ERR.")

    st.markdown("#### Look closer at one condition")
    pick = st.selectbox("Condition", list(H.CONDITIONS.values()), index=3)
    code = [k for k, v in H.CONDITIONS.items() if v == pick][0]
    sub = a[[f"{code} Penalty P1", f"{code} Improvement", f"{code} ERR P1"]].dropna()
    sub["Status"] = sub[f"{code} Penalty P1"].map({1: "Penalized in P1", 0: "Not penalized in P1"})
    col1, col2 = st.columns(2)
    with col1:
        bs = sub.groupby("Status").agg(Improvement=(f"{code} Improvement", "mean"),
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
                           nbins=50, opacity=0.6, color_discrete_map=STATUS_COLORS,
                           title=f"{pick}: distribution of ERR improvement")
        fig.add_vline(x=0, line_dash="dash", line_color=RED)
        fig.update_xaxes(title="ERR improvement (P1 − P2)")
        show(fig, 380)
    caution("Raw comparisons here do not control for starting ERR. The bar chart above "
            "(regression) is the fair comparison.")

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
        c[0].metric("Penalty P1", pct(h["Penalty P1 (%)"], 2),
                    f"National avg {a['Penalty P1 (%)'].mean():.2f}%", delta_color="off")
        c[1].metric("Penalty P2", pct(h["Penalty P2 (%)"], 2),
                    None if pd.isna(h["Penalty P2 (%)"]) or pd.isna(h["Penalty P1 (%)"])
                    else f"{h['Penalty P2 (%)'] - h['Penalty P1 (%)']:+.2f} pts",
                    delta_color="inverse")
        c[2].metric("Avg ERR P1 → P2", f"{num(h['ERR P1 Avg'])} → {num(h['ERR P2 Avg'])}")
        c[3].metric("ERR improvement", num(h["ERR Improvement"], 4),
                    "Improved" if h["ERR Improvement"] > 0 else "Same or worse",
                    delta_color="normal" if h["ERR Improvement"] > 0 else "inverse")
        c[4].metric("Star rating", "–" if pd.isna(h["Hospital Rating"])
                    else f"{int(h['Hospital Rating'])} ★")
        st.caption(f"{h.get('City', '')}, {h['State']} · {h['Ownership'] if pd.notna(h['Ownership']) else 'Ownership n/a'}"
                   f" · {h['Emergency'] if pd.notna(h['Emergency']) else ''} · "
                   f"Penalty group: {h['Penalty Group']} · Conditions penalized P1: "
                   f"{'' if pd.isna(h['Conditions Penalized P1']) else int(h['Conditions Penalized P1'])}")

        rows = []
        for c_, name in H.CONDITIONS.items():
            rows.append({"Condition": name,
                         "Penalized P1": "Yes" if h[f"{c_} Penalty P1"] == 1 else ("No" if h[f"{c_} Penalty P1"] == 0 else "–"),
                         "ERR P1": h[f"{c_} ERR P1"], "ERR P2": h[f"{c_} ERR P2"],
                         "Improvement": h[f"{c_} Improvement"],
                         "State avg improvement": state_avg[f"{c_} Improvement"].mean()})
        hc = pd.DataFrame(rows)
        col1, col2 = st.columns([3, 2])
        with col1:
            long = hc.melt(id_vars="Condition", value_vars=["ERR P1", "ERR P2"],
                           var_name="Period", value_name="ERR").dropna()
            long["Period"] = long["Period"].map({"ERR P1": "Period 1", "ERR P2": "Period 2"})
            fig = px.bar(long, x="Condition", y="ERR", color="Period", barmode="group",
                         color_discrete_map=PERIOD_COLORS, text="ERR",
                         title="This hospital's ERR by condition")
            fig.update_traces(texttemplate="%{text:.3f}", textposition="outside")
            fig.add_hline(y=1, line_dash="dot", line_color=RED,
                          annotation_text="1.00 = expected")
            show(fig, 380)
        with col2:
            st.dataframe(hc.style.format({"ERR P1": "{:.4f}", "ERR P2": "{:.4f}",
                                          "Improvement": "{:+.4f}",
                                          "State avg improvement": "{:+.4f}"}, na_rep="–"),
                         hide_index=True, use_container_width=True)
            st.caption("Blank (–) = CMS did not report the value (usually too few cases).")

    st.markdown("---")
    st.subheader("Filtered data table")
    show_cols = ["Hospital ID", "Hospital Name", "State", "Ownership", "Emergency",
                 "Hospital Rating", "MSPB Score", "Penalty Group", "Penalty P1 (%)",
                 "Penalty P2 (%)", "Conditions Penalized P1", "ERR P1 Avg", "ERR P2 Avg",
                 "ERR Improvement"]
    tbl = a[show_cols].sort_values("Penalty P1 (%)", ascending=False)
    st.dataframe(tbl, hide_index=True, use_container_width=True, height=380)
    st.download_button("⬇️ Download filtered data (CSV)", tbl.to_csv(index=False),
                       file_name="hrrp_filtered_hospitals.csv", mime="text/csv")

# ==========================================================================
# TAB 7: KEY FINDINGS
# ==========================================================================
with tabs[6]:
    st.subheader("Answers to the research questions")
    st.caption("Written for the full dataset (2,795 hospitals). The live numbers in the other "
               "tabs update with your filters.")
    st.markdown("""
#### 🎯 Main question: Do hospitals facing greater HRRP penalties show better readmission performance later?
**Yes, but less than it first appears.** Only 17% of hospitals with no penalty improved, compared to 81%
of hospitals with a high penalty. After controlling for starting ERR, ownership and emergency services,
the penalty effect shrank by about two-thirds but stayed significant (B = 0.013, p < .0001).
Part of the raw pattern is regression to the mean. This shows a relationship, not proof of cause.

#### ⭐ Q1. Do higher-rated hospitals have lower ERR?
**Yes.** ERR falls steadily from 1-star (1.037) to 5-star (0.976) hospitals, but rating is not linked
to how much hospitals improved.

#### 💲 Q2. Do hospitals that spend more have worse ERR?
**Slightly.** Higher MSPB goes with slightly higher ERR (r ≈ 0.20), with almost no link to improvement.

#### 💲 Q3. Did the penalty work differently by spending?
**No.** High- and low-spending hospitals followed the same pattern (interaction p = .929).

#### 📋 Q4. Were hospitals penalized on more conditions more likely to improve?
**Yes.** From 16% improved (0 conditions) to 91% (all 6), though these hospitals also started worse.

#### 🏛️ Q5. Did government hospitals respond differently?
**No.** Similar improvement at every penalty level (interaction p = .984).

#### 🩺 Q6. Did a condition-specific penalty lead to improvement on that condition?
**Partly.** Yes for heart failure and pneumonia (p < .001); close for heart attack (p = .065);
no clear effect for COPD, CABG and hip/knee replacement.
""")
    caution("Limitations: Period 2 includes COVID-19 and CMS rule changes; missing data for "
            "low-volume conditions; star ratings include readmission measures; only two periods.")
