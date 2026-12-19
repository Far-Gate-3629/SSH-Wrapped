#!/usr/bin/env python3
"""Render 'SSH WRAPPED <year>' — year-in-review style story cards from stats.json.

All copy that depends on the data (year, date range, partial months, country
counts, ...) is derived from stats.json, so the deck works for any log:
tiny or huge, concentrated or spread out. Cards whose topic has no data
(e.g. no geo info) degrade to a fallback card instead of crashing.
"""
import argparse
import calendar
import json
import os
import random
from datetime import date as D

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
STATS_PATH = os.path.join(BASE, "..", "demo", "private", "stats.json")
FONT_DIR = os.path.join(BASE, "fonts")
OUT_DIR = os.path.join(BASE, "..", "demo", "private", "cards")

W, H = 1080, 1920
N_CARDS = 13          # replaced by len(builders) in main()
YEAR = "2026"         # replaced from stats.json in main()
WHITE = (255, 255, 255)
# ImageDraw on RGBA replaces alpha instead of blending, so "alpha" colors are
# pre-blended to opaque grays that sit well on the dark card backgrounds.
W80 = (210, 210, 210)
W60 = (160, 160, 160)
W45 = (120, 120, 120)

FONT_CACHE = {}


def font(weight, size):
    key = (weight, size)
    if key not in FONT_CACHE:
        FONT_CACHE[key] = ImageFont.truetype(
            os.path.join(FONT_DIR, f"Montserrat-{weight}.ttf"), size)
    return FONT_CACHE[key]


# ---------------------------------------------------------------- helpers
def new_canvas(top, bottom, glows=None, noise=True):
    grad = Image.linear_gradient("L").resize((W, H))
    img = Image.composite(
        Image.new("RGB", (W, H), bottom),
        Image.new("RGB", (W, H), top), grad)
    if glows:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for x, y, r, color, alpha in glows:
            d.ellipse([x - r, y - r, x + r, y + r], fill=(*color, alpha))
        layer = layer.filter(ImageFilter.GaussianBlur(150))
        img = Image.alpha_composite(img.convert("RGBA"), layer)
    if noise:
        n = Image.effect_noise((W, H), 14).convert("RGB")
        img = Image.blend(img.convert("RGB"), n, 0.045).convert("RGBA")
    return img, ImageDraw.Draw(img)


def spaced(draw, cx, y, text, fnt, fill, spacing=8):
    widths = [draw.textlength(c, font=fnt) for c in text]
    total = sum(widths) + spacing * (len(text) - 1)
    x = cx - total / 2
    for c, w in zip(text, widths):
        draw.text((x + w / 2, y), c, font=fnt, fill=fill, anchor="mm")
        x += w + spacing
    return total


def fit(draw, text, weight, max_size, max_width, min_size=36):
    s = max_size
    while s > min_size:
        f = font(weight, s)
        if draw.textlength(text, font=f) <= max_width:
            return f
        s -= 4
    return font(weight, min_size)


def wrap_text(draw, text, fnt, max_width):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if draw.textlength(t, font=fnt) <= max_width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def paragraph(draw, cx, y, text, fnt, fill, max_width, line_height=1.45):
    lh = int(fnt.size * line_height)
    for ln in wrap_text(draw, text, fnt, max_width):
        w = draw.textlength(ln, font=fnt)
        draw.text((cx - w / 2, y), ln, font=fnt, fill=fill)
        y += lh
    return y


def footer(draw, idx, total_cards):
    f = font("Medium", 26)
    txt = f"SSH WRAPPED {YEAR}  ·  {idx:02d}/{total_cards:02d}"
    w = draw.textlength(txt, font=f)
    draw.text(((W - w) / 2, H - 95), txt, font=f, fill=W45)


def date_range_label(S):
    fd = D.fromisoformat(S["meta"]["first_ts"][:10])
    ld = D.fromisoformat(S["meta"]["last_ts"][:10])
    if fd == ld:
        return f"{MONTHS_ABBR[fd.month]} {fd.day}, {fd.year}"
    if fd.year == ld.year:
        return (f"{MONTHS_ABBR[fd.month]} {fd.day} — "
                f"{MONTHS_ABBR[ld.month]} {ld.day}, {fd.year}")
    return (f"{MONTHS_ABBR[fd.month]} {fd.day}, {fd.year} — "
            f"{MONTHS_ABBR[ld.month]} {ld.day}, {ld.year}")


def ordinal(n):
    return str(n) + ("th" if 11 <= n % 100 <= 13 else
                     {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))


def partial_month_note(S):
    """"* August from the 31st · December through the 16th", from the data."""
    months = sorted(S["by_month"])
    if not months:
        return ""
    notes = []
    fm, lm = S["meta"]["first_ts"][:7], S["meta"]["last_ts"][:7]
    if months[0] == fm and S["meta"]["first_ts"][8:10] != "01":
        notes.append(f"{MONTHS[int(fm[5:])]} from the "
                     f"{ordinal(int(S['meta']['first_ts'][8:10]))}")
    if months[-1] == lm:
        last = int(S["meta"]["last_ts"][8:10])
        if last < calendar.monthrange(int(lm[:4]), int(lm[5:]))[1]:
            notes.append(f"{MONTHS[int(lm[5:])]} through the {ordinal(last)}")
    return "* " + " · ".join(notes) if notes else ""


def fallback_card(S, idx, kicker, title, why):
    """Stand-in card when the dataset has no rows for this topic."""
    img, d = new_canvas((22, 22, 28), (8, 8, 12))
    spaced(d, W / 2, 820, kicker, font("SemiBold", 34), W60, 12)
    f = fit(d, title, "ExtraBold", 84, 940)
    d.text((W / 2, 950), title, font=f, fill=WHITE, anchor="mm")
    paragraph(d, W / 2, 1070, why, font("Medium", 36), W60, 860)
    footer(d, idx, N_CARDS)
    return img


def fmt(n):
    return f"{n:,}"


