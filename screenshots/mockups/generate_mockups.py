"""Render dashboard DESIGN MOCKUPS (PNG) for customer-360-analytics.

These are design mockups, not Power BI or Tableau screenshots. Every number is computed here
from the synthetic sample (data/sample/telco_churn_sample.csv) by running the repo's own SQL
layer (sql/01..05) in an in-memory SQLite database, plus the churn model scores written by
python/churn_model.py (data/output/churn_scores.csv).

    python sql/run_all.py                 # optional, builds the gold layer on disk
    python python/churn_model.py          # required once: writes data/output/churn_scores.csv
    python screenshots/mockups/generate_mockups.py

Needs matplotlib, pandas, numpy. Deterministic (no randomness; seed fixed anyway).
Layout follows DashboardLayout.md and TableauStory.md.
"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

import pandas as pd

# ============================================================================
# Mockup kit (shared across portfolio repos; copied verbatim into each
# generate_mockups.py so every repo stays self-contained).
# Neutral dashboard canvas: title bar, filter pills, KPI cards, chart panels,
# footer watermark. Deliberately NOT styled like any BI product's UI.
# Layout units are logical pixels on a 1600 x 900 canvas, saved at 2x.
# ============================================================================
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.patches import FancyBboxPatch, PathPatch  # noqa: E402
from matplotlib.path import Path as MPath  # noqa: E402

W, H = 1600, 900
SCALE = 2  # saved at 2x -> 3200 x 1800 px
NL = chr(10)  # newline for multi-line tick labels

# Palette (validated reference categorical order; light mode)
PAGE, SURFACE = "#f5f6f8", "#ffffff"
INK, INK2, INK3 = "#191919", "#5f6368", "#8a9097"
GRID, BASE, BORDER = "#e7e7e7", "#c2c2c2", "#e1e4e8"
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
MAGENTA, GREEN, VIOLET, RED = "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"
SERIES = [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED]
NEUTRAL = "#aab0b8"          # de-emphasis / "everything else"
BLUE_LIGHT = "#84b9f3"       # forecast tint (ordinal-safe step 250)
DARK_RED, AMBER = "#b3261e", "#f2a600"
GOOD_TXT, BAD_TXT = "#006c10", "#b3261e"
SEQ = ["#eef5fe", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
SEQ_CMAP = LinearSegmentedColormap.from_list("seq_blue", SEQ)
DIV_CMAP = LinearSegmentedColormap.from_list("div", ["#c0392b", "#f1948a", "#efefef", "#84b9f3", "#1757ac"])

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": BASE,
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "axes.titlesize": 10,
    "text.parse_math": False,  # "$" is currency here, never mathtext
})


# ---------------------------------------------------------------- formatting
def money(v, cur="$", dec=None):
    a = abs(v)
    sign = "-" if v < 0 else ""
    if a >= 1e6:
        return f"{sign}{cur}{a / 1e6:.{2 if dec is None else dec}f}M"
    if a >= 1e4 or (a >= 1e3 and dec is not None and dec > 0):
        return f"{sign}{cur}{a / 1e3:.{1 if dec is None else dec}f}K"
    return f"{sign}{cur}{a:,.{0 if dec is not None else 2}f}"


def num(v, dec=0):
    a = abs(v)
    if a >= 1e6:
        return f"{v / 1e6:.2f}M"
    if a >= 1e4:
        return f"{v / 1e3:.1f}K"
    return f"{v:,.{dec}f}"


def pct(v, dec=1):
    return f"{v * 100:.{dec}f}%"


def signed_pct(v, dec=1):
    return f"{'+' if v >= 0 else ''}{v * 100:.{dec}f}%"


def k_axis(ax, axis="y", cur=""):
    from matplotlib.ticker import FuncFormatter

    def f(v, _):
        lim = max(abs(x) for x in (ax.get_ylim() if axis == "y" else ax.get_xlim()))
        sg, a = ("-" if v < 0 else ""), abs(v)
        if a < 1e-9:
            return f"{cur}0"
        if lim >= 2e6:
            return f"{sg}{cur}{a / 1e6:.1f}M"
        if lim >= 1e4:
            return f"{sg}{cur}{a / 1e3:.0f}K"
        return f"{sg}{cur}{a:,.0f}"
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(FuncFormatter(f))


def pct_axis(ax, axis="y", dec=0):
    from matplotlib.ticker import FuncFormatter
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(FuncFormatter(lambda v, _: f"{v * 100:.{dec}f}%"))


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, title, subtitle, watermark_tool, source_note):
        self.fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
        self.fig.patch.set_facecolor(PAGE)
        bg = self.fig.add_axes([0, 0, 1, 1])
        bg.set_xlim(0, W)
        bg.set_ylim(H, 0)
        bg.axis("off")
        bg.set_zorder(-10)
        self.bg = bg
        # title bar
        self.box(0, 0, W, 58, fc=SURFACE, ec="none", r=0)
        bg.plot([0, W], [58, 58], color=BORDER, lw=1)
        bg.add_patch(FancyBboxPatch((24, 19), 6, 20, boxstyle="round,pad=0,rounding_size=2", fc=BLUE, ec="none"))
        self.text(40, 29, title, size=15.5, weight="bold", va="center")
        self.text(W - 24, 29, subtitle, size=9, color=INK2, ha="right", va="center")
        # footer
        self.text(24, H - 14, source_note, size=7.5, color=INK3, va="center")
        self.text(W - 24, H - 14,
                  f"Design mockup - synthetic sample data - not a {watermark_tool} screenshot",
                  size=7.5, color=INK3, ha="right", va="center", style="italic")

    # primitives (logical px, origin top-left)
    def box(self, x, y, w, h, fc=SURFACE, ec=BORDER, r=8, lw=1, z=0):
        p = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}" if r else "square,pad=0",
                           fc=fc, ec=ec, lw=lw, zorder=z)
        self.bg.add_patch(p)
        return p

    def text(self, x, y, s, size=9, color=INK, ha="left", va="baseline", weight="normal", **kw):
        return self.bg.text(x, y, s, fontsize=size, color=color, ha=ha, va=va, fontweight=weight, **kw)

    def measure(self, t):
        """Rendered width of a text artist in logical px (figure dpi 100 = 1 px per logical px)."""
        r = self.fig.canvas.get_renderer()
        return t.get_window_extent(renderer=r).width * 100 / self.fig.dpi

    def pills(self, x, y, items, h=26, gap=8):
        """Filter controls as plain pills: [(label, value), ...]. Returns end x."""
        for label, value in items:
            t1 = self.text(x + 12, y + h / 2, f"{label}:", size=8.5, color=INK2, va="center", zorder=2)
            lw = self.measure(t1)
            t2 = self.text(x + 17 + lw, y + h / 2, value, size=8.5, color=INK, va="center", weight="bold", zorder=2)
            w = 29 + lw + self.measure(t2)
            self.box(x, y, w, h, fc=SURFACE, ec=BORDER, r=h / 2, z=1)
            x += w + gap
        return x

    def rail(self, x, y, w, h, groups):
        """Left filter rail: [(label, value), ...] stacked."""
        self.box(x, y, w, h)
        self.text(x + 14, y + 24, "Filters", size=10, weight="bold", va="center")
        cy = y + 48
        for label, value in groups:
            self.text(x + 14, cy, label, size=8, color=INK2, va="center")
            self.box(x + 12, cy + 9, w - 24, 24, fc=PAGE, ec=BORDER, r=12)
            self.text(x + 24, cy + 21, value, size=8.5, va="center")
            self.text(x + w - 24, cy + 21, "v", size=7, color=INK3, va="center", ha="right")
            cy += 58

    def kpi(self, x, y, w, h, label, value, sub=None, sub_color=INK2, value_size=19, note=None):
        self.box(x, y, w, h)
        self.text(x + 14, y + 22, label, size=8.5, color=INK2, va="center")
        self.text(x + 14, y + 22 + (h - 22) * 0.45, value, size=value_size, weight="bold", va="center")
        if sub:
            self.text(x + 14, y + h - 14, sub, size=8, color=sub_color, va="center")
        if note:
            self.text(x + w - 12, y + 22, note, size=7, color=INK3, va="center", ha="right", style="italic")

    def panel(self, x, y, w, h, title, subtitle=None, pad=(60, 56, 20, 34), axes=True):
        """Card with a message title; returns a matplotlib axes inside it (or None)."""
        self.box(x, y, w, h)
        self.text(x + 14, y + 22, title, size=10.5, weight="bold", va="center")
        if subtitle:
            self.text(x + 14, y + 39, subtitle, size=8, color=INK2, va="center")
        if not axes:
            return None
        l, t, r, b = pad
        ax = self.fig.add_axes([(x + l) / W, 1 - (y + h - b) / H, (w - l - r) / W, (h - t - b) / H])
        style_ax(ax)
        return ax

    def legend(self, x, y, items, kind="sq", gap=18):
        for label, color in items:
            if kind == "line":
                self.bg.plot([x, x + 16], [y, y], color=color, lw=2, solid_capstyle="round")
                x += 22
            elif kind == "dash":
                self.bg.plot([x, x + 16], [y, y], color=color, lw=2, ls=(0, (3, 2)))
                x += 22
            else:
                self.bg.add_patch(FancyBboxPatch((x, y - 5), 10, 10, boxstyle="round,pad=0,rounding_size=2",
                                                 fc=color, ec="none"))
                x += 15
            t = self.text(x, y, label, size=8, color=INK2, va="center")
            x += 6.0 * len(label) + gap
        return x

    def table(self, x, y, w, cols, rows, widths, aligns=None, row_h=24, hdr_h=26, size=8.5, cell_style=None):
        """Plain table. cell_style(ri, ci, value) -> dict(color=, weight=, bg=) or None."""
        aligns = aligns or ["left"] * len(cols)
        tot = sum(widths)
        xs = [x]
        for wd in widths[:-1]:
            xs.append(xs[-1] + w * wd / tot)
        cw = [w * wd / tot for wd in widths]
        for ci, c in enumerate(cols):
            tx = xs[ci] + (cw[ci] - 6 if aligns[ci] == "right" else 6)
            self.text(tx, y + hdr_h / 2, c, size=size - 0.5, color=INK2, weight="bold", va="center", ha=aligns[ci])
        self.bg.plot([x, x + w], [y + hdr_h, y + hdr_h], color=BASE, lw=1)
        cy = y + hdr_h
        for ri, row in enumerate(rows):
            for ci, v in enumerate(row):
                st = (cell_style(ri, ci, v) if cell_style else None) or {}
                if st.get("bg"):
                    self.box(xs[ci] + 2, cy + 3, cw[ci] - 4, row_h - 6, fc=st["bg"], ec="none", r=3)
                tx = xs[ci] + (cw[ci] - 6 if aligns[ci] == "right" else 6)
                self.text(tx, cy + row_h / 2, str(v), size=size, color=st.get("color", INK), va="center",
                          ha=aligns[ci], weight=st.get("weight", "normal"))
            cy += row_h
            self.bg.plot([x, x + w], [cy, cy], color=GRID, lw=0.8)
        return cy

    def save(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.fig.savefig(path, dpi=100 * SCALE, facecolor=PAGE)
        plt.close(self.fig)
        print(f"wrote {path.name}")


def style_ax(ax, grid="y"):
    ax.set_facecolor("none")
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(BASE)
    ax.tick_params(length=0, pad=4)
    if grid:
        ax.grid(axis=grid, color=GRID, lw=0.8)
        ax.set_axisbelow(True)


def _px_to_data(ax, px):
    """Return (dx, dy) data units equal to px logical pixels (limits must be final)."""
    inv = ax.transData.inverted()
    a = inv.transform((0, 0))
    b = inv.transform((px, px))
    return abs(b[0] - a[0]), abs(b[1] - a[1])


def rbar(ax, pos, base, end, thick, color, orient="v", r_px=4, z=3, alpha=1.0):
    """Bar with 4px rounded data-end, square at the baseline. thick in data units."""
    if end == base:
        return
    rx, ry = _px_to_data(ax, r_px)
    if orient == "v":
        x0, x1 = pos - thick / 2, pos + thick / 2
        s = 1 if end > base else -1
        rx = min(rx, thick / 2)
        ry = min(ry, abs(end - base))
        verts = [(x0, base), (x0, end - s * ry), (x0, end), (x0 + rx, end), (x1 - rx, end), (x1, end),
                 (x1, end - s * ry), (x1, base), (x0, base)]
    else:
        y0, y1 = pos - thick / 2, pos + thick / 2
        s = 1 if end > base else -1
        ry = min(ry, thick / 2)
        rx = min(rx, abs(end - base))
        verts = [(base, y0), (end - s * rx, y0), (end, y0), (end, y0 + ry), (end, y1 - ry), (end, y1),
                 (end - s * rx, y1), (base, y1), (base, y0)]
    codes = [MPath.MOVETO, MPath.LINETO, MPath.CURVE3, MPath.CURVE3, MPath.LINETO, MPath.CURVE3, MPath.CURVE3,
             MPath.LINETO, MPath.CLOSEPOLY]
    ax.add_patch(PathPatch(MPath(verts, codes), fc=color, ec="none", zorder=z, alpha=alpha))


def thick_px(ax, px, orient="v"):
    dx, dy = _px_to_data(ax, px)
    return dx if orient == "v" else dy


def bars(ax, cats, vals, color=BLUE, orient="v", max_px=24, slot_frac=0.6, colors=None, labels=None,
         label_fmt=None, label_size=8.5, lim=None):
    """Simple bar chart with capped thickness, rounded ends and selective labels."""
    n = len(cats)
    pos = np.arange(n)
    vmin = min(0, min(vals))
    vmax = max(0, max(vals))
    span = vmax - vmin if vmax > vmin else 1
    if orient == "v":
        ax.set_xlim(-0.6, n - 0.4)
        ax.set_ylim(*(lim or (vmin - (0.08 * span if vmin < 0 else 0), vmax + 0.14 * span)))
        ax.set_xticks(pos, cats)
    else:
        ax.set_ylim(n - 0.4, -0.6)
        ax.set_xlim(*(lim or (vmin - (0.12 * span if vmin < 0 else 0), vmax + 0.18 * span)))
        ax.set_yticks(pos, cats)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", color=GRID, lw=0.8)
    t = min(slot_frac, thick_px(ax, max_px, orient))
    for i, v in enumerate(vals):
        c = colors[i] if colors else color
        rbar(ax, i, 0, v, t, c, orient)
        if label_fmt and (labels is None or labels[i]):
            s = label_fmt(v)
            if orient == "v":
                ax.text(i, v + (0.02 * span if v >= 0 else -0.02 * span), s, ha="center",
                        va="bottom" if v >= 0 else "top", fontsize=label_size, color=INK)
            else:
                ax.text(v + (0.015 * span if v >= 0 else -0.015 * span), i, s, va="center",
                        ha="left" if v >= 0 else "right", fontsize=label_size, color=INK)
    return t


def end_dot(ax, x, y, color):
    ax.plot([x], [y], "o", ms=8.5, mfc=color, mec=SURFACE, mew=2, zorder=5)


def line(ax, x, y, color=BLUE, ls="-", lw=2, z=4, label=None):
    return ax.plot(x, y, color=color, lw=lw, ls=ls, solid_capstyle="round", solid_joinstyle="round", zorder=z,
                   label=label)


def heat(ax, data, row_labels, col_labels, cmap=SEQ_CMAP, vmin=None, vmax=None, fmt=None, size=7.5, gap=2,
         mask=None):
    """Heatmap with 2px surface gaps; text ink chosen by cell luminance."""
    data = np.asarray(data, dtype=float)
    m = np.ma.masked_invalid(data)
    vmin = np.nanmin(data) if vmin is None else vmin
    vmax = np.nanmax(data) if vmax is None else vmax
    ax.pcolormesh(m, cmap=cmap, vmin=vmin, vmax=vmax, edgecolors=SURFACE, linewidth=gap)
    ax.set_xlim(0, data.shape[1])
    ax.set_ylim(data.shape[0], 0)
    ax.set_xticks(np.arange(data.shape[1]) + 0.5, col_labels)
    ax.set_yticks(np.arange(data.shape[0]) + 0.5, row_labels)
    ax.grid(False)
    ax.spines["bottom"].set_visible(False)
    if fmt:
        for i in range(data.shape[0]):
            for j in range(data.shape[1]):
                v = data[i, j]
                if np.isnan(v):
                    continue
                frac = (v - vmin) / (vmax - vmin) if vmax > vmin else 0
                ax.text(j + 0.5, i + 0.5, fmt(v), ha="center", va="center", fontsize=size,
                        color="#ffffff" if frac > 0.55 else INK)


def seg_bar(cv, x, y, w, h, parts, fmt=lambda v, s: f"{s * 100:.0f}%", gap=2):
    """Tall segmented bar (one whole split in parts): [(label, value, color), ...]."""
    tot = sum(p[1] for p in parts)
    cx = x
    for label, v, c in parts:
        pw = w * v / tot
        if pw <= 0:
            continue
        cv.box(cx, y, max(pw - gap, 1), h, fc=c, ec="none", r=4)
        s = fmt(v, v / tot)
        if pw > 7 * len(s) + 12:
            ink = "#0b0b0b" if c in (YELLOW, AMBER, "#fbb315") else "#ffffff"
            cv.text(cx + 8, y + h / 2, s, size=8.5, color=ink, va="center", weight="bold")
        cx += pw
# ============================================================================
# end of mockup kit
# ============================================================================

np.random.seed(42)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC = "Source: synthetic 500-row sample (data/sample/telco_churn_sample.csv) -> repo SQL views + python/churn_model.py"
RISK_COL = {"High": DARK_RED, "Medium": AMBER, "Low": NEUTRAL}
TIERS = ["Bronze", "Silver", "Gold", "Platinum"]
CONTRACTS = ["Month-to-month", "One year", "Two year"]


def load():
    spec = importlib.util.spec_from_file_location("run_all", ROOT / "sql" / "run_all.py")
    ra = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ra)
    con = sqlite3.connect(":memory:")
    ra.load_raw(con, ROOT / "data" / "sample" / "telco_churn_sample.csv")
    for s in ra.SCRIPTS:
        con.executescript((ROOT / "sql" / s).read_text(encoding="utf-8"))
    q = lambda sql: pd.read_sql_query(sql, con)  # noqa: E731
    d = {
        "kpi": q("SELECT * FROM vw_kpi_overview").iloc[0],
        "contract": q("SELECT * FROM vw_churn_by_contract"),
        "tenure": q("SELECT * FROM vw_retention_by_tenure"),
        "backtest": q("SELECT * FROM vw_risk_segment_backtest"),
        "matrix": q("SELECT * FROM vw_risk_value_matrix"),
        "drivers": q("SELECT * FROM vw_churn_drivers"),
        "cust": q("""
            SELECT dcu.customer_id, dc.contract_type, di.internet_service, f.tenure_months, f.monthly_charges,
                   f.addon_count, f.is_active, f.is_churned, s.risk_segment, s.value_tier, s.clv_predicted
            FROM fact_customer_snapshot f
            JOIN dim_customer dcu ON dcu.customer_key = f.customer_key
            JOIN dim_contract dc ON dc.contract_key = f.contract_key
            JOIN dim_internet_service di ON di.internet_service_key = f.internet_service_key
            JOIN seg_customer s ON s.customer_key = f.customer_key"""),
    }
    scores_path = ROOT / "data" / "output" / "churn_scores.csv"
    if not scores_path.exists():
        sys.exit("data/output/churn_scores.csv missing - run `python python/churn_model.py` first")
    sc = pd.read_csv(scores_path)
    d["cust"] = d["cust"].merge(sc[["customer_id", "churn_probability", "risk_decile", "model_risk_band",
                                    "expected_annual_revenue_at_risk"]], on="customer_id", how="left")
    return d


def rail(cv):
    cv.rail(24, 178, 176, 692, [("Contract", "All"), ("Internet Service", "All"), ("Payment Method", "All"),
                                ("Tenure Band", "All"), ("Risk Segment", "All"), ("Value Tier", "All")])
    cv.text(36, 178 + 692 - 40, "Slicers synced", size=7.5, color=INK3)
    cv.text(36, 178 + 692 - 24, "across all pages", size=7.5, color=INK3)


# ------------------------------------------------------------------ Power BI page 1
def pbi_exec(d):
    k, c, act = d["kpi"], d["cust"], d["cust"][d["cust"].is_active == 1]
    rev_risk = act.expected_annual_revenue_at_risk.sum()
    arr = k.mrr_active * 12
    cv = Canvas("Customer 360 - Executive Overview", "Snapshot extract  |  Page 1 of 4", "Power BI", SRC)
    cards = [
        ("Customers", f"{int(k.customers_total):,}", f"{int(k.customers_active)} active, {int(k.customers_churned)} churned"),
        ("Churn rate", pct(k.churn_rate), f"Month-to-month {pct(d['contract'].churn_rate[0])}"),
        ("Retention rate", pct(k.retention_rate), f"Two year {pct(1 - d['contract'].churn_rate[2])}"),
        ("ARPU (active)", money(k.arpu_active), f"All customers {money(c.monthly_charges.mean())}"),
        ("MRR (active)", money(k.mrr_active, dec=1), f"Lost to churn {money(k.mrr_lost_to_churn, dec=1)}"),
        ("Avg CLV (active)", money(k.avg_clv_active, dec=0), "Revenue-based, 60-mo cap"),
        ("Revenue at risk (expected)", money(rev_risk, dec=1), f"{pct(rev_risk / arr)} of active ARR"),
    ]
    x, w = 24, (1552 - 6 * 10) / 7
    for lab, val, sub in cards:
        cv.kpi(x, 70, w, 96, lab, val, sub, sub_color=INK2)
        x += w + 10
    rail(cv)
    X0, CW, RH = 212, 676, 340
    # 1 churn by contract
    ax = cv.panel(X0, 178, CW, RH, "Month-to-month drives most churn", "Churn rate by contract, sorted by commitment")
    ct = d["contract"]
    bars(ax, [a + "\n" + f"{int(n)} customers" for a, n in zip(ct.contract_type, ct.customers)], list(ct.churn_rate),
         colors=[RED, NEUTRAL, NEUTRAL], label_fmt=pct, max_px=56, slot_frac=0.5, lim=(0, 0.42))
    ax.axhline(k.churn_rate, color=INK3, lw=1, ls=(0, (4, 3)), zorder=2)
    ax.text(2.45, k.churn_rate + 0.008, f"Overall {pct(k.churn_rate)}", ha="right", va="bottom", fontsize=8, color=INK2)
    pct_axis(ax)
    # 2 retention by tenure (two stacked axes, one scale each)
    cv.panel(X0 + CW + 12, 178, CW, RH, "Churn is concentrated in the first two years",
             "Retention by tenure band (line)  |  share of all churners (columns)", axes=False)
    tb = d["tenure"]
    px, pw = X0 + CW + 12 + 60, CW - 80
    ax1 = cv.fig.add_axes([px / W, 1 - (178 + 170) / H, pw / W, 112 / H])
    style_ax(ax1)
    xs = np.arange(len(tb))
    line(ax1, xs, tb.retention_rate, BLUE)
    for i, v in enumerate(tb.retention_rate):
        end_dot(ax1, i, v, BLUE)
        ax1.text(i, v + 0.03, pct(v, 0), ha="center", va="bottom", fontsize=7.5, color=INK)
    ax1.set_ylim(0.5, 1.05)
    ax1.set_xlim(-0.5, len(tb) - 0.5)
    ax1.set_xticks(xs, [""] * len(xs))
    ax1.set_yticks([0.5, 0.75, 1.0])
    pct_axis(ax1)
    ax1.set_ylabel("Retention", fontsize=8)
    ax2 = cv.fig.add_axes([px / W, 1 - (178 + RH - 30) / H, pw / W, 118 / H])
    style_ax(ax2)
    bars(ax2, list(tb.tenure_band), list(tb.share_of_churners), color=RED, label_fmt=lambda v: pct(v, 0),
         max_px=40, lim=(0, 0.6))
    ax2.set_yticks([0, 0.25, 0.5])
    pct_axis(ax2)
    ax2.set_ylabel("Share of churners", fontsize=8)
    # 3 MRR active vs lost (100% stacked by contract)
    ax = cv.panel(X0, 178 + RH + 12, CW, RH, "Lost MRR is concentrated in month-to-month",
                  "Monthly charges of active vs churned customers, 100% by contract", pad=(120, 56, 60, 40))
    ax.set_xlim(0, 1)
    ax.set_ylim(2.6, -0.6)
    ax.set_yticks(range(3), CONTRACTS)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, lw=0.8)
    pct_axis(ax, "x")
    t = thick_px(ax, 28, "h")
    gx, _ = _px_to_data(ax, 1)
    for i, ctn in enumerate(CONTRACTS):
        sub = c[c.contract_type == ctn]
        a, l_ = sub[sub.is_active == 1].monthly_charges.sum(), sub[sub.is_churned == 1].monthly_charges.sum()
        sa = a / (a + l_)
        rbar(ax, i, 0, sa - gx, t, BLUE, "h", r_px=0)
        rbar(ax, i, sa + gx, 1, t, RED, "h")
        ax.text(0.015, i, f"{pct(sa, 0)}  {money(a, dec=0)}", va="center", fontsize=8, color="#ffffff", weight="bold")
        ax.text(1.01, i, f"{pct(1 - sa, 0)} lost", va="center", fontsize=8, color=INK)
    cv.legend(X0 + 120, 178 + RH + 12 + RH - 16, [("MRR active", BLUE), ("MRR lost to churn", RED)])
    # 4 drivers diverging
    dr = d["drivers"].copy()
    dr["pp"] = (dr.churn_rate - k.churn_rate) * 100
    dr["label"] = dr.driver_value.str.replace(" (automatic)", " (auto)").str.replace("No / no internet", "No support")
    ax = cv.panel(X0 + CW + 12, 178 + RH + 12, CW, RH, "Electronic check and fiber churn above average",
                  "Churn rate vs overall in pp; groups: payment | internet | tech support", pad=(150, 52, 30, 28))
    n = len(dr)
    ax.set_ylim(n - 0.4, -0.6)
    ax.set_xlim(-10, 12)
    ax.set_yticks(range(n), dr.label)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.axvline(0, color=BASE, lw=1)
    t = thick_px(ax, 18, "h")
    for i, r in dr.reset_index(drop=True).iterrows():
        rbar(ax, i, 0, r.pp, t, RED if r.pp > 0 else BLUE, "h")
        ax.text(r.pp + (0.3 if r.pp >= 0 else -0.3), i, f"{r.pp:+.1f} pp", va="center",
                ha="left" if r.pp >= 0 else "right", fontsize=7.5, color=INK)
    from matplotlib.ticker import FuncFormatter
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:+.0f}"))
    for yb in (3.5, 6.5):
        ax.axhline(yb, color=GRID, lw=0.8)
    cv.save(HERE / "pbi_mock_01_executive_overview.png")


# ------------------------------------------------------------------ Power BI page 2
def pbi_risk(d):
    c = d["cust"]
    act = c[c.is_active == 1]
    rev_risk = act.expected_annual_revenue_at_risk.sum()
    arr = act.monthly_charges.sum() * 12
    cv = Canvas("Customer 360 - Risk & Retention Targeting", "Snapshot extract  |  Page 2 of 4", "Power BI", SRC)
    cards = [("High-risk active customers", f"{int((act.risk_segment == 'High').sum())}",
              f"of {len(act)} active customers"),
             ("Revenue at risk (expected)", money(rev_risk, dec=1), "Probability-weighted annual revenue"),
             ("Revenue at risk %", pct(rev_risk / arr), f"of active ARR {money(arr, dec=1)}"),
             ("Avg churn probability", pct(act.churn_probability.mean()), "Active customers, logistic model")]
    x, w = 212, (1364 - 3 * 12) / 4
    for lab, val, sub in cards:
        cv.kpi(x, 70, w, 96, lab, val, sub)
        x += w + 12
    cv.box(24, 70, 176, 96)
    cv.text(38, 98, "Who to save first", size=10, weight="bold", va="center")
    cv.text(38, 120, "Rule segment x value tier,", size=7.5, color=INK2, va="center")
    cv.text(38, 136, "then the model call list", size=7.5, color=INK2, va="center")
    rail(cv)
    # matrix
    m = d["matrix"]
    ax = cv.panel(212, 178, 1364, 300, "Medium and High risk Gold/Platinum hold the most annual revenue",
                  "Active customers and annual revenue (MRR x 12) by risk segment and value tier", pad=(110, 80, 30, 24))
    rows = ["High", "Medium", "Low"]
    arrm = np.array([[m[(m.risk_segment == r) & (m.value_tier == t)].annual_revenue.sum() for t in TIERS] for r in rows])
    cnt = np.array([[m[(m.risk_segment == r) & (m.value_tier == t)].active_customers.sum() for t in TIERS] for r in rows])
    heat(ax, arrm, [f"{r} risk" for r in rows], TIERS, vmin=0)
    for i in range(3):
        for j in range(4):
            frac = arrm[i, j] / arrm.max()
            ax.text(j + 0.5, i + 0.5, f"${arrm[i, j] / 1e3:.1f}K  |  {cnt[i, j]} customers", ha="center",
                    va="center", fontsize=8.5, color="#ffffff" if frac > 0.55 else INK)
    ax.xaxis.tick_top()
    ax.tick_params(labelsize=9)
    # call list
    top = act.sort_values("expected_annual_revenue_at_risk", ascending=False).head(12)
    cv.panel(212, 490, 820, 380, "Call list: top 12 by expected revenue at risk",
             "Synthetic customer IDs; model probability x annual revenue", axes=False)
    rows_t = [[r.customer_id, r.contract_type, int(r.tenure_months), money(r.monthly_charges),
               pct(r.churn_probability, 0), r.risk_segment, money(r.expected_annual_revenue_at_risk, dec=0)]
              for r in top.itertuples()]

    def style(ri, ci, v):
        if ci == 5:
            return {"color": DARK_RED if v == "High" else INK, "weight": "bold" if v == "High" else "normal"}
        return None
    cv.table(226, 540, 792, ["Customer", "Contract", "Tenure (mo)", "MRR", "Churn prob.", "Rule segment",
                             "Exp. rev. at risk"], rows_t, [1.2, 1.4, 0.9, 0.9, 0.9, 1.0, 1.2],
             ["left", "left", "right", "right", "right", "left", "right"], row_h=24, cell_style=style)
    # backtest
    bt = d["backtest"].set_index("risk_segment").loc[rows].reset_index()
    ratio = bt.observed_churn_rate[0] / bt.observed_churn_rate[2]
    ax = cv.panel(1044, 490, 532, 380, f"High-risk customers churn {ratio:.0f}x more than Low",
                  "Segment back-test: observed churn rate in each rule segment", pad=(50, 60, 24, 46))
    bars(ax, [r.risk_segment + NL + f"{int(r.churned)} of {int(r.customers)} churned" for r in bt.itertuples()],
         list(bt.observed_churn_rate), colors=[RISK_COL[r] for r in rows],
         label_fmt=pct, max_px=56, slot_frac=0.5, lim=(0, 0.55))
    pct_axis(ax)
    cv.save(HERE / "pbi_mock_02_risk_targeting.png")


# ------------------------------------------------------------------ Power BI page 3
def pbi_revenue(d, save_rate=0.20):
    k, c = d["kpi"], d["cust"]
    act = c[c.is_active == 1]
    arr = k.mrr_active * 12
    rev_risk = act.expected_annual_revenue_at_risk.sum()
    retained = rev_risk * save_rate
    projected = arr - rev_risk + retained
    cv = Canvas("Customer 360 - Revenue & Lifetime Value", "Snapshot extract  |  Page 3 of 4", "Power BI", SRC)
    cards = [("ARR (active)", money(arr, dec=1), "MRR active x 12"),
             ("MRR lost to churn", money(k.mrr_lost_to_churn, dec=1), f"{int(k.customers_churned)} churned customers"),
             ("Revenue churn rate", pct(k.mrr_lost_to_churn / (k.mrr_lost_to_churn + k.mrr_active)),
              f"vs customer churn {pct(k.churn_rate)}"),
             ("Total CLV (active)", money(act.clv_predicted.sum(), dec=2), "Predicted, revenue-based")]
    x, w = 212, (1364 - 3 * 12) / 4
    for lab, val, sub in cards:
        cv.kpi(x, 70, w, 96, lab, val, sub)
        x += w + 12
    cv.box(24, 70, 176, 96)
    cv.text(38, 98, "Revenue view", size=10, weight="bold", va="center")
    cv.text(38, 120, "What churn costs and", size=7.5, color=INK2, va="center")
    cv.text(38, 136, "what saving it is worth", size=7.5, color=INK2, va="center")
    rail(cv)
    # clustered column avg CLV by tier x contract
    ax = cv.panel(212, 178, 676, 340, "Contract customers carry higher lifetime value in every tier",
                  "Average predicted CLV (active customers) by value tier and contract", pad=(56, 56, 20, 46))
    g = act.groupby(["value_tier", "contract_type"]).clv_predicted.mean()
    ax.set_xlim(-0.6, 3.6)
    ax.set_ylim(0, g.max() * 1.18)
    ax.set_xticks(range(4), TIERS)
    t = thick_px(ax, 20)
    gx, _ = _px_to_data(ax, 2)
    for j, ctn in enumerate(CONTRACTS):
        for i, tier in enumerate(TIERS):
            v = g.get((tier, ctn), 0)
            rbar(ax, i + (j - 1) * (t + gx), 0, v, t, SERIES[j])
    k_axis(ax, cur="$")
    top = g.idxmax()
    ax.text(TIERS.index(top[0]) + (CONTRACTS.index(top[1]) - 1) * (t + gx), g.max() * 1.02, money(g.max(), dec=0),
            ha="center", va="bottom", fontsize=8, color=INK)
    cv.legend(268, 178 + 340 - 16, [(ct, SERIES[j]) for j, ct in enumerate(CONTRACTS)])
    # ARPU heatmap internet x addons
    ax = cv.panel(900, 178, 676, 340, "Fiber customers with more add-ons pay the most",
                  "ARPU (active) by internet service and add-on count; blank = no customers", pad=(96, 56, 24, 46))
    act2 = act.copy()
    act2["addons"] = act2.addon_count.clip(upper=4)
    piv = act2.pivot_table(index="internet_service", columns="addons", values="monthly_charges", aggfunc="mean")
    piv = piv.reindex(index=["Fiber optic", "DSL", "None"], columns=range(5))
    heat(ax, piv.values, list(piv.index), ["0", "1", "2", "3", "4+"], fmt=lambda v: f"${v:.0f}", size=8.5)
    ax.set_xlabel("Add-on count", fontsize=8)
    # scenario
    cv.panel(212, 530, 1364, 340, "A 20% save rate would protect part of the expected revenue at risk",
             "What-if: Save rate is an assumption for a pilot, not a forecast", axes=False)
    cv.text(228, 600, "Save rate", size=8.5, color=INK2, va="center")
    cv.box(228, 614, 300, 6, fc="#cce3fd", ec="none", r=3)
    cv.box(228, 614, 300 * save_rate / 0.5, 6, fc=BLUE, ec="none", r=3)
    cv.bg.plot([228 + 300 * save_rate / 0.5], [617], "o", ms=11, mfc=BLUE, mec=SURFACE, mew=2)
    cv.text(228, 640, "0%", size=7.5, color=INK3, va="center")
    cv.text(528, 640, "50%", size=7.5, color=INK3, va="center", ha="right")
    cv.text(540, 617, pct(save_rate, 0), size=11, weight="bold", va="center")
    cv.kpi(228, 668, 330, 88, "Revenue retained (scenario)", money(retained, dec=1),
           f"{pct(save_rate, 0)} x expected revenue at risk")
    cv.kpi(228, 768, 330, 88, "Projected ARR after churn (scenario)", money(projected, dec=1),
           f"vs {money(arr - rev_risk, dec=1)} with no save programme")
    ax = cv.fig.add_axes([730 / W, 1 - 846 / H, 820 / W, 250 / H])
    style_ax(ax)
    steps = [("ARR active", arr, 0, BLUE), ("Expected at risk", -rev_risk, arr, RED),
             ("Retained (scenario)", retained, arr - rev_risk, GREEN), ("Projected ARR", projected, 0, BLUE)]
    ax.set_xlim(-0.6, 3.6)
    ax.set_ylim(0, arr * 1.15)
    ax.set_xticks(range(4), [s[0] for s in steps])
    t = thick_px(ax, 64)
    for i, (lab, v, base, col) in enumerate(steps):
        if v >= 0:
            rbar(ax, i, base, base + v, t, col)
            top_ = base + v
        else:
            rbar(ax, i, base, base + v, t, col)
            top_ = base
        ax.text(i, top_ + arr * 0.02, money(v, dec=1).replace("$-", "-$"), ha="center", va="bottom", fontsize=8.5)
        if i < 3:
            nxt = base + v
            ax.plot([i + t / 2, i + 1 - t / 2], [nxt, nxt], color=BASE, lw=1, ls=(0, (2, 2)))
    k_axis(ax, cur="$")
    cv.save(HERE / "pbi_mock_03_revenue_clv_scenario.png")


# ------------------------------------------------------------------ Tableau story
def story_frame(title, point, caption, say, action):
    cv = Canvas("Where our recurring revenue is leaking, and what to do first",
                f"Story point {point} of 7", "Tableau", SRC)
    caps = ["One in five has left", "Contract drives churn", "Churn is early", "Billing & service mix",
            "We can name them", "Risk is concentrated", "What saving is worth"]
    x = 24
    for i, cp in enumerate(caps, start=1):
        w = (1552 - 6 * 8) / 7
        cur = i == point
        cv.box(x, 70, w, 44, fc=BLUE if cur else SURFACE, ec=BLUE if cur else BORDER, r=8)
        cv.text(x + 12, 92, f"{i}", size=11, weight="bold", color="#ffffff" if cur else INK2, va="center")
        cv.text(x + 32, 92, cp, size=8.5, color="#ffffff" if cur else INK, va="center")
        x += w + 8
    cv.text(24, 146, caption, size=17, weight="bold", va="center")
    cv.box(1188, 178, 388, 692)
    cv.text(1204, 204, "Presenter notes", size=10, weight="bold", va="center")
    import textwrap
    y = 236
    for head, body in (("Say", say), ("Action it supports", action)):
        cv.text(1204, y, head, size=8.5, color=INK2, weight="bold", va="center")
        y += 22
        for ln in textwrap.wrap(body, 52):
            cv.text(1204, y, ln, size=8.5, va="center")
            y += 18
        y += 18
    return cv, y


def story_2(d):
    k, ct = d["kpi"], d["contract"]
    gap = (ct.churn_rate[0] - ct.churn_rate[2]) * 100
    cv, y = story_frame("contract", 2, "Month-to-month customers churn far more than contract customers",
                        f"Contract commitment is the clearest separator in the sample: month-to-month churns at "
                        f"{pct(ct.churn_rate[0])}, {gap:.0f} pp above two-year contracts. The dashed line is the "
                        f"overall churn rate (FIXED LOD).",
                        "Contract-upgrade offer test for month-to-month customers in their first year.")
    ax = cv.panel(24, 178, 1152, 692, "Churn rate by contract, with overall reference line",
                  "Labels show the gap to the overall rate in percentage points", pad=(70, 70, 40, 60))
    bars(ax, list(ct.contract_type), list(ct.churn_rate), colors=[RED, NEUTRAL, NEUTRAL], max_px=64, slot_frac=0.45,
         lim=(0, 0.42))
    ax.axhline(k.churn_rate, color=INK3, lw=1, ls=(0, (4, 3)))
    ax.text(2.5, k.churn_rate + 0.006, f"Overall {pct(k.churn_rate)}", ha="right", va="bottom", fontsize=9, color=INK2)
    for i, r in ct.iterrows():
        ax.text(i, r.churn_rate + 0.01, f"{pct(r.churn_rate)}", ha="center", va="bottom", fontsize=12, weight="bold")
        ax.text(i, r.churn_rate + 0.032, f"{(r.churn_rate - k.churn_rate) * 100:+.1f} pp vs overall", ha="center",
                va="bottom", fontsize=8.5, color=INK2)
        ax.text(i, -0.05, f"{int(r.churned)} of {int(r.customers)} churned", ha="center", va="top", fontsize=8.5,
                color=INK3, transform=ax.get_xaxis_transform())
    ax.tick_params(axis="x", labelsize=10)
    pct_axis(ax)
    cv.save(HERE / "tableau_mock_story_point_2_contract.png")


def story_5(d):
    bt = d["backtest"].set_index("risk_segment").loc[["High", "Medium", "Low"]].reset_index()
    c = d["cust"]
    dec = c.groupby("risk_decile").agg(n=("is_churned", "size"), ch=("is_churned", "sum")).reset_index()
    base = c.is_churned.mean()
    dec["lift"] = (dec.ch / dec.n) / base
    top_lift = dec.loc[dec.risk_decile == dec.risk_decile.max(), "lift"].iloc[0]
    cv, y = story_frame("name", 5, "We can name the customers most likely to leave",
                        f"The explainable rule score separates the segments: High-risk observed churn is "
                        f"{pct(bt.observed_churn_rate[0])} vs {pct(bt.observed_churn_rate[2])} for Low. The logistic "
                        f"model is the challenger; its top decile churns at {top_lift:.1f}x the base rate "
                        f"(all 500 sample rows, in-sample).",
                        "Adopt the rule score now; review the model again on the full Kaggle data.")
    ax = cv.panel(24, 178, 560, 692, "Rule segment back-test", "Observed churn rate per rule segment",
                  pad=(60, 70, 30, 60))
    bars(ax, list(bt.risk_segment), list(bt.observed_churn_rate), colors=[DARK_RED, AMBER, NEUTRAL],
         label_fmt=pct, max_px=72, slot_frac=0.5, lim=(0, 0.55), label_size=11)
    pct_axis(ax)
    ax.tick_params(axis="x", labelsize=10)
    for i, r in bt.iterrows():
        ax.text(i, -0.05, f"{int(r.customers)} customers", ha="center", va="top", fontsize=8.5, color=INK3,
                transform=ax.get_xaxis_transform())
    ax = cv.panel(596, 178, 580, 692, "Model decile lift", "Observed churn rate by model risk decile / base rate",
                  pad=(56, 70, 30, 60))
    vals = list(dec.lift)
    bars(ax, [str(int(v)) for v in dec.risk_decile], vals,
         colors=[BLUE if v == dec.risk_decile.max() else "#9dc8f7" for v in dec.risk_decile], max_px=30,
         slot_frac=0.6, lim=(0, max(vals) * 1.2))
    ax.axhline(1, color=INK3, lw=1, ls=(0, (4, 3)))
    ax.text(-0.45, 1.04, "Base rate = 1.0x", ha="left", va="bottom", fontsize=8.5, color=INK2)
    ax.text(9, top_lift + 0.05, f"{top_lift:.1f}x", ha="center", va="bottom", fontsize=11, weight="bold")
    ax.set_xlabel("Risk decile (10 = highest predicted probability)", fontsize=8.5)
    cv.save(HERE / "tableau_mock_story_point_5_risk_backtest.png")


def story_6(d):
    c = d["cust"]
    act = c[c.is_active == 1].copy()
    cell = act.groupby(["risk_segment", "value_tier"]).expected_annual_revenue_at_risk.sum()
    tot = cell.sum()
    act = act.sort_values("expected_annual_revenue_at_risk", ascending=False)
    cum = act.expected_annual_revenue_at_risk.cumsum() / tot
    n20 = int(np.ceil(len(act) * 0.2))
    share20 = cum.iloc[n20 - 1]
    hg = cell.get(("High", "Gold"), 0) + cell.get(("High", "Platinum"), 0)
    cv, y = story_frame("risk", 6, "Revenue at risk is concentrated in a few cells",
                        f"High-risk Gold and Platinum customers carry {pct(hg / tot)} of expected revenue at risk. "
                        f"The top 20% of active customers ({n20}) hold {pct(share20)} of it, so save-team time "
                        f"goes there first.",
                        "Weekly call list = Top N by expected revenue at risk (filter action from the table).")
    ax = cv.panel(24, 178, 600, 692, "Risk x value highlight table",
                  "Share of expected revenue at risk (active customers)", pad=(90, 90, 24, 40))
    rows = ["High", "Medium", "Low"]
    mat = np.array([[cell.get((r, t), 0) / tot for t in TIERS] for r in rows])
    heat(ax, mat, [f"{r}" for r in rows], TIERS, fmt=lambda v: pct(v), size=11, vmin=0)
    ax.xaxis.tick_top()
    ax.tick_params(labelsize=10)
    ax = cv.panel(636, 178, 540, 692, "Pareto of expected revenue at risk",
                  "Cumulative share by customers ranked high to low", pad=(60, 70, 30, 60))
    xs = np.arange(1, len(cum) + 1) / len(cum)
    ax.fill_between(xs, cum.values, color=BLUE, alpha=0.10, lw=0)
    line(ax, xs, cum.values, BLUE)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.05)
    ax.plot([0.2, 0.2], [0, share20], color=INK3, lw=1, ls=(0, (4, 3)))
    ax.plot([0, 0.2], [share20, share20], color=INK3, lw=1, ls=(0, (4, 3)))
    end_dot(ax, 0.2, share20, BLUE)
    ax.text(0.23, share20 - 0.03, f"Top 20% of customers = {pct(share20)}", fontsize=9.5, va="top", weight="bold")
    pct_axis(ax)
    pct_axis(ax, "x")
    ax.set_xlabel("Share of active customers", fontsize=8.5)
    cv.save(HERE / "tableau_mock_story_point_6_risk_value.png")


def main():
    d = load()
    pbi_exec(d)
    pbi_risk(d)
    pbi_revenue(d)
    story_2(d)
    story_5(d)
    story_6(d)


if __name__ == "__main__":
    main()
