"""Aggregation: stats.json summaries and per-ISP deep dives from attempts.csv."""
import csv
import ipaddress
import json
import sys
from collections import Counter
from datetime import date as D, timedelta

from .geo import geo_ranges_for
from .util import fmt, plural


def cmd_stats(a):
    by_day, by_month, by_hour = Counter(), Counter(), Counter()
    by_ip, by_user = Counter(), Counter()
    isp_c, isp_ctry, ctry_c = Counter(), Counter(), Counter()
    ip_geo, ip_days = {}, {}
    ip_unknown = guesses_total = 0
    first_ts = last_ts = ""

    with open(a.csv, newline="") as f:
        for r in csv.DictReader(f):
            d = r["date"]
            by_day[d] += 1
            by_month[d[:7]] += 1
            by_hour[int(r["hour"])] += 1
            guesses_total += int(r["guesses"])
            ts = r["ts"]
            if not first_ts or ts < first_ts:
                first_ts = ts
            if ts > last_ts:
                last_ts = ts
            if r["ip"]:
                by_ip[r["ip"]] += 1
                ip_geo.setdefault(r["ip"], (r["asn"], r["isp"], r["country"]))
                ip_days.setdefault(r["ip"], set()).add(d)
            else:
                ip_unknown += 1
            if r["isp"]:
                isp_c[r["isp"]] += 1
                if r["country"]:
                    isp_ctry[(r["isp"], r["country"])] += 1
            if r["country"]:
                ctry_c[r["country"]] += 1
            if r["user"]:
                by_user[r["user"]] += 1

    if not first_ts:
        sys.exit(f"{a.csv} has no attempt rows — nothing to summarize")

    # fill every day in range + longest attacked streak
    d0, d1 = D.fromisoformat(first_ts[:10]), D.fromisoformat(last_ts[:10])
    all_days = {}
    d = d0
    while d <= d1:
        all_days[d.isoformat()] = by_day.get(d.isoformat(), 0)
        d += timedelta(days=1)
    streak = best = 0
    prev = None
    for s in sorted(all_days):
        if all_days[s] > 0:
            cont = prev and D.fromisoformat(s) - D.fromisoformat(prev) == \
                timedelta(days=1)
            streak = streak + 1 if cont else 1
            best = max(best, streak)
        else:
            streak = 0
        prev = s

    isp_best = {}
    for (isp, ctry), c in isp_ctry.items():
        if c > isp_best.get(isp, (0, ""))[0]:
            isp_best[isp] = (c, ctry)

    # longest consecutive-day streak per attacking IP ("the regulars")
    champs = []
    for ipx, ds in ip_days.items():
        crun = cbest = 1          # per-IP vars; do not reuse `best` above!
        cstart = cprev = min(ds)
        for d in sorted(ds)[1:]:
            crun = crun + 1 if D.fromisoformat(d) - D.fromisoformat(cprev) == \
                timedelta(days=1) else 1
            if crun == 1:
                cstart = d
            cbest = max(cbest, crun)
            cprev = d
        champs.append((ipx, cbest, cstart))
    champs.sort(key=lambda x: (-x[1], -by_ip[x[0]]))
    most_persistent = []
    for ipx, cp_streak, cstart in champs[:3]:   # again: keep `best` free
        end = (D.fromisoformat(cstart)
               + timedelta(days=cp_streak - 1)).isoformat()
        most_persistent.append([ipx, cp_streak, by_ip[ipx], cstart, end,
                                *ip_geo.get(ipx, ("", "", ""))])

    stats = {
        "meta": {"first_ts": first_ts, "last_ts": last_ts},
        "totals": {
            "attempts": sum(by_day.values()),
            "ip_unknown_attempts": ip_unknown,
            "unique_ips": len(by_ip),
            "unique_users": len(by_user),
            "unique_isps": len(isp_c),
            "isp_attempts_total": sum(isp_c.values()),
            "unique_countries": len(ctry_c),
            "days_attacked": sum(1 for v in all_days.values() if v > 0),
            "days_in_range": len(all_days),
            "zero_days": sum(1 for v in all_days.values() if v == 0),
            "streak_days": best,
            "password_guesses": guesses_total,
        },
        "by_day": all_days,
        "by_month": dict(sorted(by_month.items())),
        "by_hour": {str(h): by_hour.get(h, 0) for h in range(24)},
        "top_ips": [[ip, c, *ip_geo[ip]] for ip, c in by_ip.most_common(25)],
        "by_user": [[u, c] for u, c in by_user.most_common(15)],
        "by_isp": [[i, c, isp_best.get(i, (0, ""))[1]]
                   for i, c in isp_c.most_common(12)],
        "by_country": [[c, n] for c, n in ctry_c.most_common(12)],
        # [ip, streak_days, attempts, first_day, last_day, asn, isp, country]
        "most_persistent": most_persistent,
    }
    with open(a.out, "w") as f:
        json.dump(stats, f, indent=1)

    t = stats["totals"]
    print(f"\n=== SSH WRAPPED STATS ({a.csv} -> {a.out}) ===")
    print(f"range:            {first_ts} -> {last_ts}")
    print(f"attempts:         {fmt(t['attempts'])} (unique sshd sessions)")
    print(f"password guesses: {fmt(t['password_guesses'])}")
    print(f"unique IPs:       {fmt(t['unique_ips'])} | "
          f"users: {fmt(t['unique_users'])}")
    print(f"days attacked:    {t['days_attacked']}/{t['days_in_range']} "
          f"(zero days: {t['zero_days']}) | streak: {t['streak_days']}")
    print("\nmonths:", stats["by_month"])
    print("\ntop ISPs:")
    for i, c, _ in stats["by_isp"][:8]:
        print(f"  {c:>9}  {i}")
    print("\ntop countries:")
    for c, n in stats["by_country"][:8]:
        print(f"  {n:>9}  {c}")
    print("\ntop IPs:")
    for row in stats["top_ips"][:8]:
        print(f"  {row[1]:>8}  {row[0]:<16} AS{row[2]:<7} "
              f"{row[3][:40]:<40} {row[4]}")
    print("\ntop users:")
    for u, c in stats["by_user"][:8]:
        print(f"  {c:>9}  {u}")
    peak_day = max(all_days.items(), key=lambda kv: kv[1])
    quiet_day = min(((k, v) for k, v in all_days.items() if v > 0),
                    key=lambda kv: kv[1])
    peak_hour = max(stats["by_hour"].items(), key=lambda kv: kv[1])
    print(f"\nworst day: {peak_day[0]} ({fmt(peak_day[1])})")
    print(f"quietest active day: {quiet_day[0]} ({fmt(quiet_day[1])})")
    print(f"peak hour: {peak_hour[0]}:00 ({fmt(peak_hour[1])})")
    mp = stats["most_persistent"][0]
    print(f"most persistent: {mp[0]} — {plural(mp[1], 'day')} in a row "
          f"({plural(mp[2], 'knock')}, {mp[3]} -> {mp[4]})")


