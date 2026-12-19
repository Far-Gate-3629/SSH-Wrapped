"""extract: one pass over a log -> attempts.csv (one row per sshd session)."""
import csv
import os
import sys
import time

from filters import (USER_NOISE, NON_ATTEMPT_EVENTS, INFORMATIONAL_EVENTS,
                     GUESS_EVENTS)
from .geo import Geo, fetch_geo, find_geo_db
from .parse import (MONTH_NUM, PID_RE, P_F, P_IP, P_T, P_U, SEP,
                    TS_ISO_RE, TS_SYSLOG_RE, _IP_PLACEHOLDERS_B, classify,
                    detect_mode, recover_ip, recover_user)
from .util import CSV_HEADER, GEO_DB, fmt


def cmd_extract(a):
    t0 = time.time()
    if a.no_geo:
        geo = Geo(None)
    else:
        geo = Geo(a.geo or find_geo_db() or fetch_geo() or GEO_DB)
    mode = detect_mode(a.log)
    print(f"log format: "
          f"{'fail2ban-style blocks' if mode == 'blocks' else 'raw sshd/auth lines'}",
          file=sys.stderr)
    # (date, pid) -> [ts, ip, user, guesses, blocks]
    sessions = {}
    ts = ip = user = b""
    nblocks = skipped = nopid = ignored = 0
    year = a.year or time.localtime(os.path.getmtime(a.log)).tm_year
    prev_mon = None  # syslog timestamps carry no year; infer + handle rollover

    def add(ts_s, ip_field, user_field, full):
        """One log block: fold it into its sshd session (date, pid)."""
        nonlocal nblocks, skipped, nopid, ignored
        nblocks += 1
        ev = classify(full)
        if ev in NON_ATTEMPT_EVENTS:          # e.g. console login, not ssh
            skipped += 1
            return
        if mode == "raw" and ev in INFORMATIONAL_EVENTS:
            ignored += 1                      # success / informational line
            return
        m = PID_RE.search(full)
        if not m:
            nopid += 1
            return
        key = (ts_s[:10], int(m.group(1)))
        e = sessions.get(key)
        if e is None:
            e = sessions[key] = [ts_s, "", "", 0, 0]
        e[4] += 1
        if ev in GUESS_EVENTS:
            e[3] += 1
        if not e[1]:  # "IP:" field is often a placeholder; first real one wins
            e[1] = ("" if ip_field in _IP_PLACEHOLDERS_B else ip_field.decode())
            if not e[1]:
                e[1] = recover_ip(full)
        if not e[2]:
            u = user_field.decode()
            e[2] = "" if u in USER_NOISE else u
            if not e[2]:
                e[2] = recover_user(full)

    with open(a.log, "rb") as fh:
        for n, line in enumerate(fh, 1):
            if n % 2_000_000 == 0:
                print(f"  {n / 1e6:.0f}M lines, {len(sessions):,} sessions...",
                      file=sys.stderr)
            if mode == "blocks":
                if line.startswith(SEP):
                    continue
                if line.startswith(P_T):
                    ts = line[6:].strip()
                elif line.startswith(P_IP):
                    ip = line[4:].strip()
                elif line.startswith(P_U):
                    user = line[len(P_U):].strip()
                elif line.startswith(P_F):
                    full = line[len(P_F):].rstrip(b"\n")
                    ts_s = ts.split(b" ")[0].decode()
                    if ts_s:
                        add(ts_s, ip, user, full)
            else:
                m = TS_ISO_RE.match(line)
                if m:
                    ts_s = m.group(1).decode()
                else:
                    m = TS_SYSLOG_RE.match(line)
                    if not m:
                        continue
                    mon = MONTH_NUM[m.group(1).decode()]
                    if prev_mon is None:
                        prev_mon = mon
                    elif prev_mon - mon > 6:     # year rolled over (Dec->Jan)
                        year += 1
                    prev_mon = mon
                    ts_s = (f"{year:04d}-{mon:02d}-{int(m.group(2)):02d}T"
                            + m.group(3).decode())
                add(ts_s, b"", b"", line.rstrip(b"\n"))

    rows = sorted(sessions.items(), key=lambda kv: (kv[1][0], kv[0][1]))
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(CSV_HEADER)
        for (day, pid), (ts_s, ip_s, user_s, guesses, _blocks) in rows:
            asn = isp = ctry = ""
            if ip_s:
                asn, isp, ctry = geo.lookup(ip_s)
            w.writerow([ts_s, day, int(ts_s[11:13]), ip_s, user_s, pid,
                        guesses, asn, isp, ctry])

    guesses = sum(e[3] for e in sessions.values())
    no_ip = sum(1 for e in sessions.values() if not e[1])
    print(f"\nparsed {fmt(nblocks)} log blocks -> {fmt(len(rows))} unique "
          f"sessions ({fmt(guesses)} password guesses)", file=sys.stderr)
    print(f"skipped: {fmt(skipped)} non-attempt events, {fmt(nopid)} no-pid"
          + (f", {fmt(ignored)} non-failure lines" if mode == "raw" else "")
          + f" | sessions without ip: {no_ip}", file=sys.stderr)
    print(f"wrote {a.out} in {time.time() - t0:.0f}s", file=sys.stderr)
