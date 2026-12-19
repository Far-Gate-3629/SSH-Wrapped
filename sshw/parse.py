"""Log parsing: line formats, regexes, event classification.

Filter words come from filters.py at the repo root — edit that, not here.
"""
import re

from filters import (EVENT_RULES, USER_NOISE, IP_PLACEHOLDERS,
                     NON_ATTEMPT_EVENTS, INFORMATIONAL_EVENTS, GUESS_EVENTS)

# fail2ban-style block format
SEP = b"----------------------------------------"
P_T = b"Time: "
P_IP = b"IP: "
P_U = b"Attempted user: "
P_F = b"Full log: "

# raw sshd/auth.log line timestamps (block-format logs carry their own "Time:")
TS_ISO_RE = re.compile(rb"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})")
TS_SYSLOG_RE = re.compile(rb"^([A-Z][a-z]{2}) +(\d{1,2}) (\d{2}:\d{2}:\d{2})")
MONTH_NUM = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
     "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}

PID_RE = re.compile(rb"sshd(?:-session)?\[(\d+)\]")
IPV4_RE = re.compile(rb"(?:\d{1,3}\.){3}\d{1,3}")
FROM_RE = re.compile(rb"from ((?:\d{1,3}\.){3}\d{1,3})")
RHOST_RE = re.compile(rb"rhost=((?:\d{1,3}\.){3}\d{1,3})")
IUSER_RE = re.compile(rb"invalid user (\S+)")
FOR_RE = re.compile(rb"for (?:invalid user )?(\S+) from")
USEREQ_RE = re.compile(rb"user=(\S+)")

_EVENT_RULES_B = [(p.encode(), ev) for p, ev in EVENT_RULES]
_IP_PLACEHOLDERS_B = frozenset(p.encode() for p in IP_PLACEHOLDERS)


def detect_mode(path):
    """fail2ban block extract, or plain sshd/auth log lines?"""
    with open(path, "rb") as fh:
        for i, line in enumerate(fh):
            if i > 500:
                break
            if line.startswith(P_T) or line.startswith(P_IP) or \
                    line.startswith(P_F):
                return "blocks"
    return "raw"


def recover_ip(full):
    m = FROM_RE.search(full) or RHOST_RE.search(full)
    if m:
        return m.group(1).decode()
    m = IPV4_RE.search(full)
    return m.group(0).decode() if m else ""


def recover_user(full):
    for rx in (IUSER_RE, FOR_RE, USEREQ_RE):
        m = rx.search(full)
        if m:
            u = m.group(1).decode()
            if u not in USER_NOISE:
                return u
    return ""


def classify(full):
    """Event kind of one sshd log line/block (rules from filters.py)."""
    for pat, ev in _EVENT_RULES_B:
        if pat in full:
            return ev
    return "other"
