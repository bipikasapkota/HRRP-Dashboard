"""
Data loading and statistics for the HRRP Streamlit dashboard.
Pure pandas / numpy, so it can be tested without Streamlit.
Every calculation mirrors the SAS program (HRRP_Project.sas).
"""
import numpy as np
import pandas as pd

CONDITIONS = {
    "AMI": "Heart Attack (AMI)",
    "CABG": "CABG Surgery",
    "COPD": "COPD",
    "HF": "Heart Failure",
    "HipKnee": "Hip/Knee Replacement",
    "PN": "Pneumonia",
}
GROUP_ORDER = ["None", "Low (0-0.5%)", "Medium (0.5-1%)", "High (>1%)"]
RATING_ORDER = ["1 star", "2 stars", "3 stars", "4 stars", "5 stars"]


# --------------------------------------------------------------------------
# Loading and preparing
# --------------------------------------------------------------------------
def load_raw(source) -> pd.DataFrame:
    """Read the Excel file (path or uploaded file) and tidy column names."""
    df = pd.read_excel(source, sheet_name=0)
    df.columns = [" ".join(str(c).split()) for c in df.columns]   # strip spaces/tabs
    df = df[df["Hospital ID"].notna()].copy()                      # drop blank rows
    return df


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    """Create the same analysis variables as SAS Step 2 and Step 6."""
    d = df.copy()
    C = list(CONDITIONS)

    d["ERR P1 Avg"] = d[[f"{c} ERR P1" for c in C]].mean(axis=1)
    d["ERR P2 Avg"] = d[[f"{c} ERR P2" for c in C]].mean(axis=1)
    d["ERR Change Avg"] = d[[f"{c} ERR Change" for c in C]].mean(axis=1)
    d["ERR Improvement"] = -d["ERR Change Avg"]          # positive = improved

    for c in C:
        d[f"{c} Improvement"] = -d[f"{c} ERR Change"]

    d["Conditions Penalized P1"] = d[[f"{c} Penalty P1" for c in C]].sum(axis=1, min_count=1)
    d["Conditions Penalized P2"] = d[[f"{c} Penalty P2" for c in C]].sum(axis=1, min_count=1)

    d["Penalty P1 (%)"] = d["Payment Reduction P1"] * 100
    d["Penalty P2 (%)"] = d["Payment Reduction P2"] * 100

    pr = d["Payment Reduction P1"]
    d["Penalty Group"] = np.select(
        [pr.isna(), pr == 0, pr <= 0.005, pr <= 0.01],
        ["", "None", "Low (0-0.5%)", "Medium (0.5-1%)"],
        default="High (>1%)",
    )
    d.loc[pr.isna(), "Penalty Group"] = np.nan
    d["Penalty Group"] = pd.Categorical(d["Penalty Group"], GROUP_ORDER, ordered=True)

    d["Improved"] = np.where(d["ERR Improvement"].isna(), np.nan,
                             (d["ERR Improvement"] > 0).astype(float))

    d["Ownership"] = d["Hospital Ownership"].map({0: "Non-Government", 1: "Government"})
    d["Emergency"] = d["Emergency Services"].map({0: "No ER", 1: "Has ER"})
    d["Rating Label"] = d["Hospital Rating"].map(
        {1: "1 star", 2: "2 stars", 3: "3 stars", 4: "4 stars", 5: "5 stars"})

    ms = d["MSBP Score"] if "MSBP Score" in d else d.get("MSPB Score")
    d["MSPB Score"] = ms
    d["Spending Group"] = np.where(ms < 1, "Low spending (<1.00)", "High spending (>=1.00)")
    d.loc[ms.isna(), "Spending Group"] = np.nan
    return d


def analysis_sample(d: pd.DataFrame) -> pd.DataFrame:
    """Hospitals with a P1 penalty and an ERR improvement (N = 2,795)."""
    return d[d["Payment Reduction P1"].notna() & d["ERR Improvement"].notna()].copy()


# --------------------------------------------------------------------------
# Statistics
# --------------------------------------------------------------------------
def ols(df: pd.DataFrame, y: str, xs: list) -> dict:
    """Ordinary least squares with standard errors, t, p (normal approx.)."""
    from math import erf, sqrt
    sub = df[[y] + xs].dropna()
    n = len(sub)
    X = np.column_stack([np.ones(n)] + [sub[x].astype(float).values for x in xs])
    yv = sub[y].astype(float).values
    k = X.shape[1]
    if n <= k:
        return {"n": n, "r2": np.nan, "table": pd.DataFrame()}
    beta, *_ = np.linalg.lstsq(X, yv, rcond=None)
    resid = yv - X @ beta
    s2 = resid @ resid / (n - k)
    se = np.sqrt(np.diag(s2 * np.linalg.pinv(X.T @ X)))
    t = beta / se
    p = np.array([2 * (1 - 0.5 * (1 + erf(abs(v) / sqrt(2)))) for v in t])
    r2 = 1 - (resid @ resid) / ((yv - yv.mean()) @ (yv - yv.mean()))
    table = pd.DataFrame({"Variable": ["Intercept"] + xs, "Estimate": beta,
                          "Std. Error": se, "t": t, "p-value": p})
    return {"n": n, "r2": r2, "table": table}


def group_summary(df: pd.DataFrame, by, extra=None) -> pd.DataFrame:
    """Mean ERR P1, P2, improvement, % improved and 95% CI by group."""
    by = [by] if isinstance(by, str) else list(by)
    g = df.groupby(by, observed=True)
    out = g.agg(Hospitals=("ERR Improvement", "size"),
                ERR_P1=("ERR P1 Avg", "mean"),
                ERR_P2=("ERR P2 Avg", "mean"),
                Improvement=("ERR Improvement", "mean"),
                SD=("ERR Improvement", "std"),
                Pct_Improved=("Improved", "mean")).reset_index()
    out["CI"] = 1.96 * out["SD"] / np.sqrt(out["Hospitals"])
    out["Pct_Improved"] *= 100
    return out


def condition_effects(df: pd.DataFrame) -> pd.DataFrame:
    """SAS Q6: improvement on a condition ~ penalized on it + its P1 ERR."""
    rows = []
    for c, name in CONDITIONS.items():
        res = ols(df, f"{c} Improvement", [f"{c} Penalty P1", f"{c} ERR P1"])
        if res["table"].empty:
            continue
        r = res["table"].iloc[1]
        rows.append({"Condition": name, "Hospitals": res["n"],
                     "Effect of Being Penalized": r["Estimate"],
                     "Std. Error": r["Std. Error"], "p-value": r["p-value"],
                     "Significant": "Yes" if r["p-value"] < 0.05 else "No"})
    return pd.DataFrame(rows)


def interaction_p(df: pd.DataFrame, moderator: str) -> float:
    """p-value of Penalty x moderator, controlling for starting ERR."""
    sub = df[["ERR Improvement", "Penalty P1 (%)", "ERR P1 Avg", moderator]].dropna().copy()
    sub["Interaction"] = sub["Penalty P1 (%)"] * sub[moderator]
    res = ols(sub, "ERR Improvement",
              ["Penalty P1 (%)", "ERR P1 Avg", moderator, "Interaction"])
    if res["table"].empty:
        return np.nan
    return float(res["table"].iloc[-1]["p-value"])


def fmt_p(p: float) -> str:
    if pd.isna(p):
        return "n/a"
    return "< .0001" if p < 0.0001 else f"{p:.4f}".lstrip("0")
