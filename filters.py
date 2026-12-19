#!/usr/bin/env python3
"""Filter words for sshw.py — plain lists, edit freely.

See README "Tuning what counts as an attack" for what each setting does.
"""

# ordered (substring, event) rules; first match wins; unmatched = "other"
EVENT_RULES = [
    ("FAILED LOGIN", "console"),
    ("Failed password", "failed_password"),
    ("authentication failure", "pam"),
    ("Authentication failure", "pam"),
    ("Connection closed by invalid user", "conn_closed"),
    ("Connection reset by invalid user", "conn_reset"),
    ("Disconnected from", "disconnected"),
    ("maximum authentication attempts", "max_auth"),
    ("Invalid user", "invalid_user"),
]

# words that look like usernames but aren't
USER_NOISE = ("invalid", "authenticating", "unknown", "from")

# IP-field values meaning "couldn't tell"
IP_PLACEHOLDERS = ("", "unknown")

# events skipped everywhere
NON_ATTEMPT_EVENTS = ("console",)

# events skipped only in raw-log mode (successes, session bookkeeping)
INFORMATIONAL_EVENTS = ("other",)

# events counted as a password guess in attempts.csv
GUESS_EVENTS = ("failed_password",)
