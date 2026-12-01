"""Thin wrapper around any OpenAI-compatible chat API (Groq, Gemini, OpenAI, ...).

Two robustness features live here:
  * network/rate-limit errors are retried with exponential backoff;
  * if the model answers with invalid JSON, we show it the parse error and
    ask it to fix its own answer (self-correction at the LLM layer).
"""
import json
import re
import time

from .config import Settings


class LLMError(Exception):
    """Raised when the model cannot give us a usable answer."""


def extract_json(text: str) -> dict:
    """Pull a JSON object out of a model reply (handles ``` fences and chatter)."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("no JSON object found in reply")
    obj = json.loads(text[start : end + 1])
    if not isinstance(obj, dict):
        raise ValueError("JSON reply must be an object")
    return obj


class LLMClient:
    def __init__(self, settings: Settings):
        try:
            from openai import OpenAI  # imported lazily so tests need no package
        except ImportError as exc:  # pragma: no cover
            raise SystemExit("Run: pip install -r requirements.txt") from exc
        self.settings = settings
        self.json_mode = True  # ask the API for strict JSON output when supported
        self._client = OpenAI(api_key=settings.api_key, base_url=settings.base_url)

    def _complete(self, messages: list[dict]) -> str:
        last_error = None
        attempt = 0
        while attempt < self.settings.llm_retries:
            kwargs = {"model": self.settings.model, "messages": messages, "temperature": 0}
            if self.json_mode:
                kwargs["response_format"] = {"type": "json_object"}
            try:
                resp = self._client.chat.completions.create(**kwargs)
                return resp.choices[0].message.content or ""
            except Exception as exc:  # network, rate limit, 5xx ...
                last_error = exc
                text = str(exc).lower()
                if getattr(exc, "status_code", None) == 400 and "tool" in text:
                    # some models try to use native function calling; tell them not to
                    messages = messages + [{"role": "user", "content":
                        "Do not call any tools or functions. Reply with plain text: ONLY the JSON object."}]
                    attempt += 1
                    time.sleep(1)
                    continue
                if self.json_mode and getattr(exc, "status_code", None) == 400:
                    self.json_mode = False   # provider/model rejects JSON mode: retry without it
                    continue
                attempt += 1
                time.sleep(2 ** attempt)
        raise LLMError(f"LLM call failed after retries: {last_error}")

    def complete_json(self, messages: list[dict], max_repairs: int = 2) -> dict:
        msgs = list(messages)
        reply, problem = "", ""
        for _ in range(max_repairs + 1):
            reply = self._complete(msgs)
            try:
                return extract_json(reply)
            except ValueError as exc:  # JSONDecodeError is a ValueError
                problem = str(exc)
                msgs.append({"role": "assistant", "content": reply or "(empty reply)"})
                msgs.append({
                    "role": "user",
                    "content": f"Your reply was not valid JSON ({exc}). "
                               "Reply again with ONLY the JSON object.",
                })
        raise LLMError(f"model kept returning invalid JSON ({problem}). "
                       f"Last reply started with: {reply[:300]!r}")
