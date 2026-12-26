import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import sys
out = sys.argv[1]
plt.rcParams.update({"font.size": 13, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.facecolor": "white", "axes.facecolor": "white", "font.family": "DejaVu Sans"})
BLUE, RED, GREY, GREEN, AMBER = "#2b6cb0", "#c53030", "#a0aec0", "#2f855a", "#d69e2e"

def save(fig, name):
    fig.tight_layout(); fig.savefig(f"{out}/{name}.png", dpi=150); plt.close(fig)

# 1 own vs steer
fig, ax = plt.subplots(figsize=(9, 4.2))
labels = ["Absorb it\n(German reunification model)", "Rebuild after collapse\n(Puerto Rico / Maria scale)", "Steer it\n(Venezuela template)"]
vals = [1250, 180, 40]
bars = ax.barh(labels, vals, color=[RED, AMBER, GREEN])
for b, t in zip(bars, ["~$1,250B over 25 yrs", "~$180B", "$20-60B over 10 yrs"]):
    ax.text(b.get_width() + 15, b.get_y() + b.get_height()/2, t, va="center", fontweight="bold")
ax.invert_yaxis(); ax.set_xlim(0, 1900); ax.set_xlabel("US cost, $ billions")
ax.set_title("Owning Cuba costs ~30x more than steering it", loc="left", fontweight="bold")
save(fig, "own-vs-steer")

# 2 economy size
fig, ax = plt.subplots(figsize=(9, 4.5))
labels = ["Cuba today", "Cuba 2036\nif it opens up", "Cuba if it had kept\npace with DR/Costa Rica", "Dominican Rep.\ntoday"]
vals = [20, 56, 165, 125]
bars = ax.bar(labels, vals, color=[RED, AMBER, GREY, BLUE])
for b, t in zip(bars, ["~$20B", "~$56B", "$130-200B", "~$125B"]):
    ax.text(b.get_x() + b.get_width()/2, b.get_height() + 3, t, ha="center", fontweight="bold")
ax.set_ylabel("GDP, $ billions"); ax.set_ylim(0, 200)
ax.set_title("Cuba is a small economy - and 60 years behind its neighbours", loc="left", fontweight="bold")
save(fig, "economy-size")

# 3 collapse dashboard
fig, axs = plt.subplots(1, 3, figsize=(11, 3.8))
axs[0].bar(["2019", "2026"], [3.7, 0.75], color=[GREY, RED]); axs[0].set_title("Remittances ($B/yr)", fontweight="bold")
axs[1].bar(["2025", "2026"], [400, 970], color=[GREY, RED]); axs[1].set_title("Pesos per US dollar", fontweight="bold")
axs[2].bar(["2025", "2026 (fcst)"], [-3.8, -11.5], color=[AMBER, RED]); axs[2].set_title("GDP growth (%)", fontweight="bold"); axs[2].axhline(0, color="black", lw=0.8)
for a in axs:
    for b in a.patches:
        v = b.get_height(); a.text(b.get_x()+b.get_width()/2, v + (0.03*abs(v) if v >= 0 else -0.03*abs(v)), f"{v:g}", ha="center", va="bottom" if v >= 0 else "top", fontweight="bold")
    a.margins(y=0.2)
fig.suptitle("Cuba in 2026: the worst crisis since the early 1990s", x=0.01, ha="left", fontweight="bold")
save(fig, "crisis")

# 4 exports
fig, ax = plt.subplots(figsize=(9, 3.4))
bars = ax.barh(["Doctors & medical services", "Everything mined or grown\n(nickel, cobalt, sugar, tobacco, oil)"], [5.3, 2.0], color=[BLUE, GREY])
for b, t in zip(bars, ["$5.3B", "< $2B"]):
    ax.text(b.get_width() + 0.08, b.get_y() + b.get_height()/2, t, va="center", fontweight="bold")
ax.invert_yaxis(); ax.set_xlim(0, 6.5); ax.set_xlabel("Export earnings, $ billions per year")
ax.set_title("Cuba's main export is people, not resources", loc="left", fontweight="bold")
save(fig, "exports")

# 5 strike odds
fig, ax = plt.subplots(figsize=(9, 4))
labels = ["Metaculus forecasts\n(by Dec 31, 2026)", "Polymarket betting\n(by Dec 31, 2026)", "Our estimate\n(by end-2027)", "History base rate\n(by end-2027)"]
vals = [5, 18, 30, 40]
bars = ax.barh(labels, vals, color=[GREEN, AMBER, BLUE, GREY])
for b in bars:
    ax.text(b.get_width() + 0.8, b.get_y() + b.get_height()/2, f"{b.get_width():g}%", va="center", fontweight="bold")
ax.invert_yaxis(); ax.set_xlim(0, 50); ax.set_xlabel("Chance the US strikes Cuba")
ax.set_title("Will the US strike Cuba? Estimates differ by time window", loc="left", fontweight="bold")
save(fig, "strike-odds")

# 6 scenarios
fig, ax = plt.subplots(figsize=(9, 4))
labels = ["Muddle through under siege", "Insider deal: leaders leave,\nsystem stays under US control", "Collapse + migration wave", "Vietnam-style reform"]
vals = [40, 35, 15, 7]
cols = [GREY, BLUE, RED, GREEN]
bars = ax.barh(labels, vals, color=cols)
for b in bars:
    ax.text(b.get_width() + 0.8, b.get_y() + b.get_height()/2, f"{b.get_width():g}%", va="center", fontweight="bold")
ax.invert_yaxis(); ax.set_xlim(0, 50); ax.set_xlabel("Probability by end of 2027")
ax.set_title("How this probably ends (by end-2027)", loc="left", fontweight="bold")
save(fig, "scenarios")
print("ok")
