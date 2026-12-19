"""Geo database: point lookups, range scans, DB-IP download + combine."""
import bisect
import csv
import glob
import gzip
import ipaddress
import os
import sys
import time

from .util import DATA_DIR, GEO_DB, _download, fmt

DBIP_URL = "https://download.db-ip.com/free/dbip-{kind}-lite-{ym}.csv.gz"


class Geo:
    """Point lookups against the combined DB-IP CSV (asn, isp, country)."""

    def __init__(self, path=GEO_DB):
        self.cache = {}
        self.starts = None
        if not path or not os.path.exists(path):
            print(f"warning: geo db not found ({path}); geo columns will be "
                  f"empty", file=sys.stderr)
            return
        s, e, a, i, c = [], [], [], [], []
        print(f"loading geo db {os.path.basename(path)}...", file=sys.stderr)
        with gzip.open(path, "rt", newline="") as f:
            r = csv.reader(f)
            next(r, None)
            for row in r:
                if len(row) < 5:
                    continue
                s.append(int(ipaddress.ip_address(row[0])))
                e.append(int(ipaddress.ip_address(row[1])))
                a.append(row[2])
                i.append(row[3])
                c.append(row[4])
        self.starts, self.ends, self.asn, self.isp, self.ctry = s, e, a, i, c
        print(f"  {fmt(len(s))} ranges loaded", file=sys.stderr)

    def lookup(self, ip):
        """-> (asn, isp, country); empty strings when unknown/invalid."""
        hit = self.cache.get(ip)
        if hit is not None:
            return hit
        res = ("", "", "")
        if self.starts is not None:
            try:
                n = int(ipaddress.ip_address(ip))
            except ValueError:
                n = None
            if n is not None:
                i = bisect.bisect_right(self.starts, n) - 1
                if i >= 0 and n <= self.ends[i]:
                    res = (self.asn[i], self.isp[i], self.ctry[i])
        self.cache[ip] = res
        return res


def find_geo_db():
    hits = sorted(glob.glob(os.path.join(DATA_DIR, "ip-isp-country-*.csv.gz")))
    return hits[-1] if hits else None


def geo_ranges_for(isp_lower, path=GEO_DB):
    """All DB rows belonging to one ISP: [(start, end, asn, country), ...]."""
    out = []
    if not os.path.exists(path):
        return out
    with gzip.open(path, "rt", newline="") as f:
        r = csv.reader(f)
        next(r, None)
        for row in r:
            if len(row) >= 5 and row[3].strip().lower() == isp_lower:
                out.append((row[0], row[1], row[2], row[4]))
    return out


def combine(asn_path, country_path, out):
    """Combine DB-IP ASN Lite + Country Lite into one CSV."""
    print("Loading country ranges...", file=sys.stderr)
    starts, ends, codes = [], [], []
    with gzip.open(country_path, "rt", newline="") as f:
        for row in csv.reader(f):
            if len(row) < 3:
                continue
            try:  # tolerate header / junk rows
                s = int(ipaddress.ip_address(row[0]))
                e = int(ipaddress.ip_address(row[1]))
            except ValueError:
                continue
            starts.append(s)
            ends.append(e)
            codes.append(row[2])
    print(f"  {fmt(len(starts))} country ranges loaded", file=sys.stderr)

    n = matched = 0
    with gzip.open(out, "wt", newline="") as o:
        w = csv.writer(o)
        w.writerow(["ip_start", "ip_end", "asn", "isp", "country"])
        with gzip.open(asn_path, "rt", newline="") as f:
            for row in csv.reader(f):
                if len(row) < 4:
                    continue
                try:  # tolerate header / junk rows
                    s = int(ipaddress.ip_address(row[0]))
                except ValueError:
                    continue
                n += 1
                i = bisect.bisect_right(starts, s) - 1
                cc = codes[i] if i >= 0 and s <= ends[i] else ""
                if cc:
                    matched += 1
                w.writerow([row[0], row[1], row[2], row[3], cc])
    print(f"Done: {fmt(n)} ASN rows, {fmt(matched)} with country "
          f"({100.0 * matched / n:.1f}%) -> {out}", file=sys.stderr)


def fetch_geo():
    """Newest DB-IP lite month, combined into one CSV. Path, or None."""
    db = find_geo_db()
    if db:
        return db
    os.makedirs(DATA_DIR, exist_ok=True)
    now = time.localtime()
    for back in range(7):
        y, m = now.tm_year, now.tm_mon - back
        while m < 1:
            y, m = y - 1, m + 12
        ym = f"{y:04d}-{m:02d}"
        asn = os.path.join(DATA_DIR, f"dbip-asn-lite-{ym}.csv.gz")
        ctry = os.path.join(DATA_DIR, f"dbip-country-lite-{ym}.csv.gz")
        try:
            for path, kind in ((asn, "asn"), (ctry, "country")):
                if not os.path.exists(path):
                    print(f"downloading {os.path.basename(path)}...",
                          file=sys.stderr)
                    _download(DBIP_URL.format(kind=kind, ym=ym), path)
        except OSError as e:
            print(f"  db-ip {ym}: {e}", file=sys.stderr)
            continue
        out = os.path.join(DATA_DIR, f"ip-isp-country-{ym}.csv.gz")
        combine(asn, ctry, out)
        return out
    return None
