"""Verifier Agent (self-critique): a sceptical second pass that rejects unjustified mappings before they reach the register."""
from ..llm import llm

class VerifierAgent:
    name = "Verifier"

    async def run(self, reg, pid):
        rows = [r for r in reg.rows() if r["policy_id"] == pid]
        prompt = "\n\n".join(f"{r['obligation_id']}\nOBLIGATION: {r['obligation']}\nPOLICY EXCERPT: {' | '.join(r.get('evidence', []))[:1200]}\nPROPOSED CHANGE: {r['required_change']}" for r in rows)
        d = await llm.json("You are a sceptical compliance auditor. For each proposed policy change decide whether the obligation genuinely requires it, "
                           'given the policy excerpt. Return {"checks":[{"obligation_id":"O1","valid":true,"reason":"short reason"}]}.', prompt)
        try: res = {c["obligation_id"]: (bool(c["valid"]), str(c.get("reason", ""))) for c in d["checks"]}
        except Exception: res = {}
        dropped = 0
        for r in rows:
            ok, why = res.get(r["obligation_id"], (r.get("confidence", 0) >= 0.5, "rule-based: retrieval confidence check"))
            if ok: reg.upsert(pid, r["obligation_id"], verified=True, verify_note=why)
            else: reg.entries.pop((pid, r["obligation_id"]), None); dropped += 1
        reg.log(self.name, f"{pid}: verified {len(rows) - dropped}, rejected {dropped} weak mapping(s)", "warn" if dropped else "ok")
        return len(rows) - dropped
