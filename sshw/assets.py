"""Montserrat font download (SIL OFL 1.1) into wrapped/fonts/."""
import os
import sys

from .util import FONT_DIR, _download

FONT_URL = ("https://raw.githubusercontent.com/JulietaUla/Montserrat/master/"
            "fonts/ttf/Montserrat-{weight}.ttf")
FONT_WEIGHTS = ("Regular", "Medium", "SemiBold", "Bold", "ExtraBold", "Black")


def fetch_fonts():
    """Montserrat TTFs into wrapped/fonts/. True if all present afterwards."""
    os.makedirs(FONT_DIR, exist_ok=True)
    ok = True
    for w in FONT_WEIGHTS:
        dest = os.path.join(FONT_DIR, f"Montserrat-{w}.ttf")
        if os.path.exists(dest):
            continue
        try:
            print(f"downloading Montserrat-{w}.ttf...", file=sys.stderr)
            _download(FONT_URL.format(weight=w), dest)
        except OSError as e:
            print(f"  font {w}: {e}", file=sys.stderr)
            ok = False
    return ok
