"""
AIProcessor — calls Azure OpenAI REST API directly via `requests`.
Bypasses the openai SDK entirely to avoid httpx proxy issues on Windows.
"""
import json
import re
import os
import requests as _req
from typing import Any
from backend.config import get_settings

settings = get_settings()

_PROXY = {
    "https": "http://proxy.am.hpecore.net:443",
    "http": "http://proxy.am.hpecore.net:443",
}

_HEADERS = {
    "Content-Type": "application/json",
    "api-key": settings.azure_openai_api_key,
}

_CHAT_URL = (
    f"{settings.azure_openai_endpoint.rstrip('/')}/openai/deployments/"
    f"{settings.azure_openai_deployment_name}/chat/completions"
    f"?api-version={settings.azure_openai_api_version}"
)

_EMBED_URL = (
    f"{settings.azure_openai_endpoint.rstrip('/')}/openai/deployments/"
    f"{settings.azure_openai_embedding_deployment}/embeddings"
    f"?api-version={settings.azure_openai_api_version}"
)


# ── helpers ─────────────────────────────────────────────────────────────────

def _chat(system: str, user: str, temperature: float = 0.2) -> str:
    body = {
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
    }
    resp = _req.post(_CHAT_URL, headers=_HEADERS, json=body, proxies=_PROXY, verify=False, timeout=120)
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"].strip()


def _chat_with_history(system: str, history: list[dict], temperature: float = 0.2) -> str:
    """Chat with full conversation history. history = [{"role": "user"|"assistant", "content": "..."}]"""
    messages = [{"role": "system", "content": system}]
    messages.extend(history)
    body = {
        "messages": messages,
        "temperature": temperature,
        "max_tokens": 16000,
    }
    resp = _req.post(_CHAT_URL, headers=_HEADERS, json=body, proxies=_PROXY, verify=False, timeout=180)
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"].strip()


def _extract_json(raw: str) -> Any:
    """Pull the first JSON object/array out of a model response."""
    match = re.search(r"(\{.*\}|\[.*\])", raw, re.DOTALL)
    if match:
        return json.loads(match.group(1))
    raise ValueError(f"No JSON found in model response:\n{raw}")


# ── public API ───────────────────────────────────────────────────────────────

class AIProcessor:

    # ------------------------------------------------------------------
    # Direct chat access (for chatbot agent)
    # ------------------------------------------------------------------
    def _direct_chat(self, system: str, user: str, temperature: float = 0.3) -> str:
        return _chat(system, user, temperature)

    def _direct_chat_with_history(self, system: str, history: list[dict], temperature: float = 0.3) -> str:
        return _chat_with_history(system, history, temperature)

    # ------------------------------------------------------------------
    # 1. Summarize transcript
    # ------------------------------------------------------------------
    def summarize(self, transcript: str) -> str:
        system = (
            "You are an expert meeting analyst. "
            "Produce a concise, structured summary of the meeting transcript. "
            "Include: key decisions, discussion points, and overall outcome. "
            "Keep it under 250 words."
        )
        return _chat(system, transcript)

    # ------------------------------------------------------------------
    # 2. Extract tasks, blockers, risks
    # ------------------------------------------------------------------
    def extract_structured_data(self, transcript: str) -> dict:
        system = """You are an AI workflow extraction engine.
Analyze the meeting transcript and return ONLY valid JSON in this exact schema:

{
  "tasks": [
    {
      "task": "string — action item title",
      "owner": "string — person responsible",
      "deadline": "string — ONLY if an explicit date or day is stated in the transcript (e.g. 'May 22nd', 'Friday', '2024-06-01'). If no specific deadline is mentioned for this task, use null. Do NOT infer or guess deadlines.",
      "priority": "Low | Medium | High | Critical",
      "dependency": "string — what this blocks on, or null"
    }
  ],
  "blockers": [
    {
      "description": "string — impediment description",
      "severity": "Low | Medium | High | Critical"
    }
  ],
  "risk_level": "Low | Medium | High | Critical",
  "risk_score": 0.0,
  "summary_one_line": "string — one-sentence meeting outcome"
}

risk_score must be a float between 0.0 and 1.0.
Return ONLY the JSON object. No explanation text."""
        raw = _chat(system, transcript)
        return _extract_json(raw)

    # ------------------------------------------------------------------
    # 3. Generate follow-ups
    # ------------------------------------------------------------------
    def generate_followups(self, summary: str, tasks: list[dict], blockers: list[dict]) -> list[dict]:
        payload = json.dumps({"summary": summary, "tasks": tasks, "blockers": blockers})
        system = """You are an operational workflow coordinator.
Given meeting summary, extracted tasks, and blockers, produce follow-up actions.
Return ONLY valid JSON array:
[
  {
    "type": "sync | escalation | reminder | email | notification",
    "description": "string",
    "assignee": "string or null",
    "due_date": "ISO date string or null"
  }
]"""
        raw = _chat(system, payload)
        return _extract_json(raw)

    # ------------------------------------------------------------------
    # 4. Generate next meeting agenda
    # ------------------------------------------------------------------
    def generate_agenda(self, open_tasks: list[dict], blockers: list[dict], historical_context: str = "") -> str:
        payload = json.dumps({"open_tasks": open_tasks, "blockers": blockers})
        system = (
            "You are a meeting facilitator AI. "
            "Generate a concise agenda for the NEXT meeting based on open tasks, blockers, "
            "and any historical context provided. Format as a numbered list."
        )
        user = f"{payload}\n\nHistorical context:\n{historical_context}" if historical_context else payload
        return _chat(system, user, temperature=0.3)

    # ------------------------------------------------------------------
    # 5. Risk analysis narrative
    # ------------------------------------------------------------------
    def analyze_risk(self, transcript: str, historical_context: str = "") -> str:
        system = (
            "You are a risk analysis expert. "
            "Given a meeting transcript and any historical context, identify operational risks, "
            "their likelihood, impact, and mitigation suggestions. Be concise and actionable."
        )
        user = f"Transcript:\n{transcript}\n\nHistorical context:\n{historical_context}"
        return _chat(system, user)

    # ------------------------------------------------------------------
    # 6. Embed text (for pgvector storage) — local model, no Azure needed
    # ------------------------------------------------------------------
    _embedder = None

    @classmethod
    def _get_embedder(cls):
        if cls._embedder is None:
            from sentence_transformers import SentenceTransformer
            cls._embedder = SentenceTransformer("all-MiniLM-L6-v2")
        return cls._embedder

    def embed(self, text: str) -> list[float]:
        model = self._get_embedder()
        vec = model.encode(text, normalize_embeddings=True)
        return vec.tolist()
