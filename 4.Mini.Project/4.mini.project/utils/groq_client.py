from __future__ import annotations
import json
import os
import re
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

class GroqConfigurationError(RuntimeError):
    pass

class GroqResponseError(RuntimeError):
    pass

def get_secret(name: str, default: str | None = None) -> str | None:
    """Read Streamlit secrets first, then local environment variables."""
    try:
        import streamlit as st
        value = st.secrets.get(name)
        if value:
            return str(value)
    except Exception:
        pass
    return os.getenv(name, default)

def get_groq_client():
    api_key = get_secret("GROQ_API_KEY")
    if not api_key or api_key == "your_groq_api_key_here":
        raise GroqConfigurationError(
            "Groq API key not configured. Add GROQ_API_KEY to .env or Streamlit Secrets."
        )
    try:
        from groq import Groq
        return Groq(api_key=api_key, timeout=45.0, max_retries=2)
    except ImportError as exc:
        raise GroqConfigurationError("Install dependencies with: pip install -r requirements.txt") from exc

def get_model() -> str:
    return get_secret("GROQ_MODEL", "llama-3.3-70b-versatile") or "llama-3.3-70b-versatile"

def extract_json(text: str) -> dict:
    if not text or not text.strip():
        raise GroqResponseError("Groq returned an empty response.")
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            raise GroqResponseError("Groq response did not contain valid JSON.")
        try:
            value = json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise GroqResponseError("Groq response contained malformed JSON.") from exc
    if not isinstance(value, dict):
        raise GroqResponseError("Groq response must be a JSON object.")
    return value

def ask_groq(system_prompt: str, user_payload: dict, temperature: float = 0.0) -> dict:
    client = get_groq_client()
    try:
        response = client.chat.completions.create(
            model=get_model(),
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)}
            ],
            temperature=temperature,
            response_format={"type": "json_object"},
        )
    except Exception as exc:
        # Preserve a useful message for rate limits, connection failures and timeouts.
        raise RuntimeError(f"Groq API request failed: {exc}") from exc
    try:
        content = response.choices[0].message.content
    except (AttributeError, IndexError, TypeError) as exc:
        raise GroqResponseError("Groq response did not include a message.") from exc
    return extract_json(content or "")