def plural(n, word):
    return f"{fmt(n)} {word}{'' if n == 1 else 's'}"


def ellipsize(draw, text, fnt, max_w):
    if draw.textlength(text, font=fnt) <= max_w:
        return text
    while text and draw.textlength(text + "…", font=fnt) > max_w:
        text = text[:-1]
    return text + "…"


MONTHS = {1: "January", 2: "February", 3: "March", 4: "April", 5: "May",
          6: "June", 7: "July", 8: "August", 9: "September", 10: "October",
          11: "November", 12: "December"}
MONTHS_ABBR = {m: MONTHS[m][:3].upper() for m in MONTHS}
COUNTRY_NAMES = {
    "US": "United States", "DE": "Germany", "FR": "France", "GB": "United Kingdom",
    "NL": "Netherlands", "RU": "Russia", "CN": "China", "IN": "India", "BR": "Brazil",
    "TR": "Türkiye", "PL": "Poland", "UA": "Ukraine", "RO": "Romania", "IT": "Italy",
    "ES": "Spain", "CA": "Canada", "AU": "Australia", "SG": "Singapore", "JP": "Japan",
    "KR": "South Korea", "ID": "Indonesia", "VN": "Vietnam", "TH": "Thailand", "MY": "Malaysia",
    "PH": "Philippines", "IR": "Iran", "IQ": "Iraq", "SA": "Saudi Arabia", "AE": "United Arab Emirates",
    "IL": "Israel", "ZA": "South Africa", "NG": "Nigeria", "EG": "Egypt", "MA": "Morocco",
    "DZ": "Algeria", "TN": "Tunisia", "LY": "Libya", "GH": "Ghana", "KE": "Kenya",
    "MX": "Mexico", "AR": "Argentina", "CL": "Chile", "CO": "Colombia", "PE": "Peru",
    "VE": "Venezuela", "EC": "Ecuador", "UY": "Uruguay", "PY": "Paraguay", "BO": "Bolivia",
    "KZ": "Kazakhstan", "UZ": "Uzbekistan", "AZ": "Azerbaijan", "GE": "Georgia", "AM": "Armenia",
    "BY": "Belarus", "MD": "Moldova", "LT": "Lithuania", "LV": "Latvia", "EE": "Estonia",
    "FI": "Finland", "SE": "Sweden", "NO": "Norway", "DK": "Denmark", "IE": "Ireland",
    "PT": "Portugal", "GR": "Greece", "CZ": "Czechia", "SK": "Slovakia", "HU": "Hungary",
    "BG": "Bulgaria", "RS": "Serbia", "HR": "Croatia", "SI": "Slovenia", "AL": "Albania",
    "MK": "North Macedonia", "BA": "Bosnia & Herz.", "ME": "Montenegro", "XK": "Kosovo",
    "AT": "Austria", "CH": "Switzerland", "BE": "Belgium", "LU": "Luxembourg", "CY": "Cyprus",
    "MT": "Malta", "IS": "Iceland", "PK": "Pakistan", "BD": "Bangladesh", "LK": "Sri Lanka",
    "NP": "Nepal", "MM": "Myanmar", "KH": "Cambodia", "LA": "Laos", "TW": "Taiwan",
    "HK": "Hong Kong", "NZ": "New Zealand", "AD": "Andorra", "JO": "Jordan", "LB": "Lebanon",
    "SY": "Syria", "YE": "Yemen", "OM": "Oman", "QA": "Qatar", "KW": "Kuwait", "BH": "Bahrain",
    "AF": "Afghanistan", "TM": "Turkmenistan", "TJ": "Tajikistan", "KG": "Kyrgyzstan",
    "DO": "Dominican Rep.", "CU": "Cuba", "GT": "Guatemala", "CR": "Costa Rica", "PA": "Panama",
    "HN": "Honduras", "SV": "El Salvador", "NI": "Nicaragua", "JM": "Jamaica", "TT": "Trinidad & Tobago",
    "TZ": "Tanzania", "UG": "Uganda", "ET": "Ethiopia", "SD": "Sudan", "CM": "Cameroon",
    "CD": "DR Congo", "AO": "Angola", "MZ": "Mozambique", "MG": "Madagascar", "MU": "Mauritius",
    "SC": "Seychelles", "ZM": "Zambia", "ZW": "Zimbabwe", "NA": "Namibia", "BW": "Botswana",
    "CI": "Côte d'Ivoire", "SN": "Senegal", "ML": "Mali", "BF": "Burkina Faso", "NE": "Niger",
    "TD": "Chad", "SO": "Somalia", "PG": "Papua New Guinea", "FJ": "Fiji", "KZ ": "Kazakhstan",
    "VA": "Vatican City", "SM": "San Marino", "LI": "Liechtenstein", "MC": "Monaco",
    "GL": "Greenland", "FO": "Faroe Islands", "AX": "Åland Islands", "GI": "Gibraltar",
    "IM": "Isle of Man", "JE": "Jersey", "GG": "Guernsey", "AW": "Aruba", "CW": "Curaçao",
    "BZ": "Belize", "BB": "Barbados", "BS": "Bahamas", "BM": "Bermuda", "KY": "Cayman Islands",
    "VG": "British Virgin Is.", "VI": "US Virgin Is.", "PR": "Puerto Rico", "GP": "Guadeloupe",
    "MQ": "Martinique", "GF": "French Guiana", "PF": "French Polynesia", "NC": "New Caledonia",
    "BN": "Brunei", "MV": "Maldives", "BT": "Bhutan", "MN": "Mongolia", "KP": "North Korea",
    "PS": "Palestine", "TL": "Timor-Leste",
}


def cname(cc):
    return COUNTRY_NAMES.get(cc, cc or "Unknown")


def month_label(ym):
    y, m = ym.split("-")
    return f"{MONTHS[int(m)]} {y}"


