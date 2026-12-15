from __future__ import annotations
import pandas as pd

def unique_bug_ids(data: pd.DataFrame, groups: list[dict]) -> set[str]:
    duplicate_ids = {bug_id for group in groups for bug_id in group["duplicate_bug_ids"]}
    return set(data["bug_id"].astype(str)) - duplicate_ids

def make_duplicate_report(groups: list[dict]) -> pd.DataFrame:
    rows = []
    for group in groups:
        rows.append({
            "primary_bug_id": group["primary_bug_id"],
            "duplicate_bug_ids": ", ".join(group["duplicate_bug_ids"]),
            "module": group["module"],
            "bug_titles": " | ".join(group["titles"]),
            "ai_reason": group["reason"]
        })
    return pd.DataFrame(rows, columns=[
        "primary_bug_id", "duplicate_bug_ids", "module", "bug_titles", "ai_reason"
    ])

def make_processed_report(data: pd.DataFrame, groups: list[dict]) -> pd.DataFrame:
    duplicate_map = {}
    for group in groups:
        for bug_id in group["bug_ids"]:
            duplicate_map[bug_id] = group["primary_bug_id"]
    result = data.copy()
    result["duplicate_group_primary_id"] = result["bug_id"].astype(str).map(duplicate_map)
    result["is_duplicate"] = result["bug_id"].astype(str).map(
        lambda x: x in duplicate_map and duplicate_map[x] != x
    )
    return result
