import json
import logging
import os
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)


class LLMService:
    def __init__(self):
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        self.groq_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
        self.ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434")
        self.ollama_model = os.getenv("OLLAMA_MODEL", "llama3.2")
        self.provider = "groq" if self.groq_api_key else ("ollama" if self._ollama_available() else "none")
        self._active_provider = "not_used"

    def _ollama_available(self) -> bool:
        try:
            with httpx.Client(timeout=1.0) as client:
                return client.get(f"{self.ollama_url}/api/tags").status_code == 200
        except Exception:
            return False

    def extract_intent(self, question: str, schema_hint: str) -> dict[str, Any]:
        self._active_provider = "deterministic_fallback"
        system = (
            "You convert support-ticket questions into JSON. "
            "Return only a JSON object. Use operations: count, average, list, group_count, "
            "agent_resolved_most, lowest_average_rating. Put filters inside a 'filters' object. "
            "Allowed filters: category, priority, status (Open, Resolved, or Escalated), "
            "agent_id, unresolved (boolean), not_resolved_within_hrs (number), "
            "resolution_time_hrs, response_time_hrs, created_after, created_before. "
            "For unresolved tickets use unresolved: true, not status: 'unresolved'. "
            "Map customer rating to customer_rating and response time to response_time_hrs."
        )
        prompt = f"{system}\nDataset columns: {schema_hint}\nQuestion: {question}"

        if self.provider == "groq":
            try:
                from groq import Groq
                completion = Groq(api_key=self.groq_api_key).chat.completions.create(
                    model=self.groq_model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0,
                    response_format={"type": "json_object"},
                )
                intent = json.loads(completion.choices[0].message.content)
                if not isinstance(intent, dict):
                    raise ValueError("Groq returned a non-object intent")
                self._active_provider = "groq"
                return intent
            except Exception as exc:
                logger.warning("Groq intent extraction failed; trying local fallback: %s", exc)

        if self.provider == "ollama" or self._ollama_available():
            try:
                with httpx.Client(timeout=20.0) as client:
                    response = client.post(
                        f"{self.ollama_url}/api/generate",
                        json={"model": self.ollama_model, "prompt": prompt,
                              "stream": False, "format": "json"},
                    )
                    response.raise_for_status()
                    intent = json.loads(response.json()["response"])
                    if not isinstance(intent, dict):
                        raise ValueError("Ollama returned a non-object intent")
                    self._active_provider = "ollama"
                    return intent
            except Exception as exc:
                logger.warning("Ollama intent extraction failed; using deterministic parser: %s", exc)
        return {}

    @property
    def active_provider(self) -> str:
        return self._active_provider