# ------------------------------------------------------------------- puns
# per-topic pools; {placeholders} keep every entry true for the data
PUNS = {
    "cover": [
        "port 22: where everybody wants a piece of you — "
        "and the answer was always no.",
        "a year of door-knocking from strangers who never took "
        "“no” for an answer.",
        "the internet's most persistent suitors, documented in perfect UTC.",
        "everyone wanted in. nobody got in. that's the whole story.",
    ],
    "total1": [
        "They knocked {attempts} times. You answered “Permission denied” "
        "every single time.",
        "{attempts} knocks at the door. Your sshd answered every one with "
        "the same word: no.",
        "A year of {attempts} chances, all declined. Your door policy "
        "remains legendary.",
        "{attempts} attempts later, the verdict stands: not today, not ever.",
    ],
    "total2": [
        "{passwords} were thrown at your door. Not one of them was yours.",
        "{passwords}. 0 correct. Your credentials stay your business.",
        "Someone tried {passwords} on your server. Your server tried "
        "none of them on anyone.",
        "{passwords} later, the door is still locked. Respect.",
    ],
    "stalkers": [
        "On repeat all year. The encore they never asked for — "
        "and you never gave.",
        "Your greatest hits, played on loop by strangers who never pressed "
        "repeat.",
        "The chart-topper you never requested: live from someone else's "
        "botnet.",
        "Encore! Encore! …no. Actually: absolutely not.",
    ],
    "abusive1": [
        "This one just doesn't give up. Some call it persistence. "
        "We call it a restraining order.",
        "One network, one hobby: knocking. Let's call it a friendship. "
        "It is not.",
        "If ignoring them were an art form, they'd be the only visitor in "
        "the gallery.",
    ],
    "abusive2": [
        "Their IT department has been notified. (They haven't.)",
        "Somewhere, a sysadmin is explaining why their server is on your "
        "log.",
        "We drafted a strongly-worded letter. It will be mailed never.",
    ],
    "isp_dom": [
        "{isp} alone out-spammed every other ISP on this chart combined.",
        "{isp} out-knocked the whole rest of this chart combined. One "
        "network, half the obsession.",
    ],
    "isp_shared": [
        "Ten networks, one shared hobby: knocking.",
        "These networks have more in common than you'd like: your port 22.",
        "Chart-topping networks, all playing the same song: get in.",
    ],
    "country_sub": [
        "handled entirely by one very tired sshd",
        "replied to, in full, by one unbothered sshd",
        "met with the universal answer: permission denied",
    ],
    "worst_day1": [
        "That's {mult}× your daily average. They didn't drop by — "
        "they mobbed the place.",
        "{mult}× the daily average. This wasn't a visit, it was a siege.",
        "On this day they out-knocked every other day of the year. "
        "The door held.",
    ],
    "worst_day2": [
        "Your fail2ban earned its dinner that day.",
        "Somewhere in the logs, a ban hammer rests.",
        "That day, “connection refused” was the busiest phrase on the "
        "internet.",
    ],
    "worst_month": [
        "{month} was their album era. You kept the whole year on "
        "“Permission Denied” repeat.",
        "If months had singles, {month} would be their biggest hit — and "
        "still your biggest rejection.",
        "{month}: their peak, your proof that the lock works.",
    ],
    "quietest": [
        "Resting? Maybe. Retiring? Never. Even on their slowest day, "
        "the spam keeps shipping.",
        "Even on their quietest day, the knocks came. Consistency is "
        "dedication, I guess.",
        "A slow news day for the botnet. Your sshd noticed anyway.",
    ],
    "peak_hour": [
        "They don't sleep so you don't have to. Membership: unlimited. "
        "Passwords accepted: zero.",
        "Business hours for the uninvited. The office never closes; the "
        "door never opens.",
        "Peak chaos at {hour}:00 — the only hour your sshd was never "
        "surprised.",
    ],
    "usernames": [
        "{user}: the most-requested username of {year}. The hits keep "
        "coming.",
        "Everyone wants to be {user}. Nobody gets to be {user}.",
        "{user} topped the request charts for {year} — courtesy of "
        "strangers, forever.",
        "The name they all wanted in {year}. The answer was always no.",
    ],
    "regular": [
        "{knocks} from this one address. While you lived your life, this "
        "IP treated your server like a 9-to-5.",
        "{days} days, no missed ones, no holidays, no excuses. Pure "
        "dedication — to the wrong door.",
        "This is not a loyalty program. {knocks} say it all: no points, "
        "no perks, only knocking.",
        "Somewhere, this IP has a schedule. Your firewall is the calendar "
        "invite it never got.",
    ],
    "outro": [
        "Stay safe, rotate those keys, and here's to a quiet {next_year}.",
        "That's the wrap. Locks up, keys rotated, here's to {next_year} "
        "being boring.",
        "See you in {next_year} — quietly, if you please.",
    ],
}


def pun(key, **kw):
    return random.choice(PUNS[key]).format(**kw)


# ---------------------------------------------------------------- cards
def card_cover(S, idx):
    img, d = new_canvas((11, 11, 16), (21, 21, 31),
                        glows=[(540, 300, 420, (30, 215, 96), 70),
                               (150, 1650, 380, (240, 55, 165), 55),
                               (950, 1500, 300, (56, 120, 248), 45)])
    t = S["totals"]

    spaced(d, W / 2, 470, "A YEAR IN UNWANTED COMPANY", font("SemiBold", 32), W60, 10)
    f = fit(d, "SSH", "Black", 260, 940)
    d.text((W / 2, 700), "SSH", font=f, fill=WHITE, anchor="mm")
    f = fit(d, "WRAPPED", "Black", 230, 940)
    d.text((W / 2, 900), "WRAPPED", font=f, fill=WHITE, anchor="mm")
    f = fit(d, YEAR, "ExtraBold", 190, 940)
    d.text((W / 2, 1090), YEAR, font=f, fill=(30, 215, 96), anchor="mm")

    d.text((W / 2, 1290), date_range_label(S), font=font("Medium", 40),
           fill=W80, anchor="mm")
    paragraph(d, W / 2, 1350, pun("cover"), font("Medium", 36), W60, 860)

    # equalizer bars (own RNG: fixed decoration, puns stay random per render)
    rng = random.Random(22)
    x = 90
    while x < W - 80:
        hgt = rng.randint(24, 170)
        a = rng.randint(70, 210)
        d.rounded_rectangle([x, 1740 - hgt, x + 14, 1740], radius=7,
                            fill=(30, 215, 96, a))
        x += 30
    footer(d, idx, N_CARDS)
    return img


