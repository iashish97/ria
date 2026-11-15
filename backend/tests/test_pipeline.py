import asyncio, os
os.environ["USE_LLM"] = "0"
from fastapi.testclient import TestClient
from app.main import app
from app.evaluate import evaluate
c = TestClient(app)

def test_health_and_samples():
    assert c.get("/api/health").json()["ok"]
    assert len(c.get("/api/samples").json()) == 5

def test_analyse_and_export():
    t = c.get("/api/samples/C1_cyber_resilience").json()["text"]
    r = c.post("/api/analyse", json={"text": t, "title": "t"}).json()
    assert {"P01", "P04"} <= set(r["summary"]["affected_policies"])
    assert r["summary"]["conflicts"] >= 1 and all(e["owner"] and e["deadline"] for e in r["entries"])
    assert "Affected Policy ID" in c.get(f"/api/runs/{r['id']}/export").text
    assert c.get(f"/api/runs/{r['id']}/export?format=json").json()["sha256"]

def test_validation():
    assert c.post("/api/analyse", json={"text": "short"}).status_code == 400
    assert c.get("/api/runs/nope").status_code == 404

def test_evaluation_quality():
    d = asyncio.run(evaluate())
    assert d["micro_recall"] >= 0.9 and d["micro_precision"] >= 0.8

def test_review_gaps_and_chain():
    t = c.get("/api/samples/C2_data_protection").json()["text"]
    r = c.post("/api/analyse", json={"text": t}).json()
    assert "gaps" in r["summary"] and all("risk" in p for p in r["summary"]["policies"])
    e = r["entries"][0]
    r2 = c.post(f"/api/runs/{r['id']}/review", json={"policy_id": e["policy_id"], "obligation_id": e["obligation_id"], "decision": "approved"}).json()
    assert r2["summary"]["reviewer_precision"] == 1.0
    assert all("hash" in ev for ev in c.get(f"/api/runs/{r['id']}/export?format=json").json()["agent_trace"])
