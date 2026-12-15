from __future__ import annotations
from .groq_client import ask_groq

def generate_developer_summary(row: dict, prompt: str) -> dict:
    payload = {k: str(row.get(k, "")) for k in
               ("bug_id", "module", "title", "steps", "ai_severity")}
    result = ask_groq(prompt, payload)
    required = ["description", "expected_behavior", "actual_behavior", "investigation_direction"]
    for key in required:
        if not isinstance(result.get(key), str) or not result[key].strip():
            raise ValueError(f"Developer summary response is missing {key}.")
    return result