def card_total(S, idx):
    img, d = new_canvas((30, 215, 96), (7, 96, 48),
                        glows=[(540, 250, 400, (255, 255, 255), 40),
                               (900, 1700, 420, (4, 60, 30), 120)])
    t = S["totals"]
    spaced(d, W / 2, 300, "THE HEADLINE TRACK", font("SemiBold", 34),
           (6, 48, 26), 12)
    f = fit(d, "FAILED LOGIN", "ExtraBold", 96, 940)
    d.text((W / 2, 470), "FAILED LOGIN", font=f, fill=WHITE, anchor="mm")
    f = fit(d, "ATTEMPTS", "ExtraBold", 96, 940)
    d.text((W / 2, 585), "ATTEMPTS", font=f, fill=WHITE, anchor="mm")

    f = fit(d, fmt(t["attempts"]), "Black", 250, 960)
    d.text((W / 2, 830), fmt(t["attempts"]), font=f, fill=WHITE, anchor="mm")

    paragraph(d, W / 2, 1060, pun("total1", attempts=fmt(t["attempts"])),
              font("SemiBold", 46), WHITE, 880)
    paragraph(d, W / 2, 1290,
              pun("total2", passwords=plural(t["password_guesses"], "password")),
              font("Medium", 40), W80, 860)

    # stat chips
    chips = [f"{fmt(t['unique_ips'])} unique hosts",
             f"{t['unique_countries']} countries",
             "0 successes · 100% you"]
    y = 1520
    for c in chips:
        f = font("SemiBold", 36)
        w = d.textlength(c, font=f) + 90
        d.rounded_rectangle([(W - w) / 2, y, (W + w) / 2, y + 84], radius=42,
                            fill=(4, 38, 20))
        d.text((W / 2, y + 42), c, font=f, fill=WHITE, anchor="mm")
        y += 110
    footer(d, idx, N_CARDS)
    return img


def chart_rows(draw, items, y0, row_h, accent):
    for i, (name, count, sub) in enumerate(items):
        y = y0 + i * row_h
        draw.text((80, y + 26), f"{i + 1}", font=font("Black", 64), fill=accent)
        nf = fit(draw, name, "ExtraBold", 54, 620)
        draw.text((170, y), name, font=nf, fill=WHITE)
        cf = font("SemiBold", 36)
        draw.text((W - 80, y + 12), count, font=cf, fill=accent, anchor="ra")
        sf = font("Medium", 30)
        maxw = W - 170 - 90
        if draw.textlength(sub, font=sf) > maxw:
            parts = sub.split("  ·  ")
            if len(parts) > 1:
                sub = parts[0]  # drop the country, keep the ISP
        draw.text((170, y + 76), ellipsize(draw, sub, sf, maxw),
                  font=sf, fill=W60)
        if i < len(items) - 1:
            draw.line([80, y + row_h - 30, W - 80, y + row_h - 30],
                      fill=(58, 66, 84), width=2)


def card_stalkers(S, idx):
    img, d = new_canvas((13, 27, 42), (5, 8, 16),
                        glows=[(900, 350, 400, (99, 102, 241), 70),
                               (150, 1500, 380, (30, 215, 96), 45)])
    spaced(d, W / 2, 250, f"TOP 5 STALKERS OF {YEAR}", font("SemiBold", 34), W60, 12)
    f = fit(d, "Your greatest hits", "ExtraBold", 84, 940)
    d.text((W / 2, 370), "Your greatest hits", font=f, fill=WHITE, anchor="mm")
    d.text((W / 2, 450), "(the unwanted remix)", font=font("Medium", 36),
           fill=W60, anchor="mm")

    items = []
    for ip, cnt, asn, isp, cc in S["top_ips"][:5]:
        sub = isp + (f"  ·  {cname(cc)}" if cc else "")
        items.append((ip, fmt(cnt), sub))
    chart_rows(d, items, 560, 170, (129, 140, 248))

    paragraph(d, W / 2, 1660, pun("stalkers"), font("Medium", 36), W60, 880)
    footer(d, idx, N_CARDS)
    return img


def card_abusive_isp(S, idx):
    if not S["by_isp"]:
        return fallback_card(S, idx, "MOST ABUSIVE ISP", "No geo data",
                             "This deck was extracted without the geo "
                             "database — rerun with it present to fill "
                             "this card in.")
    img, d = new_canvas((232, 64, 42), (61, 8, 8),
                        glows=[(540, 400, 420, (255, 140, 60), 80),
                               (200, 1700, 350, (120, 10, 10), 130)])
    t = S["totals"]
    isp, cnt = S["by_isp"][0][0], S["by_isp"][0][1]
    cc = S["by_isp"][0][2] if len(S["by_isp"][0]) > 2 else ""
    asn = ""
    for ip, c, a, i2, cc2 in S["top_ips"]:
        if i2 == isp:
            asn = a
            break

    spaced(d, W / 2, 270, "MOST ABUSIVE ISP", font("SemiBold", 34),
           (255, 214, 190), 12)
    f = fit(d, isp, "ExtraBold", 100, 920)
    y = paragraph(d, W / 2, 380, isp, f, WHITE, 920, 1.15)

    stat = fmt(cnt) + " attempts"
    if cc:
        stat += f"  ·  {cname(cc)}"
    if asn:
        stat += f"  ·  AS{asn}"
    d.text((W / 2, y + 40), stat, font=font("SemiBold", 42), fill=(255, 224, 178),
           anchor="mm")

    paragraph(d, W / 2, y + 160, pun("abusive1"),
              font("SemiBold", 44), WHITE, 880)
    paragraph(d, W / 2, y + 360, pun("abusive2"),
              font("Medium", 38), W80, 860)

    # runners-up
    ry = 1560
    d.text((W / 2, ry), "RUNNERS-UP IN OBSESSION", font=font("SemiBold", 30),
           fill=W60, anchor="mm")
    ry += 60
    for name, c, _cc in S["by_isp"][1:4]:
        f = font("Medium", 36)
        txt = f"{name} — {fmt(c)}"
        nf = fit(d, txt, "Medium", 36, 900)
        d.text((W / 2, ry), txt, font=nf, fill=W80, anchor="mm")
        ry += 66
    footer(d, idx, N_CARDS)
    return img


