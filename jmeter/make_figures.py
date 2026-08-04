#!/usr/bin/env python3
"""Reads the .jtl files JMeter wrote and makes the three charts in the report.

Run from this folder:  python make_figures.py
"""
import csv
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "results")
FIGDIR = os.path.join(os.path.dirname(HERE), "report", "figures")
os.makedirs(FIGDIR, exist_ok=True)

RUNS = [("baseline", 1), ("load05", 5), ("load10", 10),
        ("load25", 25), ("load50", 50), ("stress", 200)]
ENDPOINTS = ["Home", "Category", "Search", "Image"]
COLOR = {"Home": "#2a78d6", "Category": "#eb6834",
         "Search": "#1baf7a", "Image": "#eda100"}
MARKER = {"Home": "o", "Category": "s", "Search": "^", "Image": "D"}

# Figures are drawn at exactly \textwidth (516pt in the IEEE template) so
# includegraphics does not rescale them and the 10pt labels stay 10pt.
FULL_W = 516.0 / 72.27
plt.rcParams.update({
    "font.size": 10, "axes.labelsize": 10, "axes.titlesize": 10,
    "xtick.labelsize": 10, "ytick.labelsize": 10, "legend.fontsize": 10,
    "axes.edgecolor": "#c3c2b7", "grid.color": "#e1e0d9",
    "xtick.color": "#898781", "ytick.color": "#898781",
    "figure.facecolor": "white", "savefig.bbox": "tight",
})


def tidy(ax):
    ax.grid(True, axis="y", zorder=0)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def load(name):
    path = os.path.join(RESULTS, name + ".jtl")
    with open(path, newline="", encoding="utf-8", errors="replace") as fh:
        return [r for r in csv.DictReader(fh)]


def pct(values, q):
    v = sorted(values)
    return v[min(int(len(v) * q), len(v) - 1)] if v else float("nan")


# --- Figure 1: what one user sees -------------------------------------------
rows = load("baseline")
p50 = [pct([int(r["elapsed"]) for r in rows if r["label"] == e], 0.50) for e in ENDPOINTS]
p95 = [pct([int(r["elapsed"]) for r in rows if r["label"] == e], 0.95) for e in ENDPOINTS]
size = [np.mean([int(r["bytes"]) for r in rows if r["label"] == e]) / 1024 for e in ENDPOINTS]

fig, (a, b) = plt.subplots(1, 2, figsize=(FULL_W, 2.4))
x = np.arange(len(ENDPOINTS))
a.bar(x - 0.19, p50, 0.36, color=[COLOR[e] for e in ENDPOINTS], zorder=3, label="p50")
a.bar(x + 0.19, p95, 0.36, color=[COLOR[e] for e in ENDPOINTS], alpha=0.55, zorder=3, label="p95")
a.set_xticks(x); a.set_xticklabels(ENDPOINTS)
a.set_ylabel("response time (ms)")
a.set_title("(a) Response time, 1 user", loc="left")
a.legend(frameon=False, loc="upper right")
tidy(a)

b.bar(x, size, 0.5, color=[COLOR[e] for e in ENDPOINTS], zorder=3)
b.set_xticks(x); b.set_xticklabels(ENDPOINTS)
b.set_ylabel("response size (KiB)")
b.set_title("(b) How much data each one sends", loc="left")
tidy(b)
fig.tight_layout()
for ext in ("pdf", "png"):
    fig.savefig(os.path.join(FIGDIR, "fig1_baseline." + ext), dpi=200)
plt.close(fig)

# --- Figure 2: what happens as users pile on --------------------------------
users, tput, lat = [], [], {e: [] for e in ENDPOINTS}
for name, u in RUNS:
    rows = load(name)
    ok = [r for r in rows if r["success"] == "true"]
    if not ok:
        continue
    t0 = min(int(r["timeStamp"]) for r in rows)
    t1 = max(int(r["timeStamp"]) + int(r["elapsed"]) for r in rows)
    users.append(u)
    # only successful responses count as throughput; a refused connection
    # comes back in ~0 ms and would otherwise look like extra capacity
    tput.append(len(ok) / ((t1 - t0) / 1000))
    for e in ENDPOINTS:
        lat[e].append(pct([int(r["elapsed"]) for r in ok if r["label"] == e], 0.95))

fig, (a, b) = plt.subplots(1, 2, figsize=(FULL_W, 2.4))
a.plot(users, tput, marker="o", lw=2, color="#2a78d6", zorder=3)
a.set_xscale("log", base=2); a.set_xticks(users)
a.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
a.set_xlabel("users"); a.set_ylabel("throughput (req/s)")
a.set_title("(a) Throughput", loc="left")
tidy(a)

for e in ENDPOINTS:
    b.plot(users, lat[e], marker=MARKER[e], lw=2, color=COLOR[e], label=e, zorder=3)
b.set_xscale("log", base=2); b.set_xticks(users)
b.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
b.set_yscale("log")
b.set_xlabel("users"); b.set_ylabel("p95 (ms)")
b.set_title("(b) 95th percentile response time", loc="left")
b.legend(frameon=False, ncol=2, loc="upper left")
tidy(b)
fig.tight_layout()
for ext in ("pdf", "png"):
    fig.savefig(os.path.join(FIGDIR, "fig2_load." + ext), dpi=200)
plt.close(fig)

# --- Figure 3: the stress run, over time ------------------------------------
rows = load("stress")
t0 = min(int(r["timeStamp"]) for r in rows)
buckets = {}
for r in rows:
    buckets.setdefault((int(r["timeStamp"]) - t0) // 5000, []).append(r)
ks = sorted(buckets)
secs = [k * 5 for k in ks]
good = [sum(1 for r in buckets[k] if r["success"] == "true") / 5 for k in ks]
errs = [100 * sum(1 for r in buckets[k] if r["success"] != "true") / len(buckets[k]) for k in ks]

fig, (a, b) = plt.subplots(1, 2, figsize=(FULL_W, 2.4))
a.plot(secs, good, lw=2, color="#2a78d6", zorder=3)
a.set_xlabel("time (s)"); a.set_ylabel("successful req/s")
a.set_title("(a) Throughput during stress test", loc="left")
tidy(a)
b.plot(secs, errs, lw=2, color="#d03b3b", zorder=3)
b.set_ylim(0, 105)
b.set_xlabel("time (s)"); b.set_ylabel("failed requests (%)")
b.set_title("(b) Errors during stress test", loc="left")
tidy(b)
fig.tight_layout()
for ext in ("pdf", "png"):
    fig.savefig(os.path.join(FIGDIR, "fig3_stress." + ext), dpi=200)
plt.close(fig)

print("wrote 3 figures to", FIGDIR)
