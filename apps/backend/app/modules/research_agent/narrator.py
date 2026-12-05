"""Groq writes the paragraph. It does not supply prices."""

import hashlib
import json
from typing import Any, Dict

import httpx

from app.config import settings
from app.core.logging import logger

_cache: Dict[str, str] = {}


def _cache_key(facts: Dict[str, Any], query: str) -> str:
    payload = json.dumps({"q": query, "f": facts}, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def narrate(query: str, facts: Dict[str, Any], fallback: str) -> Dict[str, str]:
    key = _cache_key(facts, query)
    if key in _cache:
        return {"summary": _cache[key], "narrator": settings.GROQ_MODEL, "grounded": "cache"}

    if not settings.GROQ_API_KEY:
        return {"summary": fallback, "narrator": "template", "grounded": "fallback"}

    instruction = (
        "You are the narrator for a personal Indian equity research terminal. "
        "Use only the JSON facts. Do not invent prices, levels, win rates, or indicators. "
        "If a field is missing, say it is missing. Quote the model_version and out-of-sample metrics when present. "
        "End with: Quantitative decision support only. Not financial advice. "
        "Write at most 120 words."
    )
    prompt = f"Question: {query}\nFacts:\n{json.dumps(facts, default=str)}"
    try:
        response = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}"},
            json={
                "model": settings.GROQ_MODEL,
                "temperature": 0.2,
                "messages": [
                    {"role": "system", "content": instruction},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=30.0,
        )
        response.raise_for_status()
        text = response.json()["choices"][0]["message"]["content"].strip()
        if not text:
            raise RuntimeError("empty Groq response")
        _cache[key] = text
        return {"summary": text, "narrator": settings.GROQ_MODEL, "grounded": "engine-facts"}
    except Exception as exc:
        logger.warning(f"Groq narrator fallback: {exc}")
        return {"summary": fallback, "narrator": "template", "grounded": "fallback"}