def card_top_isps(S, idx):
    if not S["by_isp"]:
        return fallback_card(S, idx, "THE TOP 10 CHART", "No geo data",
                             "This deck was extracted without the geo "
                             "database — rerun with it present to fill "
                             "this card in.")
    img, d = new_canvas((24, 26, 30), (10, 11, 14),
                        glows=[(540, 350, 420, (30, 215, 96), 55),
                               (850, 1600, 350, (30, 130, 90), 55)])
    rows = S["by_isp"][:10]
    top_name, top_cnt = rows[0][0], rows[0][1]
    max_cnt = top_cnt

    spaced(d, W / 2, 240, "THE TOP 10 CHART", font("SemiBold", 34), W60, 12)
    f = fit(d, "Most abusive ISP networks", "ExtraBold", 74, 940)
    d.text((W / 2, 350), "Most abusive ISP networks", font=f, fill=WHITE,
           anchor="mm")
    d.text((W / 2, 430), f"by failed logins at your door, {YEAR}",
           font=font("Medium", 34), fill=W60, anchor="mm")

    y0 = 540
    row_h = 98
    for i, row in enumerate(rows):
        isp, cnt = row[0], row[1]
        y = y0 + i * row_h
        first = i == 0
        bar_col = (30, 215, 96) if first else (95, 105, 115)
        d.text((80, y + 6), f"{i + 1}", font=font("Black", 40),
               fill=(30, 215, 96) if first else W45)
        nf = fit(d, isp, "SemiBold", 36, 600, min_size=20)
        d.text((150, y), isp, font=nf, fill=WHITE)
        cf = font("SemiBold", 30)
        d.text((W - 80, y + 8), fmt(cnt), font=cf,
               fill=(30, 215, 96) if first else W80, anchor="ra")
        bw = max(int((W - 230) * cnt / max_cnt), 8)
        d.rounded_rectangle([150, y + 52, 150 + bw, y + 64], radius=6,
                            fill=bar_col)
        d.rounded_rectangle([150 + bw, y + 52, W - 80, y + 64], radius=6,
                            fill=(52, 58, 66))

    others = S["totals"].get("isp_attempts_total", 0) - top_cnt
    line = (pun("isp_dom", isp=top_name) if top_cnt > others
            else pun("isp_shared"))
    paragraph(d, W / 2, 1580, line, font("SemiBold", 40), WHITE, 880)
    footer(d, idx, N_CARDS)
    return img


def card_countries(S, idx):
    img, d = new_canvas((16, 28, 58), (6, 11, 24),
                        glows=[(850, 400, 400, (56, 189, 248), 60),
                               (200, 1600, 350, (30, 90, 200), 60)])
    t = S["totals"]
    rows = [r for r in S["by_country"] if r[0] and r[0] != "ZZ"][:6]
    if not rows:
        return fallback_card(S, idx, "WHERE THE KNOCKS COME FROM",
                             "No geo data",
                             "This deck was extracted without the geo "
                             "database — rerun with it present to fill "
                             "this card in.")
    title = ("One country. All of it." if t["unique_countries"] <= 1
             else "An international incident")
    spaced(d, W / 2, 250, "WHERE THE KNOCKS COME FROM", font("SemiBold", 34),
           W60, 12)
    f = fit(d, title, "ExtraBold", 78, 940)
    d.text((W / 2, 380), title, font=f, fill=WHITE, anchor="mm")
    d.text((W / 2, 460), pun("country_sub"),
           font=font("Medium", 36), fill=W60, anchor="mm")

    top_name, top_cnt = rows[0]
    max_cnt = rows[0][1]
    y = 580
    for cc, cnt in rows:
        name = cname(cc)
        f = font("ExtraBold", 44)
        d.text((90, y), name, font=f, fill=WHITE)
        cf = font("Medium", 34)
        d.text((W - 90, y + 8), fmt(cnt), font=cf, fill=W80, anchor="ra")
        # bar
        bw = int((W - 180) * cnt / max_cnt)
        d.rounded_rectangle([90, y + 66, 90 + bw, y + 88], radius=11,
                            fill=(56, 189, 248))
        d.rounded_rectangle([90 + bw, y + 66, W - 90, y + 88], radius=11,
                            fill=(43, 56, 86))
        y += 150

    n_ctry = t["unique_countries"]
    d.text((W / 2, y + 40),
           (f"{n_ctry} country in total took a run at you this year."
            if n_ctry == 1 else
            f"{n_ctry} countries in total took a run at you this year."),
           font=font("Medium", 36), fill=W60, anchor="mm")
    footer(d, idx, N_CARDS)
    return img


