"""Precision / recall of the affected-policy list against 5 circulars with known answers."""
import json, asyncio
from .orchestrator import analyse, DATA

async def evaluate():
    truth = json.loads((DATA / "ground_truth.json").read_text(encoding="utf-8"))
    per, TP, FP, FN = [], 0, 0, 0
    for cid, expected in truth.items():
        text = (DATA / "circulars" / f"{cid}.txt").read_text(encoding="utf-8")
        reg = await analyse(text, cid)
        pred, exp = set(reg.summary.get("affected_policies", [])), set(expected)
        tp, fp, fn = len(pred & exp), len(pred - exp), len(exp - pred)
        TP += tp; FP += fp; FN += fn
        per.append({"circular": cid, "expected": sorted(exp), "predicted": sorted(pred), "false_positives": sorted(pred - exp),
                    "missed": sorted(exp - pred), "precision": round(tp / (tp + fp), 3) if tp + fp else 0.0,
                    "recall": round(tp / (tp + fn), 3) if tp + fn else 0.0})
    p, r = (TP / (TP + FP) if TP + FP else 0), (TP / (TP + FN) if TP + FN else 0)
    return {"per_circular": per, "micro_precision": round(p, 3), "micro_recall": round(r, 3),
            "f1": round(2 * p * r / (p + r), 3) if p + r else 0,
            "macro_precision": round(sum(x["precision"] for x in per) / len(per), 3),
            "macro_recall": round(sum(x["recall"] for x in per) / len(per), 3)}

if __name__ == "__main__":
    print(json.dumps(asyncio.run(evaluate()), indent=2))
