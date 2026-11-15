"""Compliance Manager Agent: fan-in, compiles the register, exports the audit log."""
import csv, io, json, hashlib, datetime as dt
from ..util import parse_iso

COLUMNS = ["Ref No", "Run ID", "Circular", "Obligation ID", "Obligation", "Affected Policy ID", "Affected Policy", "Section",
           "Required Change", "Owner", "Owner Role", "Owner Email", "Internal Deadline", "Regulatory Due Date",
           "Conflict Flag", "Conflict Detail", "Confidence", "Verified", "Status", "Generated At"]

class ManagerAgent:
    name = "Compliance Manager"

    async def run(self, reg):
        rows = sorted(reg.rows(), key=lambda r: (r.get("deadline") or "9999", r["policy_id"], r["obligation_id"]))
        by_pol = {}
        for r in rows: by_pol.setdefault(r["policy_id"], []).append(r)
        reg.entries = {(r["policy_id"], r["obligation_id"]): r for r in rows}
        reg.summary = {
            "obligations": len(reg.obligations), "affected_policies": sorted(by_pol), "affected_count": len(by_pol),
            "rows": len(rows), "conflicts": sum(1 for r in rows if r.get("conflict")),
            "policies": [{"policy_id": p, "title": v[0]["policy_title"], "owner": v[0].get("owner"), "owner_email": v[0].get("owner_email"),
                          "deadline": min((x.get("deadline") or "9999") for x in v), "changes": len(v),
                          "conflict": any(x.get("conflict") for x in v)} for p, v in by_pol.items()]}
        mapped = {r["obligation_id"] for r in rows}
        reg.summary["gaps"] = [o for o in reg.obligations if o["id"] not in mapped]   # obligations no policy covers -> new policy needed
        issue = parse_iso(reg.issue_date)
        for p in reg.summary["policies"]:
            d = parse_iso(p["deadline"] if p["deadline"] != "9999" else None)
            days = (d - issue).days if d and issue else 90
            pts = p["changes"] * 10 + (30 if p["conflict"] else 0) + (30 if days <= 60 else 15 if days <= 120 else 0)
            p["risk_score"], p["risk"] = pts, ("High" if pts >= 60 else "Medium" if pts >= 35 else "Low")
        if reg.summary["gaps"]: reg.log(self.name, f"{len(reg.summary['gaps'])} obligation(s) match NO policy - possible policy gap", "warn")
        reg.log(self.name, f"Fan-in complete: {len(by_pol)} affected policies, {len(rows)} register rows, {reg.summary['conflicts']} conflicts")
        reg.save()
        return reg.summary

def export_rows(run):
    now = dt.datetime.now().isoformat(timespec="seconds")
    out = []
    for i, r in enumerate(sorted([x for x in run["entries"] if x.get("review") != "rejected"], key=lambda r: (r.get("deadline") or "", r["policy_id"])), 1):
        out.append([f"{run['id'].upper()}-{i:03d}", run["id"], run["title"], r["obligation_id"], r["obligation"], r["policy_id"], r.get("policy_title", ""),
                    r.get("section", ""), r.get("required_change", ""), r.get("owner", ""), r.get("owner_role", ""), r.get("owner_email", ""),
                    r.get("deadline", ""), r.get("regulatory_due", ""), "YES" if r.get("conflict") else "NO", r.get("conflict_detail", ""),
                    r.get("confidence", ""), "YES" if r.get("verified") else "NO",
                    {"approved": "Approved", "rejected": "Rejected"}.get(r.get("review"), "Open"), now])
    return out

def export_csv(run):
    b = io.StringIO(); w = csv.writer(b, quoting=csv.QUOTE_ALL)
    w.writerow(COLUMNS); w.writerows(export_rows(run))
    return b.getvalue()

def _chain(events):
    """Tamper-evident trace: each event embeds sha256(previous_hash + event). Editing any entry breaks every later hash."""
    prev, out = "GENESIS", []
    for e in events:
        prev = hashlib.sha256((prev + json.dumps(e, sort_keys=True)).encode()).hexdigest()
        out.append({**e, "hash": prev})
    return out

def export_audit_json(run):
    rows = [dict(zip(COLUMNS, r)) for r in export_rows(run)]
    body = {"template": "COMPLIANCE-IMPACT-REGISTER v1", "run_id": run["id"], "circular": run["title"], "mode": run.get("mode"), "rows": rows,
            "agent_trace": _chain(run["events"]), "policy_gaps": run["summary"].get("gaps", [])}
    body["sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return json.dumps(body, indent=2)
