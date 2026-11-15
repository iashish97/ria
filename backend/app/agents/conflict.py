"""Conflict Checker Agent (group-of-3 add-on): flags new obligations contradicting existing policy text."""
import re
from ..llm import llm
from ..rag import tokens
NUM = re.compile(r"(\d+)\s*[- ]?\s*(hour|day|week|month|year)s?", re.I)

class ConflictAgent:
    name = "Conflict Checker"
    def __init__(self, store): self.store = store

    async def run(self, reg, pid):
        rows = [r for r in reg.rows() if r["policy_id"] == pid]
        if not rows: return 0
        pol = self.store.policies[pid]
        res = None
        d = await llm.json("Compare each new regulatory obligation with the internal policy. Flag a conflict only if they directly contradict "
                           '(e.g. different time limits, retention periods, thresholds, prohibited vs permitted). Return {"conflicts":[{"obligation_id":"O1","conflict":true,"detail":"what contradicts what"}]}.',
                           f"POLICY:\n{pol['text'][:6000]}\n\nOBLIGATIONS:\n" + "\n".join(f"{r['obligation_id']}: {r['obligation']}" for r in rows))
        try: res = {c["obligation_id"]: (bool(c["conflict"]), str(c.get("detail", ""))) for c in d["conflicts"]}
        except Exception: res = None
        n = 0
        for r in rows:
            flag, detail = res[r["obligation_id"]] if res and r["obligation_id"] in res else self._offline(r)
            reg.upsert(pid, r["obligation_id"], conflict=flag, conflict_detail=detail if flag else "")
            n += flag
        reg.log(self.name, f"{pid}: {n} conflict(s) flagged", "warn" if n else "ok")
        return n

    def _offline(self, row):
        pol_chunks = self.store.chunks_of(row["policy_id"])
        for ob_n, ob_u, ob_ctx in self._facts(row["obligation"]):
            for c in pol_chunks:
                for p_n, p_u, p_ctx in self._facts(c["text"]):
                    if ob_u == p_u and ob_n != p_n and len(ob_ctx & p_ctx) >= 2:
                        return True, f"Circular requires {ob_n} {ob_u}(s) but policy '{c['section']}' states {p_n} {p_u}(s)."
        return False, ""

    @staticmethod
    def _facts(text):
        out = []
        for m in NUM.finditer(text):
            window = text[max(0, m.start() - 70): m.end() + 70]
            out.append((int(m.group(1)), m.group(2).lower(), set(tokens(window)) - {m.group(2).lower()}))
        return out
