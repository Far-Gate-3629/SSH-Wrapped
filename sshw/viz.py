"""chart: daily-attempts timeline PNG (matplotlib imported lazily)."""
import csv
import os
import re
import sys
from collections import Counter
from datetime import date as D, timedelta

from .util import BASE, fmt


def cmd_chart(a):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    name = a.name or "all"
    all_mode = name.strip().lower() == "all"
    tl = name.strip().lower()

    by_day, by_hour = Counter(), Counter()
    ips = set()
    global_last = ""
    total = 0
    with open(a.csv, newline="") as f:
        for r in csv.DictReader(f):
            if r["date"] > global_last:
                global_last = r["date"]
            if not all_mode and r["isp"].strip().lower() != tl:
                continue
            total += 1
            by_day[r["date"]] += 1
            by_hour[int(r["hour"])] += 1
            ips.add(r["ip"])

    if total == 0:
        print(f"no rows for {name!r} in {a.csv}", file=sys.stderr)
        sys.exit(1)

    d0 = D.fromisoformat(min(by_day))
    d1 = D.fromisoformat(global_last)  # log keeps going after they stop
    days, vals = [], []
    d = d0
    while d <= d1:
        days.append(d)
        vals.append(by_day.get(d.isoformat(), 0))
        d += timedelta(days=1)

    same_year = d0.year == D.fromisoformat(max(by_day)).year
    rng = (f"{d0.strftime('%b')} {d0.day} – "
           f"{D.fromisoformat(max(by_day)).strftime('%b')} "
           f"{D.fromisoformat(max(by_day)).day}"
           + (f", {d0.year}" if not same_year else ""))
    silent = ", then silent" if max(by_day) < global_last else ""
    label = "ALL TRAFFIC" if all_mode else name

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(13, 7.5), gridspec_kw={"height_ratios": [3, 1.15]},
        facecolor="#0d1117")
    fig.subplots_adjust(hspace=0.32, left=0.08, right=0.97, top=0.90,
                        bottom=0.09)

    mx = max(vals) or 1
    colors = ["#e5534b" if v >= 0.6 * mx else "#d29922" if v >= 0.25 * mx
              else "#3fb950" for v in vals]
    ax1.bar(days, vals, color=colors, width=1.0)
    peak_i = max(range(len(vals)), key=lambda i: vals[i])
    ax1.annotate(f"peak {vals[peak_i]:,}\n{days[peak_i]}",
                 xy=(days[peak_i], vals[peak_i]),
                 xytext=(days[peak_i] + timedelta(8), vals[peak_i] * 0.78),
                 color="#c9d1d9", fontsize=9,
                 arrowprops=dict(arrowstyle="->", color="#8b949e"))
    last = D.fromisoformat(max(by_day))
    ax1.axvline(last, color="#58a6ff", linestyle="--", linewidth=1)
    ax1.annotate(f"last seen {last}", xy=(last, 0),
                 xytext=(last - timedelta(9), mx * 0.55),
                 color="#58a6ff", fontsize=9)

    seen_m = set()
    for d, v in zip(days, vals):
        if d.day == 1 and d.isoformat()[:7] not in seen_m:
            seen_m.add(d.isoformat()[:7])
            ax1.axvline(d, color="#30363d", linewidth=0.8)
            ax1.text(d, mx * 0.96, d.strftime("%b"), color="#8b949e",
                     fontsize=9, ha="left", va="top")

    ax1.set_facecolor("#0d1117")
    ax1.tick_params(colors="#8b949e")
    ax1.yaxis.grid(True, color="#21262d")
    ax1.set_axisbelow(True)
    for sp in ax1.spines.values():
        sp.set_color("#30363d")
    ax1.set_title(f"{label} — daily SSH attempts on your VPS   "
                  f"({len(ips)} IPs · {fmt(total)} attempts · "
                  f"{rng}{silent})",
                  color="#c9d1d9", fontsize=13, pad=14)
    ax1.set_ylabel("attempts / day", color="#8b949e")

    hours = list(range(24))
    hv = [by_hour.get(h, 0) for h in hours]
    ax2.bar(hours, hv, color="#58a6ff", width=0.72)
    ax2.set_facecolor("#0d1117")
    ax2.tick_params(colors="#8b949e")
    ax2.yaxis.grid(True, color="#21262d")
    ax2.set_axisbelow(True)
    ax2.set_xticks(hours)
    for sp in ax2.spines.values():
        sp.set_color("#30363d")
    ax2.set_title("by hour of day (UTC)", color="#8b949e", fontsize=10,
                  loc="left")
    ax2.set_xlabel("hour", color="#8b949e")

    fig.text(0.97, 0.015, "source: failed-ssh-logins.txt via sshw.py · "
             "DB-IP Lite", color="#484f58", fontsize=7.5, ha="right")
    out = a.out or os.path.join(
        BASE, re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        + "-over-time.png")
    fig.savefig(out, dpi=150, facecolor="#0d1117")
    print(f"wrote {out}")
