from __future__ import annotations

import json
import os
from urllib import error, request

from dotenv import load_dotenv

load_dotenv()

SYSTEM_PROMPT = "You are a helpful ocean science assistant. Answer clearly and concisely."
GROQ_MODEL = "llama3-70b-8192"
OLLAMA_MODEL = "llama3"
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/chat")


def generate_response(query: str) -> str:
    try:
        return _generate_with_groq(query)
    except Exception:
        try:
            return _generate_with_ollama(query)
        except Exception:
            return (
                "I can help with ocean observations, temperature trends, salinity, pressure, "
                "regional summaries, and simple marine science questions."
            )


def is_conversational_query(query: str) -> bool:
    normalized = query.strip().lower()
    triggers = [
        "hi",
        "hello",
        "what can you do",
        "help",
    ]
    return any(trigger in normalized for trigger in triggers)


def _generate_with_groq(query: str) -> str:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured.")

    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": query},
        ],
        "temperature": 0.3,
    }
    response = _post_json(
        "https://api.groq.com/openai/v1/chat/completions",
        payload,
        headers={"Authorization": f"Bearer {api_key}"},
    )
    return response["choices"][0]["message"]["content"].strip()


def _generate_with_ollama(query: str) -> str:
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": query},
        ],
        "stream": False,
    }
    response = _post_json(OLLAMA_URL, payload)
    return response["message"]["content"].strip()


def _post_json(url: str, payload: dict, headers: dict[str, str] | None = None) -> dict:
    encoded = json.dumps(payload).encode("utf-8")
    req = request.Request(
        url,
        data=encoded,
        headers={
            "Content-Type": "application/json",
            **(headers or {}),
        },
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=20) as response:
            body = response.read().decode("utf-8")
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(detail or str(exc)) from exc
    except error.URLError as exc:
        raise RuntimeError(str(exc)) from exc

    return json.loads(body)
