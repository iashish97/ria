"""Shared impact register: single blackboard every agent reads from and writes to."""
import json, uuid, pathlib, datetime as dt
RUNS = pathlib.Path(__file__).resolve().parent.parent / "data" / "runs"

class Register:
    def __init__(self, title="Untitled circular"):
        self.id = uuid.uuid4().hex[:10]
        self.title = title
        self.created = dt.datetime.now().isoformat(timespec="seconds")
        self.mode = ""
        self.issue_date = None
        self.obligations, self.candidates, self.events = [], [], []
        self.entries = {}          # (policy_id, obligation_id) -> row
        self.summary = {}

    def log(self, agent, msg, status="ok"):
        self.events.append({"t": dt.datetime.now().strftime("%H:%M:%S.%f")[:-3], "agent": agent, "msg": msg, "status": status})

    def upsert(self, policy_id, obligation_id, **fields):
        row = self.entries.setdefault((policy_id, obligation_id), {"policy_id": policy_id, "obligation_id": obligation_id})
        row.update(fields)
        return row

    def rows(self):
        return list(self.entries.values())

    def to_dict(self):
        return {"id": self.id, "title": self.title, "created": self.created, "mode": self.mode,
                "issue_date": self.issue_date, "obligations": self.obligations, "candidates": self.candidates,
                "entries": self.rows(), "events": self.events, "summary": self.summary}

    def save(self):
        RUNS.mkdir(parents=True, exist_ok=True)
        (RUNS / f"{self.id}.json").write_text(json.dumps(self.to_dict(), indent=1), encoding="utf-8")

def load_run(run_id):
    p = RUNS / f"{''.join(ch for ch in run_id if ch.isalnum())}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

def save_run_dict(d):
    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / f"{''.join(ch for ch in d['id'] if ch.isalnum())}.json").write_text(json.dumps(d, indent=1), encoding="utf-8")
