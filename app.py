
    
  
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

