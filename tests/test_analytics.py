import pandas as pd

from backend.analytics import AnalyticsEngine


def sample_df():
    return pd.DataFrame({
        "ticket_id": ["T1", "T2", "T3"],
        "created_at": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"]),
        "category": ["Technical", "Technical", "Billing"],
        "priority": ["Critical", "Low", "Critical"],
        "status": ["Open", "Resolved", "Resolved"],
        "response_time_hrs": [1.0, 2.0, 3.0],
        "resolution_time_hrs": [None, 4.0, 8.0],
        "agent_id": ["A1", "A1", "A2"],
        "customer_rating": [None, 5.0, 3.0],
        "issue_summary": ["one", "two", "three"],
    })


def test_count_with_filters():
    engine = AnalyticsEngine(sample_df())
    result = engine.execute({
        "operation": "count",
        "filters": {"priority": "Critical", "unresolved": True},
    })
    assert result["count"] == 1


def test_average_rating():
    engine = AnalyticsEngine(sample_df())
    result = engine.execute({
        "operation": "average",
        "column": "customer_rating",
        "filters": {"category": "Technical"},
    })
    assert result["value"] == 5.0


def test_lowest_average_rating():
    engine = AnalyticsEngine(sample_df())
    result = engine.execute({"operation": "lowest_average_rating", "filters": {}})
    assert result["agent_id"] == "A2"
