"""Policy Retrieval Agent: RAG over internal policies; selects the fan-out branches."""
class RetrievalAgent:
    name = "Policy Retrieval"
    def __init__(self, store, top_k=4, min_score=0.06):
        self.store, self.k, self.min = store, top_k, min_score

    async def run(self, reg, obligations):
        cands = {}
        for ob in obligations:
            for h in self.store.search(ob["text"], k=self.k):
                if h["score"] >= self.min:
                    c = cands.setdefault(h["policy_id"], {"policy_id": h["policy_id"], "title": h["title"], "best": 0, "hits": 0})
                    c["best"] = max(c["best"], h["score"]); c["hits"] += 1
        reg.candidates = sorted(cands.values(), key=lambda c: -c["best"])
        reg.log(self.name, f"RAG shortlisted {len(cands)} of {len(self.store.policies)} policies -> fan-out branches: " + ", ".join(cands) if cands else "No candidate policies found", "ok" if cands else "warn")
        return [c["policy_id"] for c in reg.candidates]
