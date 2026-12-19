#!/usr/bin/env python3
"""Build the repo's sample preview image from fully mocked data.

The mock log uses local (RFC1918) IPs and randomly generated usernames /
ISP names — no real log, IP or name is involved. It runs the real
pipeline (extract -> stats -> cards) against a mock geo CSV and
composes a 3x2 grid of six cards into docs/preview.png.
"""
import csv
import gzip
import os
import random
import subprocess
import sys
import tempfile
from datetime import date, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(BASE))
OUT = os.path.join(ROOT, "docs", "preview.png")
SHOWN = ["01-cover.png", "02-total-attempts.png", "03-top-stalkers.png",
         "11-usernames.png", "12-the-regular.png", "13-outro.png"]

rng = random.Random(42)
SYL = ["ka", "lo", "mi", "tu", "ve", "xa", "bo", "ri", "ne", "da",
       "sul", "po", "fer", "la", "gor", "the", "ni", "va", "sel", "ko"]
ISP_WORDS = ["grey", "moose", "velka", "pixie", "bramble", "quill",
             "north", "owl", "amber", "ferny", "stout", "mirel"]
ISP_SUFFIX = ["HOSTING", "NETWORKS", "SRL", "LTD", "DATA CENTRE", "BV"]
COUNTRIES = ["NL", "DE", "FR", "GB", "US", "TR", "PL", "ES"]
SUBNETS = ["192.168.4", "192.168.17", "10.20.30", "10.99.7",
           "172.16.9", "172.31.44"]


def rand_name():
    return "".join(rng.choice(SYL) for _ in range(rng.randint(2, 3)))


def rand_isp():
    return (rng.choice(ISP_WORDS) + " " + rng.choice(ISP_WORDS) + " "
            + rng.choice(ISP_SUFFIX)).upper()


def main():
    tmp = tempfile.mkdtemp(prefix="sshw-mock-")
    geo = os.path.join(tmp, "geo-mock.csv.gz")
    log = os.path.join(tmp, "mock-log.txt")
    attempts = os.path.join(tmp, "attempts.csv")
    stats = os.path.join(tmp, "stats.json")
    cards = os.path.join(tmp, "cards")

    # mock geo: one /24 per local subnet, random ISP name + country
    isps = [(rand_isp(), rng.choice(COUNTRIES)) for _ in SUBNETS]
    with gzip.open(geo, "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ip_start", "ip_end", "asn", "isp", "country"])
        for i, s in enumerate(SUBNETS):
            w.writerow([f"{s}.0", f"{s}.255", rng.randint(64000, 65000),
                        *isps[i]])

    # mock log: block format, local IPs, random usernames
    users = [rand_name() for _ in range(9)] + ["root", "admin"]
    weights = [5, 4, 3, 3, 2, 2, 2, 1, 1, 1, 1, 1][:len(SUBNETS) + 2]
    pid, d = 50000, date(2026, 6, 1)
    lines = []
    while d <= date(2026, 8, 14):
        if not (d.weekday() == 6 and rng.random() < 0.5):   # some zero days
            for _ in range(rng.randint(1, 4)):
                i = rng.choices(range(len(SUBNETS)), weights[:len(SUBNETS)])[0]
                ip = f"{SUBNETS[i]}.{rng.randint(2, 250)}"
                user = rng.choice(users)
                pid += 1
                iso = (f"{d.isoformat()}T{rng.randint(0, 23):02d}:"
                       f"{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}+00:00")
                port = rng.randint(1024, 65000)
                blocks = []
                if rng.random() < 0.5:
                    blocks.append(f"Invalid user {user} from {ip} port {port}")
                if rng.random() < 0.4:
                    blocks.append(f"Failed password for {user} from {ip} "
                                  f"port {port} ssh2")
                blocks.append(f"Failed password for invalid user {user} "
                              f"from {ip} port {port} ssh2")
                for b in blocks:
                    lines.append(f"----------------------------------------\n"
                                 f"Time: {iso} mock-host\nIP: {ip}\n"
                                 f"Attempted user: {user}\n"
                                 f"Full log: {iso} mock-host "
                                 f"sshd-session[{pid}]: {b}\n")
        d += timedelta(days=1)
    with open(log, "w") as f:
        f.writelines(lines)

    py = sys.executable
    sshw = os.path.join(ROOT, "sshw.py")
    for cmd in (["extract", "--log", log, "--geo", geo, "--out", attempts],
                ["stats", "--csv", attempts, "--out", stats],
                ["cards", "--stats", stats, "--out", cards]):
        subprocess.run([py, sshw] + cmd, check=True,
                       stdout=subprocess.DEVNULL)

    # compose: 3x2 grid of the six shown cards
    from PIL import Image
    tw = 320
    th = int(tw * 1920 / 1080)
    pad = 24
    grid = Image.new("RGB", (3 * tw + 4 * pad, 2 * th + 3 * pad), "#0d1117")
    for i, name in enumerate(SHOWN):
        im = Image.open(os.path.join(cards, name)).resize((tw, th))
        grid.paste(im, (pad + (i % 3) * (tw + pad), pad + (i // 3) * (th + pad)))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    grid.save(OUT)
    print(f"wrote {OUT}  ({len(lines)} mock blocks, "
          f"{len(set(u for u in users))} random usernames)")


if __name__ == "__main__":
    main()