def card_worst_day(S, idx):
    img, d = new_canvas((18, 6, 8), (5, 2, 3),
                        glows=[(540, 620, 460, (255, 45, 45), 75),
                               (850, 1650, 350, (140, 20, 20), 90)])
    days = S["by_day"]
    worst_d, worst_n = max(days.items(), key=lambda kv: kv[1])
    y, m, dd = worst_d.split("-")
    t = S["totals"]
    avg = t["attempts"] / max(t["days_in_range"], 1)

    spaced(d, W / 2, 300, "WORST DAY OF THE YEAR", font("SemiBold", 34),
           (255, 130, 130), 12)
    f = fit(d, f"{MONTHS_ABBR[int(m)]} {dd}", "Black", 230, 940)
    d.text((W / 2, 560), f"{MONTHS_ABBR[int(m)]} {dd}", font=f, fill=WHITE, anchor="mm")
    d.text((W / 2, 700), y, font=font("ExtraBold", 70), fill=(255, 77, 79), anchor="mm")

    f = fit(d, fmt(worst_n), "Black", 210, 940)
    d.text((W / 2, 950), fmt(worst_n), font=f, fill=(255, 77, 79), anchor="mm")
    d.text((W / 2, 1090), "attempts in a single day", font=font("SemiBold", 44),
           fill=WHITE, anchor="mm")

    mult = worst_n / avg if avg else 0
    paragraph(d, W / 2, 1230,
              pun("worst_day1", mult=f"{mult:.0f}"),
              font("SemiBold", 44), WHITE, 880)
    paragraph(d, W / 2, 1450, pun("worst_day2"),
              font("Medium", 38), W60, 860)
    footer(d, idx, N_CARDS)
    return img


def card_worst_month(S, idx):
    img, d = new_canvas((59, 17, 100), (18, 6, 46),
                        glows=[(250, 400, 400, (240, 55, 165), 65),
                               (850, 1600, 350, (99, 60, 220), 70)])
    months = S["by_month"]
    worst_m, worst_n = max(months.items(), key=lambda kv: kv[1])
    label = month_label(worst_m)

    spaced(d, W / 2, 250, "WORST MONTH", font("SemiBold", 34),
           (255, 170, 220), 12)
    f = fit(d, label.split()[0], "Black", 150, 940)
    d.text((W / 2, 420), label.split()[0], font=f, fill=WHITE, anchor="mm")
    d.text((W / 2, 545), plural(worst_n, "attempt"),
           font=font("ExtraBold", 52), fill=(240, 55, 165), anchor="mm")

    # bar chart of months
    keys = sorted(months.keys())
    max_n = max(months.values())
    x0, x1 = 100, W - 100
    base_y = 1280
    max_h = 430
    n = len(keys)
    slot = (x1 - x0) / n
    bw = min(110, slot * 0.55)
    for i, k in enumerate(keys):
        cx = x0 + slot * i + slot / 2
        h = max(8, int(max_h * months[k] / max_n))
        col = (240, 55, 165) if k == worst_m else (255, 255, 255, 60)
        d.rounded_rectangle([cx - bw / 2, base_y - h, cx + bw / 2, base_y],
                            radius=14, fill=col)
        vf = font("SemiBold", 30)
        d.text((cx, base_y - h - 34), fmt(months[k]), font=vf,
               fill=WHITE if k == worst_m else W60, anchor="mm")
        lf = font("Medium", 32)
        d.text((cx, base_y + 46), MONTHS_ABBR[int(k.split("-")[1])],
               font=lf, fill=W80 if k == worst_m else W45, anchor="mm")
    note = partial_month_note(S)
    if note:
        d.text((W / 2, base_y + 120), note, font=font("Regular", 28),
               fill=W45, anchor="mm")

    sorted_m = sorted(months.items(), key=lambda kv: -kv[1])
    if len(sorted_m) > 1:
        margin = sorted_m[0][1] - sorted_m[1][1]
        runner = month_label(sorted_m[1][0]).split()[0]
        if margin == 0:
            note = (f"Dead tie: {month_label(sorted_m[0][0]).split()[0]} and "
                    f"{runner} on {fmt(sorted_m[0][1])} attempts — a photo finish.")
        elif margin < 0.05 * sorted_m[0][1]:
            note = (f"{runner} lost by just {fmt(margin)} attempts — "
                    f"a photo finish.")
        else:
            note = None
        if note:
            d.text((W / 2, 1452), note, font=font("SemiBold", 32),
                   fill=(255, 170, 220), anchor="mm")

    paragraph(d, W / 2, 1520,
              pun("worst_month", month=label.split()[0]),
              font("SemiBold", 42), WHITE, 880)
    footer(d, idx, N_CARDS)
    return img


def card_quietest(S, idx):
    img, d = new_canvas((6, 40, 43), (2, 14, 15),
                        glows=[(540, 500, 420, (45, 212, 191), 60),
                               (800, 1650, 320, (20, 120, 130), 70)])
    first_d = S["meta"]["first_ts"][:10]
    last_d = S["meta"]["last_ts"][:10]
    days = {k: v for k, v in S["by_day"].items()
            if v > 0 and k != first_d and k != last_d}
    if not days:  # range too short to exclude the endpoints
        days = {k: v for k, v in S["by_day"].items() if v > 0}
    qd, qn = min(days.items(), key=lambda kv: kv[1])
    months = S["by_month"]
    qm, qmn = min(months.items(), key=lambda kv: kv[1])
    y, m, dd = qd.split("-")
    t = S["totals"]

    spaced(d, W / 2, 300, "THE QUIETEST DAY", font("SemiBold", 34),
           (150, 240, 225), 12)
    f = fit(d, f"{MONTHS_ABBR[int(m)]} {dd}", "Black", 210, 940)
    d.text((W / 2, 540), f"{MONTHS_ABBR[int(m)]} {dd}", font=f, fill=WHITE, anchor="mm")
    d.text((W / 2, 670), y, font=font("ExtraBold", 60), fill=(45, 212, 191), anchor="mm")
    d.text((W / 2, 830), f"still managed {plural(qn, 'attempt')}",
           font=font("ExtraBold", 52), fill=WHITE, anchor="mm")

    paragraph(d, W / 2, 1000, pun("quietest"),
              font("SemiBold", 44), WHITE, 880)
    if t["zero_days"] == 0:
        sub = (f"Quietest month: {month_label(qm)} ({fmt(qmn)} attempts). "
               f"Zero days off all year — a {t['streak_days']}-day unbroken "
               f"streak of showing up uninvited.")
    else:
        sub = (f"Quietest month: {month_label(qm)} ({fmt(qmn)} attempts). "
               f"Zero-attack days: {t['zero_days']} — the loudest silence of all.")
    paragraph(d, W / 2, 1230, sub, font("Medium", 38), W80, 860)
    footer(d, idx, N_CARDS)
    return img


