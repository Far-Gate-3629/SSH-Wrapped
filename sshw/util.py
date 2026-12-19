"""Paths, tiny helpers and the download utility."""
import os
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# personal log + everything derived from it lives in demo/private/
PRIVATE = os.path.join(BASE, "demo", "private")
LOG = os.path.join(PRIVATE, "failed-ssh-logins.txt")
CSV_OUT = os.path.join(PRIVATE, "attempts.csv")
GEO_DB = os.path.join(BASE, "data", "ip-isp-country-2026-12.csv.gz")
STATS = os.path.join(PRIVATE, "stats.json")
CSV_HEADER = ["ts", "date", "hour", "ip", "user", "pid",
              "guesses", "asn", "isp", "country"]
DATA_DIR = os.path.join(BASE, "data")
FONT_DIR = os.path.join(BASE, "wrapped", "fonts")


def fmt(n):
    return f"{n:,}"


def plural(n, word):
    return f"{fmt(n)} {word}{'' if n == 1 else 's'}"


def _download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "sshw"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        f.write(r.read())
