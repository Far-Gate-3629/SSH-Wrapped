![SSH Wrapped](docs/logo.png)

# SSH Wrapped

Failed SSH logins in, story deck out. One script (`sshw.py`) parses the log
once into `attempts.csv`; stats, charts and the 13 story cards all read
that.

## Quickstart

**1. Get the failed logins off your machine.** Either format works — raw
sshd lines or fail2ban-style blocks; successful logins are skipped:

```bash
journalctl --no-pager -u ssh -u sshd > auth.log    # "sshd" on RHEL-family
sudo cat /var/log/auth.log > auth.log              # or just copy the file
```

**2. Build the wrapped:**

```bash
pip install pillow matplotlib
./sshw.py all --log auth.log --out deck
```

The first run auto-downloads the geo database (DB-IP) and the fonts.
You get `deck/attempts.csv`, `deck/stats.json` and `deck/cards/` —
13 story cards (1080×1920) plus a preview sheet.

Your own log already sits in `demo/private/failed-ssh-logins.txt`, so for
it plain `./sshw.py all` works and writes into `demo/private/`.

Flags you might need: `--no-geo` (skip the DB-IP join), `--year 2026`
(syslog timestamps carry no year; otherwise inferred from the file's mtime).

![Sample deck rendered from mock data](docs/preview.png)

## Everything else reads attempts.csv

| command | what it does |
|---|---|
| `./sshw.py stats` | re-summarize a CSV -> stats.json |
| `./sshw.py isp "NAME"` | deep-dive one attacker network (`--json` to save) |
| `./sshw.py chart [NAME]` | daily timeline PNG (no name = all traffic) |
| `./sshw.py lookup 1.2.3.4` | IP -> ASN / ISP / country |
| `./sshw.py cards` | (re-)render the story cards |
| `./sshw.py fetch` | download DB-IP data + fonts (first run does this) |

## Tuning & testing

- `filters.py` — the words that decide what counts as an attack; edit freely.
- The puns live in `wrapped/make_wrapped.py` (`PUNS` pools) and re-roll on
  every render, but stay data-fitting (counts, usernames, years are
  placeholders; fallback cards appear when a topic has no data).
- Any log works: 2 attempts or 683k, one IP or 138 countries, any year.
- `demo/cases/` holds four synthetic test logs; rebuild one deck with:

```bash
C=04-multi-month
./sshw.py all --log demo/cases/$C.txt --out demo/cards/$C
```

## Layout

```
sshw.py               entry point -> sshw/ package
sshw/                 the CLI: parse, geo, extract, analyze, viz, cli
filters.py            the words that decide what counts as an attack
wrapped/              card renderer + fonts (fetched, not committed)
data/                 DB-IP files (fetched, not committed)
demo/cases/           synthetic test logs
demo/private/         your log + its outputs (gitignored)
```

## Licences

Code: MIT. Geo data: DB-IP Lite, CC BY 4.0 (fetched; credited on the outro
card). Fonts: Montserrat, SIL OFL 1.1 (fetched; text in `wrapped/fonts/`).