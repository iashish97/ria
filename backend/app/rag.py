"""Dependency-free RAG: section-level chunking + TF-IDF cosine retrieval over internal policies."""
import re, math, pathlib
from collections import Counter
STOP = set("a an the of and or to in on for with by is are be as at that this it its from shall must should will may any all each such than their they which who whom into under over not no within".split())

def tokens(t):
    out = []
    for w in re.findall(r"[a-z][a-z0-9\-]+", t.lower()):
        if w in STOP: continue
        for suf in ("ing", "ed", "es", "s"):
            if len(w) > 4 and w.endswith(suf):
                w = w[: -len(suf)]; break
        out.append(w)
    return out

class PolicyStore:
    def __init__(self, folder):
        self.policies, self.chunks = {}, []
        for f in sorted(pathlib.Path(folder).glob("*.md")):
            raw = f.read_text(encoding="utf-8")
            pid = f.stem.split("_")[0].upper()
            title = (re.match(r"#\s*(.+)", raw) or [None, f.stem])[1].strip()
            self.policies[pid] = {"id": pid, "title": title, "file": f.name, "text": raw}
            for sec in re.split(r"\n(?=##\s)", raw)[1:]:
                head, _, body = sec.partition("\n")
                head = head.lstrip("# ").strip()
                self.chunks.append({"policy_id": pid, "title": title, "section": head, "text": body.strip(),
                                    "tf": Counter(tokens(f"{title} {head} {body}"))})
        n = max(len(self.chunks), 1)
        df = Counter(t for c in self.chunks for t in c["tf"])
        self.idf = {t: math.log((1 + n) / (1 + d)) + 1 for t, d in df.items()}
        for c in self.chunks:
            c["vec"] = {t: f * self.idf[t] for t, f in c["tf"].items()}
            c["norm"] = math.sqrt(sum(v * v for v in c["vec"].values())) or 1.0

    def search(self, query, k=3, policy_id=None):
        q = Counter(tokens(query))
        qv = {t: f * self.idf.get(t, 1.0) for t, f in q.items()}
        qn = math.sqrt(sum(v * v for v in qv.values())) or 1.0
        hits = []
        for c in self.chunks:
            if policy_id and c["policy_id"] != policy_id: continue
            s = sum(w * c["vec"].get(t, 0) for t, w in qv.items()) / (qn * c["norm"])
            if s > 0:
                hits.append({"policy_id": c["policy_id"], "title": c["title"], "section": c["section"],
                             "text": c["text"], "score": round(s, 4)})
        return sorted(hits, key=lambda h: -h["score"])[:k]

    def chunks_of(self, pid):
        return [c for c in self.chunks if c["policy_id"] == pid]
