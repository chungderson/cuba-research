"""Charts for cuba-research, drawn in the house Bridgewater look.

Look follows macro STYLE.md (box2 ~/macro/STYLE.md): saturated Bloomberg-idiom palette,
Helvetica bold black title, Calibri internals, type at TS = 1.7, horizontal hairline grid,
black baseline, key row under the title, no in-panel labels, estimates as washed fills,
source line on the image, 8.0in wide on the height ladder, 200 dpi.

Run: python3 scripts/charts.py assets
"""
import sys, json, textwrap
from pathlib import Path
from datetime import date
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.font_manager import FontProperties, fontManager
from matplotlib.patches import Rectangle

# ---- house style ----
for f in [Path.home() / ".fonts/Helvetica-Bold.ttf", Path.home() / ".fonts/calibri/Calibri.ttf"]:
    if f.exists():
        fontManager.addfont(str(f))
TS = 1.7
TITLE = FontProperties(fname=str(Path.home() / ".fonts/Helvetica-Bold.ttf"), size=9.5 * TS)
BODY = 9.5 * TS
KEY = 8.5 * TS
SRC = 7 * TS
plt.rcParams.update({"font.family": "Calibri", "font.size": BODY, "axes.edgecolor": "#000000",
                     "figure.facecolor": "#ffffff", "axes.facecolor": "#ffffff"})
BLUE, CRIMSON, PURPLE, ORANGE, TEAL = "#0F62FE", "#D4145A", "#7B4BC9", "#E85D00", "#00A3A1"
INK, MUTED, GRIDC, LGRAY = "#000000", "#7a7a7a", "#e4e4e4", "#cfcfcf"
EST_ALPHA = 0.45
LW, LW_GRID, LW_BASE = 1.2, 0.45, 0.7
W = 8.0
H_COMPACT, H_STD, H_TWO = 3.2, 4.5, 6.0
DPI = 200


def frame(h, title, key=None, source="", horizontal=False, left=1.1):
    """Figure with title, optional key row, panel and source line, positioned in inches."""
    fig = plt.figure(figsize=(W, h))
    lines = textwrap.wrap(title, 62)[:2]
    top = 0.18
    fig.text(0.12 / W, 1 - top / h, "\n".join(lines), fontproperties=TITLE, color=INK, va="top", ha="left")
    used = top + 0.30 * len(lines) + 0.08
    if key:
        x = 0.12
        for name, col, alpha in key:
            fig.patches.append(Rectangle((x / W, 1 - (used + 0.17) / h), 0.17 / W, 0.17 / h,
                                         transform=fig.transFigure, color=col, alpha=alpha, lw=0))
            t = fig.text((x + 0.24) / W, 1 - (used + 0.085) / h, name, fontsize=KEY, color=INK, va="center")
            x += 0.24 + 0.115 * len(name) + 0.35
        used += 0.36
    src_lines = textwrap.wrap(source, 92) if source else []
    bottom = 0.25 + 0.22 * len(src_lines) + 0.15
    fig._limits = dict(top=used + 0.10, bottom=bottom)
    ax = fig.add_axes([left / W, bottom / h, (W - left - 0.25) / W, (h - used - 0.12 - bottom) / h])
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_linewidth(LW_BASE)
    ax.tick_params(length=0, labelsize=BODY, colors=INK)
    if horizontal:
        ax.spines["bottom"].set_visible(False)
        ax.xaxis.grid(True, color=GRIDC, lw=LW_GRID)
        ax.axvline(0, color=INK, lw=LW_BASE, zorder=3)
    else:
        ax.yaxis.grid(True, color=GRIDC, lw=LW_GRID)
    ax.set_axisbelow(True)
    if source:
        fig.text(0.12 / W, 0.12 / h, "\n".join(src_lines), fontsize=SRC, color=MUTED,
                 va="bottom", ha="left")
    return fig, ax