def card_peak_hour(S, idx):
    img, d = new_canvas((11, 11, 31), (26, 16, 53),
                        glows=[(540, 350, 420, (139, 92, 246), 70),
                               (200, 1650, 330, (60, 40, 160), 80)])
    rng = random.Random(22)   # own RNG: fixed stars, puns stay random
    for _ in range(90):  # stars
        x, y = rng.randint(20, W - 20), rng.randint(20, 900)
        a = rng.randint(40, 150)
        r = rng.choice([1, 1, 2])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, a))

    hours = {int(k): v for k, v in S["by_hour"].items()}
    peak_h, peak_n = max(hours.items(), key=lambda kv: kv[1])

    spaced(d, W / 2, 280, f"THE {peak_h:02d}:00 CLUB", font("SemiBold", 34),
           (200, 180, 255), 12)
    f = fit(d, f"{peak_h:02d}:00", "Black", 230, 940)
    d.text((W / 2, 480), f"{peak_h:02d}:00", font=f, fill=WHITE, anchor="mm")
    d.text((W / 2, 630), f"peak chaos — {fmt(peak_n)} attempts",
           font=font("ExtraBold", 48), fill=(167, 139, 250), anchor="mm")

    # 24h histogram
    x0, x1 = 70, W - 70
    base_y = 1280
    max_h = 380
    n = 24
    slot = (x1 - x0) / n
    bw = slot * 0.62
    max_n = max(hours.values())
    for h in range(24):
        cx = x0 + slot * h + slot / 2
        v = hours.get(h, 0)
        hh = max(6, int(max_h * v / max_n)) if max_n else 6
        col = (30, 215, 96) if h == peak_h else (139, 92, 246, 150)
        d.rounded_rectangle([cx - bw / 2, base_y - hh, cx + bw / 2, base_y],
                            radius=8, fill=col)
        if h % 3 == 0:
            d.text((cx, base_y + 44), f"{h:02d}", font=font("Medium", 28),
                   fill=W45, anchor="mm")

    paragraph(d, W / 2, 1420, pun("peak_hour", hour=f"{peak_h:02d}"),
              font("SemiBold", 42), WHITE, 880)
    footer(d, idx, N_CARDS)
    return img


def card_usernames(S, idx):
    if not S["by_user"]:
        return fallback_card(S, idx, "MOST REQUESTED USERNAME",
                             "No usernames",
                             "The log never named a user — nobody to rank.")
    img, d = new_canvas((255, 128, 8), (74, 29, 0),
                        glows=[(540, 350, 420, (255, 200, 80), 70),
                               (850, 1650, 350, (150, 60, 0), 110)])
    users = S["by_user"]
    top_u, top_n = users[0]

    spaced(d, W / 2, 250, "MOST REQUESTED USERNAME", font("SemiBold", 34),
           (255, 226, 180), 12)
    f = fit(d, top_u, "Black", 240, 940)
    d.text((W / 2, 470), top_u, font=f, fill=WHITE, anchor="mm")
    d.text((W / 2, 620), f"{plural(top_n, 'attempt')} to be it. It was never gonna happen.",
           font=font("SemiBold", 38), fill=(255, 232, 200), anchor="mm")

    items = []
    for u, c in users[1:6]:
        items.append((u, plural(c, "attempt")))
    # custom row style for dark-on-orange
    y0 = 760
    for i, (name, sub) in enumerate(items):
        y = y0 + i * 140
        disp = name
        d.text((120, y + 18), f"{i + 2}", font=font("Black", 56),
               fill=(90, 35, 0))
        nf = fit(d, disp, "ExtraBold", 52, 560)
        d.text((210, y), disp, font=nf, fill=WHITE)
        d.text((210, y + 68), sub, font=font("Medium", 32), fill=(255, 235, 210))
        if i < len(items) - 1:
            d.line([120, y + 112, W - 120, y + 112], fill=(255, 214, 170), width=2)

    paragraph(d, W / 2, 1570,
              pun("usernames", user=top_u, year=YEAR),
              font("SemiBold", 40), WHITE, 880)
    footer(d, idx, N_CARDS)
    return img