def cmd_isp(a):
    tl = a.name.strip().lower()
    by_ip, by_day, by_month, by_hour = Counter(), Counter(), Counter(), Counter()
    by_user, asns, isp_c = Counter(), Counter(), Counter()
    first_ts = last_ts = ""
    total = 0

    with open(a.csv, newline="") as f:
        for r in csv.DictReader(f):
            isp_c[r["isp"]] += 1
            if r["isp"].strip().lower() != tl:
                continue
            total += 1
            d = r["date"]
            by_ip[r["ip"]] += 1
            by_day[d] += 1
            by_month[d[:7]] += 1
            by_hour[int(r["hour"])] += 1
            if r["asn"]:
                asns[r["asn"]] += 1
            if r["user"]:
                by_user[r["user"]] += 1
            ts = r["ts"]
            if not first_ts or ts < first_ts:
                first_ts = ts
            if ts > last_ts:
                last_ts = ts

    if total == 0:
        print(f"no rows for ISP {a.name!r} in {a.csv}", file=sys.stderr)
        print("known ISPs (top 10):", file=sys.stderr)
        for i, c in isp_c.most_common(10):
            print(f"  {c:>9}  {i}", file=sys.stderr)
        sys.exit(1)

    d0, d1 = min(by_day), max(by_day)
    all_days = {}
    d = D.fromisoformat(d0)
    while d <= D.fromisoformat(d1):
        all_days[d.isoformat()] = by_day.get(d.isoformat(), 0)
        d += timedelta(days=1)
    active = sum(1 for v in all_days.values() if v > 0)
    peak_day = max(by_day.items(), key=lambda kv: kv[1])
    peak_hour = max(by_hour.items(), key=lambda kv: kv[1])

    print(f"\n=== {a.name} ===")
    print(f"attempts:          {fmt(total)} unique sshd sessions")
    print(f"unique IPs:        {fmt(len(by_ip))}")
    print(f"ASNs:              " + ", ".join(f"AS{x}" for x in sorted(asns)))
    print(f"first attempt:     {first_ts}")
    print(f"last attempt:      {last_ts}")
    print(f"days attacked:     {active}/{len(all_days)}")
    print(f"peak day:          {peak_day[0]} ({fmt(peak_day[1])})")
    print(f"peak hour:         {peak_hour[0]:02d}:00 ({fmt(peak_hour[1])})")
    print("\nby month:")
    for m, c in sorted(by_month.items()):
        print(f"  {m}  {c:>9}")
    print("\ntop IPs:")
    for i, c in by_ip.most_common(15):
        print(f"  {c:>8}  {i}")
    print("\ntop usernames tried:")
    for u, c in by_user.most_common(10):
        print(f"  {c:>8}  {u}")

    if a.json:
        ranges = geo_ranges_for(tl)
        alloc4 = sum(
            int(ipaddress.ip_address(e)) - int(ipaddress.ip_address(s)) + 1
            for s, e, _a, _c in ranges
            if ipaddress.ip_address(s).version == 4)
        result = {
            "target": a.name,
            "asns": ["AS" + x for x in sorted(asns)],
            "unique_ips_used": len(by_ip),
            "total_attempts": total,
            "first_attempt": first_ts,
            "last_attempt": last_ts,
            "first_day": d0,
            "last_day": d1,
            "days_attacked": active,
            "days_in_range": len(all_days),
            "peak_day": list(peak_day),
            "peak_hour": list(peak_hour),
            "by_day": all_days,
            "by_month": dict(sorted(by_month.items())),
            "by_hour": {str(h): by_hour.get(h, 0) for h in range(24)},
            "top_ips": [[i, c] for i, c in by_ip.most_common(15)],
            "top_users": [[u, c] for u, c in by_user.most_common(10)],
            "db_ranges": [[s, e, "AS" + x, c] for s, e, x, c in ranges],
            "ips_allocated_in_db_v4": alloc4,
        }
        with open(a.json, "w") as f:
            json.dump(result, f, indent=1)
        print(f"\nwrote {a.json}", file=sys.stderr)