def fit(fig):
    """Shrink the panel until its tick labels and axis titles clear the margins, title block and source line."""
    ax = fig.axes[0]
    h = fig.get_figheight()
    lim = fig._limits
    for _ in range(6):
        r = fig.canvas.get_renderer()
        bb = ax.get_tightbbox(r).transformed(fig.dpi_scale_trans.inverted())
        pos = ax.get_position()
        x0, y0, x1, y1 = pos.x0 * W, pos.y0 * h, pos.x1 * W, pos.y1 * h
        dl = max(0, 0.12 - bb.x0)
        dr = max(0, bb.x1 - (W - 0.15))
        db = max(0, lim["bottom"] - bb.y0)
        dt = max(0, bb.y1 - (h - lim["top"]))
        if max(dl, dr, db, dt) < 0.01:
            break
        x0, x1, y0, y1 = x0 + dl, x1 - dr, y0 + db, y1 - dt
        ax.set_position([x0 / W, y0 / h, (x1 - x0) / W, (y1 - y0) / h])


def save(fig, out, name):
    fit(fig)
    fig.savefig(Path(out) / f"{name}.png", dpi=DPI)
    plt.close(fig)


def hbars(ax, labels, vals, cols, alphas, lo=None, hi=None):
    y = range(len(labels))
    ax.barh(list(y), vals, color=cols, alpha=None, height=0.62, zorder=2)
    for bar, a in zip(ax.patches, alphas):
        bar.set_alpha(a)
    if lo is not None:
        for i, (l, h) in enumerate(zip(lo, hi)):
            if l is not None:
                ax.plot([l, h], [i, i], color=INK, lw=LW, zorder=4)
    ax.set_yticks(list(y))
    ax.set_yticklabels(labels)
    ax.invert_yaxis()


