"""LLM access through Microsoft Semantic Kernel pointed at Groq (OpenAI-compatible).
Every call returns None on any failure so agents transparently fall back to offline rules."""
import os, re, json, asyncio, logging
log = logging.getLogger("llm")

class LLM:
    def __init__(self):
        self.key = (os.getenv("GROQ_API_KEY") or os.getenv("XAI_API_KEY") or "").strip()
        self.model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
        self.base = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
        self.enabled = bool(self.key) and os.getenv("USE_LLM", "1") != "0"
        self.timeout = float(os.getenv("LLM_TIMEOUT", "90"))
        self._svc = None
        self.sem = None   # created lazily inside the running event loop
        self.last_error = None

    @property
    def mode(self):
        return f"Groq via Semantic Kernel ({self.model})" if self.enabled else "Offline rule-based"

    def _service(self):
        if self._svc is None:
            from openai import AsyncOpenAI
            from semantic_kernel.connectors.ai.open_ai import OpenAIChatCompletion
            client = AsyncOpenAI(api_key=self.key, base_url=self.base)
            self._svc = OpenAIChatCompletion(ai_model_id=self.model, async_client=client, service_id="groq")
        return self._svc

    async def json(self, system: str, user: str):
        if not self.enabled:
            return None
        try:
            from semantic_kernel.contents import ChatHistory
            from semantic_kernel.connectors.ai.open_ai import OpenAIChatPromptExecutionSettings
            h = ChatHistory(system_message=system + "\nReply with ONLY valid JSON, no markdown.")
            h.add_user_message(user)
            st = OpenAIChatPromptExecutionSettings(temperature=0)
            self.sem = self.sem or asyncio.Semaphore(int(os.getenv("LLM_CONCURRENCY", "3")))  # respect Groq rate limits
            async with self.sem:
                for attempt in range(3):               # retry with backoff on rate-limit / transient errors
                    try:
                        res = await asyncio.wait_for(self._service().get_chat_message_content(chat_history=h, settings=st), self.timeout)
                        return self._parse(str(res))
                    except Exception as e:
                        if attempt == 2 or not any(k in str(e).lower() for k in ("429", "rate", "timeout", "503", "overloaded")): raise
                        await asyncio.sleep(2 ** attempt * 2)
        except Exception as e:  # network, auth, parse, timeout ...
            self.last_error = f"{type(e).__name__}: {e}"[:200]
            log.warning("LLM call failed, using offline fallback: %s", self.last_error)
            return None

    @staticmethod
    def _parse(txt):
        txt = re.sub(r"^```(?:json)?|```$", "", txt.strip(), flags=re.M).strip()
        try:
            return json.loads(txt)
        except json.JSONDecodeError:
            m = re.search(r"(\{.*\}|\[.*\])", txt, re.S)
            return json.loads(m.group(1)) if m else None

llm = LLM()
