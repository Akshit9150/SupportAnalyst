import pandas as pd

from backend.data_loader import load_tickets


def test_load_csv_dataset(tmp_path):
    source = pd.DataFrame({
        "ticket_id": ["TKT-001"],
        "created_at": ["2024-01-01 09:00"],
        "category": ["Technical"],
        "priority": ["High"],
        "status": ["Open"],
        "response_time_hrs": [1.5],
        "resolution_time_hrs": [None],
        "agent_id": ["AGT-01"],
        "customer_rating": [None],
        "issue_summary": ["Example issue"],
    })
    path = tmp_path / "tickets.csv"
    source.to_csv(path, index=False)

    loaded = load_tickets(path)

    assert len(loaded) == 1
    assert loaded.iloc[0]["ticket_id"] == "TKT-001"
    assert pd.isna(loaded.iloc[0]["resolution_time_hrs"])
