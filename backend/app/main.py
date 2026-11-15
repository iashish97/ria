import io, pathlib, logging
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = pathlib.Path(__file__).resolve().parent.parent
env = ROOT / ".env"                       # tiny .env loader (no extra dependency)
if env.exists():
    import os
    for line in env.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1); os.environ.setdefault(k.strip(), v.strip().strip('"\''))

from .orchestrator import analyse, store, DATA        # noqa: E402  (after env load)
from .evaluate import evaluate                        # noqa: E402
from .memory import load_run, save_run_dict                          # noqa: E402
from .llm import llm                                  # noqa: E402
from .agents.manager import export_csv, export_audit_json  # noqa: E402

logging.basicConfig(level=logging.INFO)
app = FastAPI(title="Regulatory Change Impact Analyser")

class AnalyseIn(BaseModel):
    text: str
    title: str = "Untitled circular"

@app.get("/api/health")
def health():
    return {"ok": True, "mode": llm.mode, "llm_enabled": llm.enabled, "policies": len(store.policies)}

@app.get("/api/policies")
def policies():
    return [{"id": p["id"], "title": p["title"]} for p in store.policies.values()]

@app.get("/api/samples")
def samples():
    return [{"id": f.stem, "title": f.read_text(encoding="utf-8").splitlines()[0]} for f in sorted((DATA / "circulars").glob("*.txt"))]

@app.get("/api/samples/{sid}")
def sample(sid: str):
    f = DATA / "circulars" / f"{pathlib.Path(sid).name}.txt"
    if not f.exists(): raise HTTPException(404, "Sample not found")
    return {"id": sid, "title": f.read_text(encoding="utf-8").splitlines()[0], "text": f.read_text(encoding="utf-8")}

@app.post("/api/analyse")
async def api_analyse(body: AnalyseIn):
    text = body.text.strip()
    if len(text) < 40: raise HTTPException(400, "Please provide the circular text (at least a few sentences).")
    if len(text) > 60000: raise HTTPException(413, "Circular too long (max 60,000 characters).")
    return (await analyse(text, body.title.strip()[:150] or "Untitled circular")).to_dict()

@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    raw = await file.read()
    if len(raw) > 5_000_000: raise HTTPException(413, "File too large (max 5 MB).")
    name = (file.filename or "").lower()
    if name.endswith(".pdf"):
        try:
            from pypdf import PdfReader
            text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(raw)).pages)
        except Exception:
            raise HTTPException(400, "Could not read this PDF.")
    else:
        text = raw.decode("utf-8", errors="ignore")
    if not text.strip(): raise HTTPException(400, "No text found in the file (scanned PDFs are not supported).")
    return {"title": pathlib.Path(file.filename or "Uploaded circular").stem, "text": text}

@app.get("/api/runs/{rid}")
def run(rid: str):
    r = load_run(rid)
    if not r: raise HTTPException(404, "Run not found")
    return r

@app.get("/api/runs/{rid}/export")
def export(rid: str, format: str = "csv"):
    r = load_run(rid)
    if not r: raise HTTPException(404, "Run not found")
    if format == "json":
        return Response(export_audit_json(r), media_type="application/json", headers={"Content-Disposition": f"attachment; filename=audit_log_{rid}.json"})
    return Response(export_csv(r), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename=impact_register_{rid}.csv"})

class ReviewIn(BaseModel):
    policy_id: str
    obligation_id: str
    decision: str   # approved | rejected | open

@app.post("/api/runs/{rid}/review")
def review(rid: str, body: ReviewIn):
    """Human-in-the-loop: compliance officers approve/reject each row; decisions feed reviewer-precision and the export."""
    r = load_run(rid)
    if not r: raise HTTPException(404, "Run not found")
    if body.decision not in ("approved", "rejected", "open"): raise HTTPException(400, "decision must be approved, rejected or open")
    hit = [e for e in r["entries"] if e["policy_id"] == body.policy_id and e["obligation_id"] == body.obligation_id]
    if not hit: raise HTTPException(404, "Row not found")
    hit[0]["review"] = body.decision
    dec = [e["review"] for e in r["entries"] if e.get("review") in ("approved", "rejected")]
    r["summary"]["reviewer_precision"] = round(dec.count("approved") / len(dec), 2) if dec else None
    save_run_dict(r)
    return r

@app.get("/api/evaluate")
async def api_evaluate():
    return await evaluate()

app.mount("/", StaticFiles(directory=ROOT.parent / "frontend", html=True), name="ui")
