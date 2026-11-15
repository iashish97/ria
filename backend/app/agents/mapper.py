"""Impact Mapper Agent: maps each obligation to a policy section and states the required change."""
import os
from ..llm import llm

class MapperAgent:
    name = "Impact Mapper"
    def __init__(self, store):
        self.store = store
        self.t = float(os.getenv("MAP_THRESHOLD", "0.35"))

    async def run(self, reg, pid, obligations):
        pol = self.store.policies[pid]
        ctx = {ob["id"]: self.store.search(ob["text"], k=2, policy_id=pid) for ob in obligations}
        res = await self._llm(pol, obligations, ctx)
        if res is None: res = self._offline(obligations, ctx)
        n = 0
        for ob in obligations:
            r = res.get(ob["id"])
            if r and r["affected"]:
                n += 1
                reg.upsert(pid, ob["id"], policy_title=pol["title"], obligation=ob["text"], section=r["section"],
                           required_change=r["change"], confidence=r["confidence"], due=ob["due"],
                           evidence=[h["text"] for h in ctx[ob["id"]]])
        reg.log(self.name, f"{pid}: {n} obligation(s) affect this policy", "ok" if n else "info")
        return n

    async def _llm(self, pol, obs, ctx):
        prompt = f"POLICY {pol['title']}:\n{pol['text'][:6000]}\n\nOBLIGATIONS:\n" + "\n".join(f"{o['id']}: {o['text']}" for o in obs)
        d = await llm.json("You map new regulatory obligations to an internal policy. For each obligation decide if the policy must be "
                           'changed. Return {"mappings":[{"obligation_id":"O1","affected":true,"section":"section heading","change":"specific edit required","confidence":0.0-1.0}]}. '
                           "Only mark affected if the policy genuinely needs amendment or a new clause.", prompt)
        try:
            out = {m["obligation_id"]: {"affected": bool(m["affected"]), "section": str(m.get("section", "General")),
                   "change": str(m.get("change", "")), "confidence": float(m.get("confidence", .7))} for m in d["mappings"]}
            return out if out else None
        except Exception:
            return None

    def _offline(self, obs, ctx):
        out = {}
        for ob in obs:
            h = ctx[ob["id"]]
            top = h[0] if h else None
            ok = bool(top and top["score"] >= self.t)
            out[ob["id"]] = {"affected": ok, "section": top["section"] if top else "", "confidence": round(min(top["score"] * 2.5, .95), 2) if top else 0,
                             "change": f"Amend section '{top['section']}' to incorporate: {ob['text'][:220]}" if ok else ""}
        return out
