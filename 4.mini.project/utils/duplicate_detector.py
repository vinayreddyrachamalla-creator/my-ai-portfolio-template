from __future__ import annotations
from difflib import SequenceMatcher
from itertools import combinations
import pandas as pd
from .groq_client import ask_groq

def find_candidate_pairs(data: pd.DataFrame, threshold: float = 0.72) -> list[dict]:
    """Candidate generation is strictly module-local."""
    candidates = []
    for module, group in data.groupby("module", sort=True):
        records = group.to_dict("records")
        for left, right in combinations(records, 2):
            score = SequenceMatcher(
                None, str(left["title"]).lower().strip(),
                str(right["title"]).lower().strip()
            ).ratio()
            if score >= threshold:
                candidates.append({
                    "bug_a": left, "bug_b": right,
                    "similarity": round(score, 4), "module": str(module)
                })
    return candidates

def verify_duplicate_pair(candidate: dict, prompt: str) -> dict:
    a, b = candidate["bug_a"], candidate["bug_b"]
    # Hard guard before calling the model.
    if str(a["module"]) != str(b["module"]):
        return {"is_duplicate": False, "reason": "Rejected by Python: modules differ."}
    payload = {
        "bug_a": {k: str(a.get(k, "")) for k in ("bug_id", "module", "title", "steps")},
        "bug_b": {k: str(b.get(k, "")) for k in ("bug_id", "module", "title", "steps")}
    }
    result = ask_groq(prompt, payload)
    if not isinstance(result.get("is_duplicate"), bool):
        raise ValueError("Duplicate response must contain boolean is_duplicate.")
    reason = result.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("Duplicate response must contain a non-empty reason.")
    # Hard guard after AI response too.
    if str(a["module"]) != str(b["module"]):
        return {"is_duplicate": False, "reason": "Rejected by Python: modules differ."}
    return {"is_duplicate": result["is_duplicate"], "reason": reason.strip()}

def build_duplicate_groups(data: pd.DataFrame, verified_pairs: list[dict]) -> list[dict]:
    """
    Conservative complete-link grouping: a new bug joins a group only when
    it has a confirmed duplicate edge to every current group member. This
    prevents weak transitive chains from merging unrelated reports.
    """
    rows = {str(row["bug_id"]): row for row in data.to_dict("records")}
    adjacency = {}
    for item in verified_pairs:
        if not item.get("is_duplicate"):
            continue
        a, b = str(item["bug_a"]["bug_id"]), str(item["bug_b"]["bug_id"])
        if str(rows[a]["module"]) != str(rows[b]["module"]):
            continue
        adjacency.setdefault(a, set()).add(b)
        adjacency.setdefault(b, set()).add(a)

    groups = []
    assigned = set()
    for bug_id in rows:
        if bug_id in assigned or not adjacency.get(bug_id):
            continue
        group = [bug_id]
        # Deterministic greedy complete-link grouping.
        for candidate in sorted(adjacency[bug_id]):
            if candidate in assigned or candidate in group:
                continue
            if all(candidate in adjacency.get(member, set()) for member in group):
                group.append(candidate)
        if len(group) > 1:
            assigned.update(group)
            group_rows = [rows[x] for x in group]
            # Earliest reported report is the primary; stable tie-break by ID.
            primary = sorted(group_rows, key=lambda r: (r["reported_on"], str(r["bug_id"])))[0]
            reasons = []
            for pair in verified_pairs:
                ids = {str(pair["bug_a"]["bug_id"]), str(pair["bug_b"]["bug_id"])}
                if ids.issubset(set(group)) and pair.get("is_duplicate"):
                    reasons.append(pair.get("reason", ""))
            groups.append({
                "primary_bug_id": str(primary["bug_id"]),
                "duplicate_bug_ids": [x for x in group if x != str(primary["bug_id"])],
                "bug_ids": group,
                "module": str(primary["module"]),
                "titles": [str(rows[x]["title"]) for x in group],
                "reason": " ".join(dict.fromkeys(reasons))
            })
    return groups

def run_duplicate_detection(data: pd.DataFrame, threshold: float, prompt: str,
                            verifier=verify_duplicate_pair):
    candidates = find_candidate_pairs(data, threshold)
    results = []
    for candidate in candidates:
        # Second explicit pre-call module guard at orchestration boundary.
        if candidate["bug_a"]["module"] != candidate["bug_b"]["module"]:
            continue
        result = verifier(candidate, prompt)
        # Never trust a model or injected verifier to bypass the module rule.
        if candidate["bug_a"]["module"] != candidate["bug_b"]["module"]:
            result = {"is_duplicate": False, "reason": "Rejected by Python: modules differ."}
        results.append({**candidate, **result})
    groups = build_duplicate_groups(data, results)
    return candidates, results, groups