def main(out):
    data = json.loads((Path(out) / "econ-data.json").read_text())

    # GDP comparison
    fig, ax = frame(H_STD, "Gross domestic product, US$ billions; washed bars are projections, whiskers are ranges",
                    source="Source: CEPAL, AFD (Cuba 2025, range midpoint); IMF World Economic Outlook "
                           "(Dominican Republic 2025); projections from this research.")
    labels = ["Cuba 2025", "Cuba 2036,\nif normalized", "Cuba on a\nDR/Costa Rica path", "Dominican\nRepublic 2025"]
    vals, lo, hi = [20, 56, 165, 125], [15, 32, 130, None], [25, 86, 200, None]
    bars = ax.bar(labels, vals, color=[BLUE, BLUE, BLUE, MUTED], width=0.6, zorder=2)
    for b, a in zip(bars, [1, EST_ALPHA, EST_ALPHA, 1]):
        b.set_alpha(a)
    for i, (l, h) in enumerate(zip(lo, hi)):
        if l is not None:
            ax.plot([i, i], [l, h], color=INK, lw=LW, zorder=4)
    ax.set_ylabel("US$ billions")
    ax.set_ylim(0, 220)
    save(fig, out, "economy-size")

    # Exports 2024
    fig, ax = frame(H_COMPACT, "Cuban export earnings by source, 2024, US$ billions; washed bar is an estimate",
                    horizontal=True, left=2.9,
                    source="Source: WSJ (medical services); ONEI and research estimate (nickel, cobalt, sugar, tobacco, oil).")
    hbars(ax, ["Medical and professional services", "Mined and grown goods"], [5.3, 2.0], [BLUE, BLUE], [1, EST_ALPHA])
    ax.set_xlabel("US$ billions")
    save(fig, out, "exports")

    # Hard currency by source
    rows = [("Medical services", 6.3, 5.3, 2.0), ("Remittances", 3.7, 1.1, 0.75), ("Tourism", 2.6, 1.1, 0.35),
            ("Venezuelan oil", 1.4, 0.8, 0.05), ("Tobacco", 0.53, 0.83, 0.5), ("Nickel and cobalt", 0.7, 0.6, 0.1),
            ("Rum, sugar, other", 0.8, 0.6, 0.3), ("Investment and aid", 0.4, 0.2, 0.4)]
    fig, ax = frame(H_TWO, "Cuban hard-currency income by source, US$ billions a year; 2026 estimated",
                    key=[("2019", MUTED, 1), ("2024", BLUE, 1), ("2026", CRIMSON, EST_ALPHA)],
                    horizontal=True, left=2.3,
                    source="Source: Havana Consulting Group (remittances); WSJ, CEPR (medical); El Financiero (tobacco); "
                           "CEPAL, ONEI; 2026 and several 2019 values are research estimates.")
    n, hgt = len(rows), 0.26
    for j, (col, a) in enumerate([(MUTED, 1), (BLUE, 1), (CRIMSON, EST_ALPHA)]):
        ax.barh([i + (j - 1) * hgt for i in range(n)], [r[j + 1] for r in rows], height=hgt, color=col, alpha=a, zorder=2)
    ax.set_yticks(range(n))
    ax.set_yticklabels([r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlabel("US$ billions a year")
    save(fig, out, "hard-currency")

    # Exchange rate
    fx = [(date.fromisoformat(d), v) for d, v in data["fx"]]
    fig, ax = frame(H_STD, "Cuban pesos per US dollar, informal market rate",
                    source="Source: elTOQUE informal rate via CiberCuba, La República, Rio Times, Directorio Cubano; "
                           "Jan 2021 point is the official unification rate.")
    ax.plot([d for d, _ in fx], [v for _, v in fx], color=BLUE, lw=LW, marker="o", ms=3.2, zorder=3)
    ax.set_ylim(0, 1100)
    ax.set_ylabel("Pesos per US dollar")
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.text(0.12 / W, 1 - 0.58 / H_STD, "970 pesos (16 Dec 2026)", fontsize=KEY, color=MUTED, va="top")
    save(fig, out, "fx")

    # Remittances
    fig, ax = frame(H_STD, "Remittances to Cuba, US$ billions; 2026 projected",
                    source="Source: Havana Consulting Group.")
    b = ax.bar(["2019", "2024", "2026"], data["hard_currency"]["remittances"], color=BLUE, width=0.55, zorder=2)
    b[2].set_alpha(EST_ALPHA)
    ax.set_ylabel("US$ billions")
    save(fig, out, "remittances")

    # GDP growth
    fig, ax = frame(H_STD, "Cuban real GDP growth, percent; 2026 is the CEPAL forecast",
                    source="Source: ONEI (2025); CEPAL (2026 forecast).")
    b = ax.bar(["2025", "2026"], [-3.8, -11.5], color=CRIMSON, width=0.5, zorder=2)
    b[1].set_alpha(EST_ALPHA)
    ax.axhline(0, color=INK, lw=LW_BASE)
    ax.spines["bottom"].set_visible(False)
    ax.set_ylim(-14, 1)
    ax.set_ylabel("Percent")
    save(fig, out, "gdp-growth")

    # Sugar
    fig, ax = frame(H_STD, "Cuban raw sugar output by harvest, million metric tons",
                    source="Source: Al Jazeera (2017); EFE (2023, 2025); historical series (1990).")
    yrs = [str(y) for y, _ in data["sugar"]]
    ax.bar(yrs, [t / 1e6 for _, t in data["sugar"]], color=BLUE, width=0.55, zorder=2)
    ax.set_ylabel("Million metric tons")
    save(fig, out, "sugar")

    # Fuel
    fig, ax = frame(H_STD, "Cuban petroleum demand and supply, thousand barrels a day",
                    horizontal=True, left=2.6,
                    source="Source: MINEM (demand); Kpler (2025 imports); sourced 2026 cargoes, a lower bound; "
                           "domestic output range 27-40.")
    hbars(ax, ["Demand", "Domestic output", "Imports, 2025", "Imports, 2026"], [100, 30, 37, 9.4],
          [INK, BLUE, MUTED, CRIMSON], [1, 1, 1, 1], lo=[None, 27, None, None], hi=[None, 40, None, None])
    ax.set_xlabel("Thousand barrels a day")
    save(fig, out, "fuel")

    # Own vs steer
    fig, ax = frame(H_COMPACT, "Estimated cost to the US by approach, US$ billions; whisker is a range",
                    horizontal=True, left=2.9,
                    source="Source: research estimates scaled from German reunification, Puerto Rico and "
                           "Venezuela 2026 analogs.")
    hbars(ax, ["Absorb it (reunification)", "Rebuild after collapse", "Steer it (Venezuela template)"],
          [1250, 180, 40], [CRIMSON, ORANGE, TEAL], [EST_ALPHA] * 3, lo=[None, None, 20], hi=[None, None, 60])
    ax.set_xlabel("US$ billions")
    save(fig, out, "own-vs-steer")

    # Scenarios
    fig, ax = frame(H_COMPACT, "Scenario probabilities to end-2027, percent; research estimates",
                    horizontal=True, left=2.9, source="Source: this research.")
    hbars(ax, ["Muddle through", "Insider deal", "Collapse and migration", "Vietnam-style reform"],
          [40, 35, 15, 7], [BLUE] * 4, [EST_ALPHA] * 4)
    ax.set_xlabel("Percent")
    save(fig, out, "scenarios")

    # Strike odds
    fig, ax = frame(H_STD, "Probability of a US strike on Cuba by source, percent",
                    horizontal=True, left=3.0,
                    source="Source: Metaculus-watch forecasts (13 Dec); Polymarket (26 Dec); this research.")
    hbars(ax, ["Metaculus, by 31 Dec 2026 (13 Dec)", "Polymarket, by 31 Dec 2026 (26 Dec)", "Research view, by end-2027",
               "History base rate, by end-2027"], [5, 18, 30, 40], [TEAL, ORANGE, BLUE, MUTED], [1, 1, EST_ALPHA, EST_ALPHA])
    ax.set_xlabel("Percent")
    save(fig, out, "strike-odds")

    # Polls
    polls = [("Marist\nJan", 37, 61), ("YouGov\nFeb", 13, 61), ("Economist/\nYouGov Aug", 17, 58), ("TIPP\nOct", 35, 46)]
    fig, ax = frame(H_STD, "US adults on military action against Cuba, percent",
                    key=[("Support", BLUE, 1), ("Oppose", CRIMSON, 1)],
                    source="Source: Marist (Jan 12-13); YouGov (Feb 25-27); Economist/YouGov (Aug 14-17); "
                           "TIPP (Oct 27-30). Question wording differs by poll.")
    x = range(len(polls))
    ax.bar([i - 0.18 for i in x], [p[1] for p in polls], width=0.36, color=BLUE, zorder=2)
    ax.bar([i + 0.18 for i in x], [p[2] for p in polls], width=0.36, color=CRIMSON, zorder=2)
    ax.set_xticks(list(x))
    ax.set_xticklabels([p[0] for p in polls])
    ax.set_ylim(0, 70)
    ax.set_ylabel("Percent")
    save(fig, out, "polls")


    # White House themes
    themes = [("Regime failure or change", 25, 47), ("Force or coercion", 30, 37), ("Deal or business", 35, 16),
              ("Freedom or democracy", 20, 21), ("Security threat", 10, 21), ("Conditional behaviour change", 20, 11),
              ("Hemisphere, \"90 miles\"", 10, 11), ("Justice or accountability", 10, 5)]
    fig, ax = frame(H_TWO, "Share of administration quotes on Cuba carrying each theme, percent",
                    key=[("Jan-Jun 2026 (20 quotes)", MUTED, 1), ("Jul-Dec 2026 (19 quotes)", BLUE, 1)],
                    horizontal=True, left=3.2,
                    source="Source: 43 coded quotes from Trump, Rubio, Vance, Hegseth, Leavitt, Ratcliffe, Blanche, "
                           "Landau and Florida members; a quote can carry up to three themes.")
    n, hgt = len(themes), 0.36
    ax.barh([i - hgt / 2 for i in range(n)], [t[1] for t in themes], height=hgt, color=MUTED, zorder=2)
    ax.barh([i + hgt / 2 for i in range(n)], [t[2] for t in themes], height=hgt, color=BLUE, zorder=2)
    ax.set_yticks(range(n))
    ax.set_yticklabels([t[0] for t in themes])
    ax.invert_yaxis()
    ax.set_xlabel("Percent of quotes")
    save(fig, out, "wh-themes")


if __name__ == "__main__":
    main(sys.argv[1])
