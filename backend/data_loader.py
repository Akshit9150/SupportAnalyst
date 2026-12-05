from pathlib import Path

import pandas as pd


REQUIRED_COLUMNS = {
    "ticket_id",
    "created_at",
    "category",
    "priority",
    "status",
    "response_time_hrs",
    "resolution_time_hrs",
    "agent_id",
    "customer_rating",
    "issue_summary",
}


def load_tickets(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Ticket dataset not found: {path}")

    if path.suffix.lower() == ".csv":
        df = pd.read_csv(path)
    elif path.suffix.lower() in {".xlsx", ".xls"}:
        df = pd.read_excel(path)
    else:
        raise ValueError("Unsupported dataset format. Use CSV or Excel.")

    df = df.drop(columns=[c for c in ("index", "Unnamed: 0") if c in df.columns])
    df.columns = [str(c).strip().lower() for c in df.columns]
    df = df.rename(
        columns={
            "resp_time_hrs": "response_time_hrs",
            "resol_time_hrs": "resolution_time_hrs",
            "cust_rating": "customer_rating",
        }
    )

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Dataset missing required columns: {sorted(missing)}")

    df = df[list(REQUIRED_COLUMNS)].copy()
    df["created_at"] = pd.to_datetime(df["created_at"], errors="coerce")
    for column in ("response_time_hrs", "resolution_time_hrs", "customer_rating"):
        df[column] = pd.to_numeric(df[column], errors="coerce")
    for column in ("ticket_id", "category", "priority", "status", "agent_id", "issue_summary"):
        df[column] = df[column].astype("string")

    if df["ticket_id"].duplicated().any():
        duplicate_count = int(df["ticket_id"].duplicated().sum())
        raise ValueError(f"Dataset contains {duplicate_count} duplicate ticket_id values")
    if df["created_at"].isna().any():
        raise ValueError("Dataset contains invalid created_at values")

    return df
