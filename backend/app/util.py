"""Date parsing helpers shared by agents."""
import re, datetime as dt
_M = "january february march april may june july august september october november december".split()
MONTHS = {m: i + 1 for i, m in enumerate(_M)}
MONTHS.update({m[:3]: i + 1 for i, m in enumerate(_M)})
P_DMY = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})\b")
P_MDY = re.compile(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b")
P_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
P_SL = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")

def _mk(y, m, d):
    try:
        return dt.date(int(y), int(m), int(d))
    except ValueError:
        return None

def find_dates(text):
    """Return [(position, date)] sorted by position."""
    out = []
    for m in P_DMY.finditer(text):
        mo = MONTHS.get(m.group(2).lower())
        d = mo and _mk(m.group(3), mo, m.group(1))
        if d: out.append((m.start(), d))
    for m in P_MDY.finditer(text):
        mo = MONTHS.get(m.group(1).lower())
        d = mo and _mk(m.group(3), mo, m.group(2))
        if d: out.append((m.start(), d))
    for m in P_ISO.finditer(text):
        d = _mk(*m.groups())
        if d: out.append((m.start(), d))
    for m in P_SL.finditer(text):
        d = _mk(m.group(3), m.group(2), m.group(1))
        if d: out.append((m.start(), d))
    return sorted(out)

def parse_iso(s):
    try:
        return dt.date.fromisoformat(s) if s else None
    except (ValueError, TypeError):
        return None
