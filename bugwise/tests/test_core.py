from io import BytesIO
import pandas as pd
import pytest
from utils.data_handler import validate_bug_data, DataValidationError
from utils.duplicate_detector import find_candidate_pairs, build_duplicate_groups
from utils.groq_client import extract_json
from utils.report_generator import unique_bug_ids

def frame(rows):
    return pd.DataFrame(rows, columns=["bug_id","module","reported_on","title","steps","reporter_severity"])

def test_valid_100_rows_and_original_unchanged():
    data = frame([ [f"B{i}","Login","2026-01-01",f"Bug title {i}", "steps","Low"] for i in range(100)])
    before = data.copy(deep=True)
    clean = validate_bug_data(data)
    pd.testing.assert_frame_equal(data, before)
    assert len(clean) == 100

def test_identical_titles_same_module_are_candidates():
    data=frame([["B1","Login","2026-01-01","Login crash","steps","High"],["B2","Login","2026-01-02","Login crash","steps","High"]])
    assert len(find_candidate_pairs(data, 0.9)) == 1

def test_same_title_different_modules_never_candidates():
    data=frame([["B1","Login","2026-01-01","Page fails","steps","High"],["B2","Cart","2026-01-02","Page fails","steps","High"]])
    assert find_candidate_pairs(data, 0.1) == []

def test_identical_titles_different_steps_remain_candidate_for_ai_review():
    data=frame([["B1","Login","2026-01-01","Button fails","step A","High"],["B2","Login","2026-01-02","Button fails","step B","Low"]])
    assert len(find_candidate_pairs(data, 0.9)) == 1

def test_missing_steps_allowed():
    data=frame([["B1","Login","2026-01-01","Login crash",None,"High"]])
    clean=validate_bug_data(pd.concat([data]*100, ignore_index=True).assign(bug_id=[f"B{i}" for i in range(100)]))
    assert clean["steps"].fillna("").eq("").all()

def test_empty_dataframe_rejected():
    with pytest.raises(DataValidationError):
        validate_bug_data(pd.DataFrame())

def test_missing_columns_rejected():
    with pytest.raises(DataValidationError, match="Missing required columns"):
        validate_bug_data(pd.DataFrame({"bug_id":["x"]*100}))

def test_invalid_severity_rejected():
    data=frame([[f"B{i}","Login","2026-01-01","Bug","steps","Urgent"] for i in range(100)])
    with pytest.raises(DataValidationError, match="Invalid reporter_severity"):
        validate_bug_data(data)

def test_no_duplicate_groups():
    data=frame([["B1","Login","2026-01-01","A","s","Low"],["B2","Login","2026-01-02","Z","s","Low"]])
    assert build_duplicate_groups(data, []) == []

def test_multiple_duplicate_groups_and_complete_link():
    data=frame([
        ["B1","Login","2026-01-01","A","s","Low"],["B2","Login","2026-01-02","A","s","Low"],
        ["B3","Cart","2026-01-03","C","s","Low"],["B4","Cart","2026-01-04","C","s","Low"]
    ])
    pairs=[
        {"bug_a":{"bug_id":"B1"},"bug_b":{"bug_id":"B2"},"is_duplicate":True,"reason":"same"},
        {"bug_a":{"bug_id":"B3"},"bug_b":{"bug_id":"B4"},"is_duplicate":True,"reason":"same"}
    ]
    groups=build_duplicate_groups(data,pairs)
    assert len(groups)==2
    assert {g["module"] for g in groups} == {"Login","Cart"}

def test_invalid_json_response_rejected():
    with pytest.raises(Exception):
        extract_json("not json")

def test_failed_ai_verification_does_not_become_negative():
    from utils.duplicate_detector import run_duplicate_detection
    data=frame([["B1","Login","2026-01-01","same title","s","Low"],["B2","Login","2026-01-02","same title","s","Low"]])
    def fail(candidate, prompt):
        raise RuntimeError("simulated Groq outage")
    with pytest.raises(RuntimeError, match="simulated Groq outage"):
        run_duplicate_detection(data, 0.9, "prompt", verifier=fail)
