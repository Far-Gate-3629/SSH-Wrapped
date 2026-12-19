"""CLI dispatch: ./sshw.py <command> (or python3 -m sshw).

The huge log is parsed exactly once into attempts.csv (one row per unique
sshd session, geo pre-joined); everything else reads that CSV:

    sshw.py extract   log -> attempts.csv      sshw.py lookup IP -> geo
    sshw.py stats     -> stats.json            sshw.py cards -> story cards
    sshw.py isp NAME  deep-dive one ISP        sshw.py all   -> all three
    sshw.py chart     timeline PNG             sshw.py fetch DB-IP + fonts
"""
import argparse
import os
import subprocess
import sys

from .analyze import cmd_isp, cmd_stats
from .assets import FONT_WEIGHTS, fetch_fonts
from .extract import cmd_extract
from .geo import Geo, combine, fetch_geo
from .util import BASE, CSV_OUT, FONT_DIR, GEO_DB, LOG, PRIVATE, STATS
from .viz import cmd_chart


def cmd_lookup(a):
    geo = Geo()
    ips = a.ips or [l.strip() for l in sys.stdin if l.strip()]
    if not ips:
        print("usage: sshw.py lookup IP [IP ...]  (or pipe IPs on stdin)",
              file=sys.stderr)
        sys.exit(1)
    for ip in ips:
        try:
            asn, isp, ctry = geo.lookup(ip)
        except ValueError:
            print(f"{ip}\tnot a valid IP")
            continue
        if asn or isp or ctry:
            print(f"{ip}\tAS{asn}\t{isp or '-'}\t{ctry or '??'}")
        else:
            print(f"{ip}\t-\t-\tnot found")


def cmd_cards(a):
    if not all(os.path.exists(os.path.join(FONT_DIR, f"Montserrat-{w}.ttf"))
               for w in FONT_WEIGHTS):
        fetch_fonts()
    cmd = [sys.executable, os.path.join(BASE, "wrapped", "make_wrapped.py")]
    if a.stats:
        cmd += ["--stats", a.stats]
    if a.out:
        cmd += ["--out", a.out]
    subprocess.run(cmd, check=True)


def cmd_geobuild(a):
    combine(a.asn, a.country, a.out)


def cmd_all(a):
    d = a.out or PRIVATE
    os.makedirs(os.path.join(d, "cards"), exist_ok=True)
    cmd_extract(argparse.Namespace(log=a.log,
                                   out=os.path.join(d, "attempts.csv"),
                                   no_geo=a.no_geo, geo=a.geo, year=a.year))
    cmd_stats(argparse.Namespace(csv=os.path.join(d, "attempts.csv"),
                                 out=os.path.join(d, "stats.json")))
    cmd_cards(argparse.Namespace(stats=os.path.join(d, "stats.json"),
                                 out=os.path.join(d, "cards")))


def main():
    p = argparse.ArgumentParser(
        prog="sshw", description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("extract", help="log -> attempts.csv (one pass)")
    sp.add_argument("--log", default=LOG)
    sp.add_argument("--out", default=CSV_OUT)
    sp.add_argument("--no-geo", action="store_true",
                    help="skip ASN/ISP/country join")
    sp.add_argument("--geo", default=None,
                    help="geo CSV to use instead of data/ip-isp-country-*")
    sp.add_argument("--year", type=int, default=0,
                    help="year for syslog-style timestamps "
                         "(default: file mtime year)")
    sp.set_defaults(fn=cmd_extract)

    sp = sub.add_parser("stats", help="attempts.csv -> stats.json + summary")
    sp.add_argument("--csv", default=CSV_OUT)
    sp.add_argument("--out", default=STATS)
    sp.set_defaults(fn=cmd_stats)

    sp = sub.add_parser("isp", help="deep-dive one ISP from the CSV")
    sp.add_argument("name")
    sp.add_argument("--csv", default=CSV_OUT)
    sp.add_argument("--json", help="also write results to this JSON file")
    sp.set_defaults(fn=cmd_isp)

    sp = sub.add_parser("chart", help="timeline chart (default: all traffic)")
    sp.add_argument("name", nargs="?", default="all")
    sp.add_argument("--csv", default=CSV_OUT)
    sp.add_argument("--out", help="output PNG path")
    sp.set_defaults(fn=cmd_chart)

    sp = sub.add_parser("lookup", help="IP -> ASN / ISP / country")
    sp.add_argument("ips", nargs="*")
    sp.set_defaults(fn=cmd_lookup)

    sp = sub.add_parser("cards", help="render wrapped/ story cards")
    sp.add_argument("--stats", default=None, help="stats.json to render from")
    sp.add_argument("--out", default=None, help="output directory for cards")
    sp.set_defaults(fn=cmd_cards)

    sp = sub.add_parser("geobuild", help="rebuild combined geo CSV")
    sp.add_argument("--asn", default=os.path.join(
        BASE, "data", "dbip-asn-lite-2026-12.csv.gz"))
    sp.add_argument("--country", default=os.path.join(
        BASE, "data", "dbip-country-lite-2026-12.csv.gz"))
    sp.add_argument("--out", default=GEO_DB)
    sp.set_defaults(fn=cmd_geobuild)

    sp = sub.add_parser("fetch", help="download DB-IP data + fonts (first run)")
    sp.set_defaults(fn=lambda _a: (fetch_geo(), fetch_fonts()))

    sp = sub.add_parser("all", help="extract + stats + cards for one log")
    sp.add_argument("--log", default=LOG, help="input log file")
    sp.add_argument("--out", default=None,
                    help="work dir for attempts.csv/stats.json/cards "
                         "(default: demo/private)")
    sp.add_argument("--no-geo", action="store_true")
    sp.add_argument("--geo", default=None)
    sp.add_argument("--year", type=int, default=0,
                    help="year for syslog-style timestamps")
    sp.set_defaults(fn=cmd_all)

    args = p.parse_args()
    args.fn(args)
