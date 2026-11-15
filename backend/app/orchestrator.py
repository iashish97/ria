"""Fan-out / fan-in coordinator: Summariser -> Retrieval -> [Mapper -> Conflict -> Assigner] x policy (parallel) -> Manager."""
import asyncio, pathlib
from .rag import PolicyStore
from .memory import Register
from .llm import llm
from .agents.summariser import SummariserAgent
from .agents.retrieval import RetrievalAgent
from .agents.mapper import MapperAgent
from .agents.conflict import ConflictAgent
from .agents.assigner import AssignerAgent
from .agents.manager import ManagerAgent
from .agents.verifier import VerifierAgent

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
store = PolicyStore(DATA / "policies")

async def analyse(text: str, title: str = "Untitled circular") -> Register:
    reg = Register(title); reg.mode = llm.mode
    reg.log("Orchestrator", f"Run {reg.id} started ({llm.mode})")
    obs = await SummariserAgent().run(reg, text)
    if not obs:
        reg.log("Orchestrator", "No obligations detected - nothing to map", "warn")
        return await _finish(reg)
    pids = await RetrievalAgent(store).run(reg, obs)
    mapper, conflict, assigner, verifier = MapperAgent(store), ConflictAgent(store), AssignerAgent(), VerifierAgent()

    async def branch(pid):                      # one branch per policy
        if await mapper.run(reg, pid, obs) and await verifier.run(reg, pid):
            await conflict.run(reg, pid)
            await assigner.run(reg, pid)

    reg.log("Orchestrator", f"Fan-out: launching {len(pids)} parallel branches")
    for pid, res in zip(pids, await asyncio.gather(*(branch(p) for p in pids), return_exceptions=True)):
        if isinstance(res, Exception):
            reg.log("Orchestrator", f"Branch {pid} failed: {res}", "error")
    return await _finish(reg)

async def _finish(reg):
    await ManagerAgent().run(reg)
    if llm.enabled and llm.last_error:
        reg.log("Orchestrator", f"LLM fallback occurred: {llm.last_error}", "warn"); reg.save()
    return reg
