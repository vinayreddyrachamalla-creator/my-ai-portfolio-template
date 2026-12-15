from __future__ import annotations
import pandas as pd
from .groq_client import ask_groq

ALLOWED = {"Critical", "High", "Medium", "Low"}
ORDER = ["Critical", "High", "Medium", "Low"]

def classify_severity(row: dict, prompt: str) -> dict:
    payload = {k: str(row.get(k, "")) for k in
               ("bug_id", "module", "title", "steps", "reporter_severity")}
    result = ask_groq(prompt, payload)
    severity = result.get("ai_severity")
    justification = result.get("justification")
    if severity not in ALLOWED:
        raise ValueError(f"Groq returned invalid ai_severity: {severity!r}")
    if not isinstance(justification, str) or not justification.strip():
        raise ValueError("Groq severity response must include a justification.")
    return {"ai_severity": severity, "ai_justification": justification.strip()}

def sort_by_severity(data: pd.DataFrame) -> pd.DataFrame:
    result = data.copy()
    result["ai_severity"] = pd.Categorical(
        result["ai_severity"], categories=ORDER, ordered=True
    )
    result = result.sort_values(["ai_severity", "reported_on"], ascending=[True, True])
    result["ai_severity"] = result["ai_severity"].astype(str)
    return result
