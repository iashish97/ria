# How the Regulatory Change Impact Analyser works

## 1. The problem
When a regulator (RBI, SEBI, GDPR authorities, FCA...) publishes a circular, a compliance team must read it, find each obligation, work out which of dozens of internal policies change, decide who fixes each and by when, and prove it later to an auditor. Done by hand this takes days per circular, and mistakes (a missed policy, a missed deadline) become penalties.

## 2. The pipeline step by step
| Step | Agent | What it does | How |
|---|---|---|---|
| 1 | Circular Summariser | Extracts each obligation sentence and its due date (explicit dates or "within 90 days of this circular") | Groq LLM returning JSON; regex/modal-verb fallback (shall, must, required to) |
| 2 | Policy Retrieval (RAG) | Shortlists candidate policies for every obligation | Policies split by section; TF-IDF cosine similarity; keeps only policies above a minimum score |
| 3 | **Fan-out** | One parallel branch per shortlisted policy | `asyncio.gather` in `orchestrator.py` |
| 3a | Impact Mapper | Decides if the obligation changes this policy, names the section, writes the required change | LLM sees the whole policy; fallback uses retrieval score threshold |
| 3b | Verifier | Sceptical second pass: rejects mappings the evidence does not justify | Separate LLM prompt acting as an auditor |
| 3c | Conflict Checker | Flags obligations that *contradict* policy text (6 h vs 72 h, 2 y vs 1 y) | LLM; fallback compares numbers+units with shared context words |
| 3d | Task Assigner | Picks the owner with the roster tool (load-balanced) and sets an internal deadline = regulatory date - 14 days | `roster.json` tool |
| 4 | **Fan-in** Compliance Manager | Merges branches into the register, finds policy gaps, scores risk, exports | Deterministic code |

**Shared memory.** Every agent reads and writes one `Register` object (a blackboard). Rows are keyed by (policy, obligation) so branches never overwrite each other. Runs are saved to `backend/data/runs/`.

**Why Semantic Kernel + Groq.** `llm.py` registers an `OpenAIChatCompletion` service from Semantic Kernel whose client points at Groq's OpenAI-compatible endpoint (`https://api.groq.com/openai/v1`, default model `llama-3.3-70b-versatile`). Calls are throttled with a semaphore, retried with exponential backoff on rate limits, and any failure falls back to offline rules, so a run never crashes.

## 3. Evaluation
`GET /api/evaluate` (Evaluation tab) runs the 5 sample circulars and compares the predicted affected-policy set to `ground_truth.json`: precision = TP/(TP+FP), recall = TP/(TP+FN), micro and macro averaged. Offline baseline: precision 0.90, recall 1.00. The sample data is synthetic and was used to tune the offline threshold, so run the evaluation with Groq on real data for your report.

## 4. How this differs from existing tools
Existing regulatory-change products (e.g. enterprise RegTech suites and GRC platforms) mostly deliver curated alerts, keyword tagging and manual workflow tickets, and general chatbots answer one document at a time with no shared state. Typical gaps this prototype addresses (based on common product positioning; not an exhaustive market survey):

| Capability | Typical alerting / GRC tool | Single-prompt chatbot | This system |
|---|---|---|---|
| Reads *your* internal policies | Often manual mapping | Only if pasted | RAG over your policy set |
| Per-obligation to per-policy mapping with section | Usually tag level | Unstructured | Structured, with evidence excerpt |
| Parallel specialised agents + shared memory | No | No | Fan-out / fan-in blackboard |
| Self-verification of its own mappings | No | No | Verifier agent rejects weak mappings |
| Contradiction detection vs existing policy | Rare | Ad hoc | Dedicated Conflict Checker |
| Policy-gap detection (nothing covers the obligation) | Rare | No | Listed explicitly |
| Risk ranking (changes + conflicts + deadline pressure) | Sometimes | No | Per-policy score |
| Human-in-the-loop approve/reject feeding a metric | Workflow only | No | Reviewer precision + status in export |
| Tamper-evident audit trail | Plain logs | No | Hash-chained trace + SHA-256 export |
| Works without any LLM key | No | No | Offline mode |

## 5. Limitations (be honest in your viva)
- TF-IDF retrieval is lexical; embeddings would catch synonyms. It is swappable in `rag.py`.
- Offline mode is heuristic; relative deadlines assume the first date in the text is the issue date.
- Scanned PDFs are not OCR'd; no authentication; policies are small markdown samples.
- Hash chain proves integrity only if the final hash is stored elsewhere.

## 6. Ideas for extension
Embedding retrieval, circular version diffing, Slack/Jira task creation, multi-regulator tagging, a larger labelled test set.
