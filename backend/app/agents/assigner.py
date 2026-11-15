"""Task Assigner Agent: assigns an owner and deadline using a roster tool."""
import json, pathlib, datetime as dt
from ..util import parse_iso
ROSTER = pathlib.Path(__file__).resolve().parent.parent.parent / "data" / "roster.json"

class RosterTool:
    """Tool exposed to the Task Assigner: looks up policy owners, balances load."""
    def __init__(self):
        self.people = json.loads(ROSTER.read_text(encoding="utf-8"))
        self.load = {p["name"]: 0 for p in self.people}
    def find_owner(self, policy_id):
        pool = [p for p in self.people if policy_id in p["policies"]] or [p for p in self.people if p.get("default")] or self.people
        best = min(pool, key=lambda p: self.load[p["name"]])
        self.load[best["name"]] += 1
        return best

class AssignerAgent:
    name = "Task Assigner"
    BUFFER_DAYS = 14   # internal deadline = regulatory deadline minus buffer for review/sign-off
    DEFAULT_DAYS = 30

    def __init__(self): self.tool = RosterTool()

    async def run(self, reg, pid):
        issue = parse_iso(reg.issue_date) or dt.date.today()
        owner = self.tool.find_owner(pid)
        rows = [r for r in reg.rows() if r["policy_id"] == pid]
        for r in rows:
            due = parse_iso(r.get("due"))
            if due:
                internal = max(due - dt.timedelta(days=self.BUFFER_DAYS), issue + dt.timedelta(days=3))
                internal = min(internal, due)
            else:
                internal = issue + dt.timedelta(days=self.DEFAULT_DAYS)
            reg.upsert(pid, r["obligation_id"], owner=owner["name"], owner_role=owner["role"], owner_email=owner["email"],
                       deadline=internal.isoformat(), regulatory_due=due.isoformat() if due else "")
        reg.log(self.name, f"{pid}: assigned to {owner['name']} ({owner['role']})")
        return owner
