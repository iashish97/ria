# Regulatory Change Impact Analyser (multi-agent, Groq + Semantic Kernel)

When a circular arrives, three questions follow:

What exactly is now required? (the obligations)
Which of our policies must change? (the impact)
Who fixes each one, and by when? (accountability)



Reads a regulation circular and outputs **affected policies, required change, owner, deadline** (plus conflicts and an audit log).

## Run
1. `run.bat` (Windows) or `./run.sh` (Mac/Linux) — creates a venv, installs deps, starts the server.
2. Edit `backend/.env`, set `GROQ_API_KEY` (from console.groq.com/keys). Restart.
3. Open http://localhost:8000. With no key the app runs in **offline rule-based mode** (same pipeline, heuristic agents).

Tests: `cd backend && pytest`. Evaluation CLI: `cd backend && python -m app.evaluate`.

## Architecture (fan-out / fan-in)
```
Circular -> Summariser -> Retrieval (TF-IDF RAG) --fan-out--> [Mapper -> Conflict Checker -> Assigner] x one branch per policy
                                                  --fan-in---> Compliance Manager -> register + CSV/JSON audit log
```
- `app/agents/*.py` one module per agent; `app/orchestrator.py` coordinates with `asyncio.gather`.
- `app/memory.py` shared impact register (blackboard) read/written by every agent; persisted to `data/runs/`.
- `app/rag.py` section-level chunking + TF-IDF cosine retrieval over `data/policies/*.md`.
- `app/llm.py` Semantic Kernel `OpenAIChatCompletion` pointed at Groq's OpenAI-compatible endpoint. Any LLM failure falls back to offline rules, so a run never crashes.
- Roster tool: `data/roster.json` (balanced by load). Internal deadline = regulatory due date minus 14 days.

## Your own policies / circulars
Add `P09_name.md` files (`# Title`, then `## Section` blocks) to `backend/data/policies/`; add circulars to `data/circulars/` and expected answers to `data/ground_truth.json`.

## Evaluation (5 sample circulars, offline mode)
Micro precision 0.90, recall 1.00 (one false positive: P03 on C1). Re-run with a Groq key and compare in the Evaluation tab. Sample policies/circulars are synthetic; replace with real ones for your report.

## New in v2
Verifier agent, policy-gap detection, per-policy risk score, approve/reject review workflow, hash-chained audit log, Groq throttling/retry. Full explanation and comparison with existing tools: `docs/HOW_IT_WORKS.md`.


## use of cosine formula
using score= q.c / |q|x|c|
for using the referance of correctness and deviatation of the given new circular

## to open use command 
cd backend
install req // python -m pip install --only-binary=:all: fastapi uvicorn python-multipart pypdf openai

python -m uvicorn app.main:app --port 8000

