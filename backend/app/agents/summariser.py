"""Circular Summariser Agent: extracts obligations and dates."""
import re, datetime as dt
from ..llm import llm
from ..util import find_dates, parse_iso

OBL = re.compile(r"\b(shall|must|required to|are required|is required|should|mandatory|directed to|need to|obliged|no later than)\b", re.I)
REL = re.compile(r"within\s+(\d+)\s+(days?|weeks?|months?)\s+(?:of|from)\s+(?:the\s+)?(?:date\s+of\s+)?(?:this\s+circular|issue|issuance|publication)", re.I)
GLOBAL = re.compile(r"(effective|come into force|comply by|compliance (?:date|deadline)|implement(?:ed)? by|no later than)", re.I)

def _add(d, n, unit):
    unit = unit.lower().rstrip("s")
    return d + dt.timedelta(days=n * {"day": 1, "week": 7, "month": 30}[unit])

class SummariserAgent:
    name = "Circular Summariser"

    async def run(self, reg, text):
        data = await llm.json(
            "You are a regulatory analyst. Extract every compliance obligation from the circular. "
            'Return {"issue_date":"YYYY-MM-DD or null","obligations":[{"text":"one self-contained sentence","due":"YYYY-MM-DD or null"}]}. '
            "Resolve relative deadlines against the issue date.", text[:12000])
        obs, issue = [], None
        if isinstance(data, dict) and data.get("obligations"):
            issue = parse_iso(data.get("issue_date"))
            for i, o in enumerate(data["obligations"], 1):
                if isinstance(o, dict) and o.get("text"):
                    obs.append({"id": f"O{i}", "text": str(o["text"]).strip(), "due": (parse_iso(o.get("due")) or None) and parse_iso(o["due"]).isoformat()})
            reg.log(self.name, f"LLM extracted {len(obs)} obligations")
        if not obs:
            obs, issue = self._offline(text)
            reg.log(self.name, f"Rule-based extraction found {len(obs)} obligations", "ok" if obs else "warn")
        reg.issue_date = issue.isoformat() if issue else None
        reg.obligations = obs
        return obs

    def _offline(self, text):
        dates = find_dates(text)
        issue = dates[0][1] if dates else None
        glob = None
        for s in re.split(r"(?<=[.;])\s+|\n+", text):
            if GLOBAL.search(s):
                d = find_dates(s)
                if d: glob = d[-1][1]; break
        obs = []
        for s in re.split(r"(?<=[.;])\s+|\n+", text):
            s = re.sub(r"^[\s\-\*\d\.\)]+", "", s).strip()
            if len(s) < 30 or not OBL.search(s): continue
            due = None
            d = find_dates(s)
            if d and not (issue and d[0][1] == issue and not GLOBAL.search(s)): due = d[-1][1]
            m = REL.search(s)
            if not due and m and issue: due = _add(issue, int(m.group(1)), m.group(2))
            obs.append({"id": f"O{len(obs)+1}", "text": s, "due": (due or glob).isoformat() if (due or glob) else None})
        return obs, issue