def card_regular(S, idx):
    if not S.get("most_persistent"):
        return fallback_card(S, idx, "THE ONE WHO NEVER MISSED A DAY",
                             "No streaks",
                             "Nobody attacked twice in a row — no regulars "
                             "to honour here.")
    img, d = new_canvas((48, 34, 6), (14, 10, 2),
                        glows=[(540, 350, 420, (250, 204, 21), 50),
                               (200, 1650, 380, (120, 84, 10), 90)])
    ip, days, cnt, fd, ld, asn, isp, cc = S["most_persistent"][0]

    spaced(d, W / 2, 260, "THE ONE WHO NEVER MISSED A DAY",
           font("SemiBold", 34), (255, 224, 130), 12)
    f = fit(d, "Loyalty program?", "ExtraBold", 96, 940)
    d.text((W / 2, 380), "Loyalty program?", font=f, fill=WHITE, anchor="mm")

    f = fit(d, fmt(days), "Black", 260, 940)
    d.text((W / 2, 700), fmt(days), font=f, fill=(250, 204, 21), anchor="mm")
    d.text((W / 2, 880), "days in a row — no days off",
           font=font("ExtraBold", 46), fill=WHITE, anchor="mm")

    f = fit(d, ip, "Black", 120, 940)
    d.text((W / 2, 1060), ip, font=f, fill=WHITE, anchor="mm")
    rng = (f"{MONTHS_ABBR[int(fd[5:7])]} {int(fd[8:])} → "
           f"{MONTHS_ABBR[int(ld[5:7])]} {int(ld[8:])}")
    d.text((W / 2, 1180), rng, font=font("SemiBold", 40),
           fill=(255, 224, 178), anchor="mm")
    geo = "  ·  ".join(x for x in (isp, cname(cc) if cc else "",
                                   f"AS{asn}" if asn else "") if x)
    if geo:
        d.text((W / 2, 1250), geo, font=font("Medium", 34), fill=W60,
               anchor="mm")

    paragraph(d, W / 2, 1340,
              pun("regular", days=days, knocks=plural(cnt, "knock")),
              font("SemiBold", 42), WHITE, 880)

    ry = 1560
    d.text((W / 2, ry), "RUNNERS-UP IN OBSESSION", font=font("SemiBold", 30),
           fill=W60, anchor="mm")
    ry += 60
    for row in S["most_persistent"][1:3]:
        txt = f"{row[0]} — {row[1]} days, {fmt(row[2])} knocks"
        nf = fit(d, txt, "Medium", 36, 900)
        d.text((W / 2, ry), txt, font=nf, fill=W80, anchor="mm")
        ry += 66
    footer(d, idx, N_CARDS)
    return img


def card_outro(S, idx):
    img, d = new_canvas((10, 10, 12), (16, 16, 24),
                        glows=[(540, 700, 480, (30, 215, 96), 60),
                               (200, 1700, 350, (240, 55, 165), 40)])
    t = S["totals"]
    spaced(d, W / 2, 260, "PERMISSION DENIED: THE GREATEST HITS",
           font("SemiBold", 32), W60, 10)

    chips = [
        (fmt(t["attempts"]), "login attempts"),
        (fmt(t["password_guesses"]), "passwords guessed"),
        (f"{t['unique_ips']:,}", "unique hosts"),
        (f"{t['unique_countries']}", "countries"),
        (fmt(t["unique_isps"]), "ISP networks"),
        (f"{t['streak_days']}", "day siege, no gaps"),
    ]
    cw, ch, gap = 440, 190, 40
    x0 = (W - (cw * 2 + gap)) / 2
    y0 = 400
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for i, (big, small) in enumerate(chips):
        cx = x0 + (i % 2) * (cw + gap)
        cy = y0 + (i // 2) * (ch + gap)
        od.rounded_rectangle([cx, cy, cx + cw, cy + ch], radius=28,
                             fill=(255, 255, 255, 18),
                             outline=(30, 215, 96, 150), width=2)
    img = Image.alpha_composite(img, ov)
    d = ImageDraw.Draw(img)
    for i, (big, small) in enumerate(chips):
        cx = x0 + (i % 2) * (cw + gap)
        cy = y0 + (i // 2) * (ch + gap)
        bf = fit(d, big, "ExtraBold", 72, cw - 60)
        d.text((cx + cw / 2, cy + ch / 2 - 26), big, font=bf, fill=WHITE, anchor="mm")
        d.text((cx + cw / 2, cy + ch / 2 + 48), small, font=font("Medium", 30),
               fill=W60, anchor="mm")

    f = fit(d, "0 SUCCESSES.", "Black", 120, 940)
    d.text((W / 2, 1290), "0 SUCCESSES.", font=f, fill=(30, 215, 96), anchor="mm")
    f = fit(d, "100% YOU.", "Black", 120, 940)
    d.text((W / 2, 1430), "100% YOU.", font=f, fill=WHITE, anchor="mm")

    paragraph(d, W / 2, 1560,
              pun("outro", next_year=int(YEAR) + 1),
              font("SemiBold", 40), W80, 880)
    d.text((W / 2, 1700), "Geo data: DB-IP Lite (CC BY 4.0) · powered by fail2ban & spite",
           font=font("Regular", 28), fill=W45, anchor="mm")
    footer(d, idx, N_CARDS)
    return img


# ---------------------------------------------------------------- main
def main():
    global N_CARDS, YEAR
    ap = argparse.ArgumentParser(description="Render SSH Wrapped story cards.")
    ap.add_argument("--stats", default=STATS_PATH,
                    help="stats.json to render from")
    ap.add_argument("--out", default=OUT_DIR, help="output directory")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    with open(args.stats) as f:
        S = json.load(f)
    YEAR = S["meta"]["first_ts"][:4]

    builders = [
        ("01-cover.png", card_cover),
        ("02-total-attempts.png", card_total),
        ("03-top-stalkers.png", card_stalkers),
        ("04-abusive-isp.png", card_abusive_isp),
        ("05-top-isps.png", card_top_isps),
        ("06-countries.png", card_countries),
        ("07-worst-day.png", card_worst_day),
        ("08-worst-month.png", card_worst_month),
        ("09-quietest.png", card_quietest),
        ("10-peak-hour.png", card_peak_hour),
        ("11-usernames.png", card_usernames),
        ("12-the-regular.png", card_regular),
        ("13-outro.png", card_outro),
    ]
    N_CARDS = len(builders)
    thumbs = []
    for i, (name, fn) in enumerate(builders, 1):
        img = fn(S, i).convert("RGB")
        path = os.path.join(args.out, name)
        img.save(path)
        print("wrote", path)
        thumbs.append(img.resize((270, 480)))

    # contact sheet for quick preview
    cols = 4
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 270 + (cols + 1) * 10,
                              rows * 480 + (rows + 1) * 10), (24, 24, 28))
    for i, th in enumerate(thumbs):
        x = 10 + (i % cols) * (270 + 10)
        y = 10 + (i // cols) * (480 + 10)
        sheet.paste(th, (x, y))
    sheet.save(os.path.join(args.out, "00-preview-sheet.png"))
    print("wrote contact sheet")


if __name__ == "__main__":
    main()
