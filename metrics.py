"""The metric layer. Every number in the app is calculated here, never by the AI."""
from pathlib import Path
import pandas as pd

DATA = Path(__file__).with_name("campaign_daily_clean.csv")
WINDOW = 14          # days in each comparison period
MIN_DAYS = 2 * WINDOW


def load():
    return pd.read_csv(DATA, parse_dates=["date"])


def kpis(df):
    s = df[["impressions", "clicks", "spend", "conversions", "attributed_revenue"]].sum()
    div = lambda a, b: a / b if b else None
    return {"spend": s.spend, "Spend per day": div(s.spend, df.date.nunique()), "impressions": s.impressions, "clicks": s.clicks, "conversions": s.conversions,
            "CPM": div(s.spend * 1000, s.impressions), "CTR": div(s.clicks, s.impressions),
            "CPC": div(s.spend, s.clicks), "Conversion rate": div(s.conversions, s.clicks),
            "CPA": div(s.spend, s.conversions), "Revenue per conversion": div(s.attributed_revenue, s.conversions),
            "ROAS": div(s.attributed_revenue, s.spend)}


def periods(df, end):
    day = pd.Timedelta(days=1)
    return {"current": (end - (WINDOW - 1) * day, end),
            "before": (end - (2 * WINDOW - 1) * day, end - WINDOW * day)}


def analyse(data, campaign):
    """Return the facts for one campaign: evidence with IDs, warnings and period dates."""
    end = data.date.max()
    c = data[data.campaign_id == campaign]
    p = periods(c, end)
    valid = c[c.is_valid]
    usable = valid[~valid.flag_missing_revenue]
    cut = lambda d, k: d[(d.date >= p[k][0]) & (d.date <= p[k][1])]
    days = c.date.nunique()
    out = {"periods": p, "days": days, "enough_data": days >= MIN_DAYS, "warnings": [], "evidence": {}, "daily": usable}

    recent = cut(valid, "current")
    missing = recent[recent.flag_missing_revenue]
    if len(missing):
        d = sorted(missing.date.dt.strftime("%b %d").unique())
        out["warnings"].append(f"Revenue is missing on {', '.join(d)}. These days are left out of every number below.")
    if len(c) != len(valid):
        out["warnings"].append(f"{len(c) - len(valid)} rows with more clicks than impressions are left out.")
    zero = recent.groupby("date").conversions.sum()
    zero = zero[zero == 0]
    if len(zero):
        out["warnings"].append(f"No conversions at all on {', '.join(zero.index.strftime('%b %d'))}.")

    def add(i, label, metric, now, before):
        out["evidence"][i] = {"label": label, "metric": metric, "now": now, "before": before,
                              "change": (now / before - 1) if now is not None and before else None}

    if not out["enough_data"]:
        out["warnings"].append(f"Only {days} days of data. A comparison needs {MIN_DAYS}.")
        out["overall"] = {"now": kpis(cut(usable, "current")), "before": None}
        add("E1", "Days of data available", "days", days, None)
        return out

    now, before = kpis(cut(usable, "current")), kpis(cut(usable, "before"))
    out["overall"] = {"now": now, "before": before}
    for i, m in enumerate(["ROAS", "Spend per day", "CPM", "CTR", "Conversion rate", "Revenue per conversion"], 1):
        add(f"E{i}", "Whole campaign", m, now[m], before[m])
    n = 7
    for dim in ["audience", "device", "creative_id"]:
        for seg in sorted(c[dim].unique()):
            a, b = kpis(cut(usable[usable[dim] == seg], "current")), kpis(cut(usable[usable[dim] == seg], "before"))
            for m in ["ROAS", "Conversion rate", "CTR"]:
                add(f"E{n}", f"{dim.replace('_id', '').title()}: {seg}", m, a[m], b[m]); n += 1
            add(f"E{n}", f"{dim.replace('_id', '').title()}: {seg}", "Share of spend", a["spend"] / now["spend"], b["spend"] / before["spend"]); n += 1
    if len(missing):
        a, b = kpis(cut(valid, "current")), kpis(cut(valid, "before"))
        add(f"E{n}", "If missing revenue were counted as zero (misleading)", "ROAS", a["ROAS"], b["ROAS"])
    return out


def show(metric, v):
    if v is None or pd.isna(v):
        return "n/a"
    if metric in ("CTR", "Conversion rate", "Share of spend"):
        return f"{v:.1%}"
    if metric in ("spend", "Spend per day", "impressions", "clicks", "conversions", "days"):
        return f"${v:,.0f}" if metric.lower().startswith("spend") else f"{v:,.0f}"
    return f"{v:.2f}" if metric == "ROAS" else f"${v:,.2f}"


def show_change(metric, now, before):
    """Shares are compared in percentage points, everything else in percent."""
    if now is None or not before:
        return ""
    v = (now - before) * 100 if metric == "Share of spend" else (now / before - 1) * 100
    unit = " points" if metric == "Share of spend" else "%"
    return "no change" if abs(v) < 0.5 else f"{v:+.0f}{unit}"
