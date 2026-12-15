from __future__ import annotations
from io import BytesIO
import pandas as pd

REQUIRED_COLUMNS = [
    "bug_id", "module", "reported_on", "title", "steps", "reporter_severity"
]
SEVERITIES = {"Low", "Medium", "High", "Critical"}

class DataValidationError(ValueError):
    """Raised when an uploaded bug report dataset is invalid."""

def validate_bug_data(data: pd.DataFrame, min_rows: int = 100) -> pd.DataFrame:
    if data is None or data.empty:
        raise DataValidationError("The CSV is empty. Upload a file containing bug reports.")
    missing = [col for col in REQUIRED_COLUMNS if col not in data.columns]
    if missing:
        raise DataValidationError("Missing required columns: " + ", ".join(missing))
    if len(data) < min_rows:
        raise DataValidationError(
            f"The dataset must contain at least {min_rows} rows; found {len(data)}."
        )

    clean = data.copy(deep=True)  # Never mutate the caller's original dataframe.
    for col in ["bug_id", "module", "title", "reporter_severity"]:
        clean[col] = clean[col].astype("string").str.strip()
    clean["steps"] = clean["steps"].fillna("").astype("string").str.strip()
    clean["reported_on"] = pd.to_datetime(clean["reported_on"], errors="coerce")

    required_nonempty = ["bug_id", "module", "title", "reporter_severity"]
    blank_rows = clean[required_nonempty].isna() | clean[required_nonempty].eq("")
    if blank_rows.any().any():
        cols = [c for c in required_nonempty if blank_rows[c].any()]
        raise DataValidationError("Missing or blank values in required fields: " + ", ".join(cols))
    if clean["reported_on"].isna().any():
        raise DataValidationError("Some reported_on values are missing or are not valid dates.")
    invalid = sorted(set(clean["reporter_severity"].dropna().tolist()) - SEVERITIES)
    if invalid:
        raise DataValidationError(
            "Invalid reporter_severity value(s): " + ", ".join(invalid) +
            ". Allowed values: Low, Medium, High, Critical."
        )
    if clean["bug_id"].duplicated().any():
        duplicates = clean.loc[clean["bug_id"].duplicated(), "bug_id"].astype(str).tolist()
        raise DataValidationError("bug_id must be unique. Repeated ID(s): " + ", ".join(duplicates[:8]))
    return clean

def read_uploaded_csv(uploaded_file, min_rows: int = 100) -> pd.DataFrame:
    name = getattr(uploaded_file, "name", "")
    if not str(name).lower().endswith(".csv"):
        raise DataValidationError("Please upload a .csv file.")
    try:
        raw = pd.read_csv(uploaded_file)
    except pd.errors.EmptyDataError as exc:
        raise DataValidationError("The uploaded CSV has no data.") from exc
    except Exception as exc:
        raise DataValidationError(f"Could not read the CSV: {exc}") from exc
    return validate_bug_data(raw, min_rows=min_rows)

def dataframe_to_csv_bytes(data: pd.DataFrame) -> bytes:
    return data.to_csv(index=False).encode("utf-8")
