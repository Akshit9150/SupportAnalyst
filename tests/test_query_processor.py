import pandas as pd

from backend.query_processor import QueryProcessor


def sample_df():
    return pd.DataFrame({
        "ticket_id": ["T1", "T2", "T3"],
        "created_at": pd.to_datetime([
            "2024-03-25 10:00",
            "2024-03-28 10:00",
            "2024-03-30 10:00",
        ]),
        "category": ["Technical", "Technical", "Billing"],
        "priority": ["Critical", "Critical", "Critical"],
        "status": ["Open", "Resolved", "Resolved"],
        "response_time_hrs": [1.0, 2.0, 3.0],
        "resolution_time_hrs": [None, 13.0, 4.0],
        "agent_id": ["A1", "A2", "A1"],
        "customer_rating": [None, 2.0, 5.0],
        "issue_summary": ["one", "two", "three"],
    })


def test_current_month_agent_query_uses_latest_dataset_month():
    processor = QueryProcessor(sample_df())
    processor.llm.extract_intent = lambda *_: {
        "operation": "agent_resolved_most",
        "filters": {},
    }
    result = processor.process(
        "Which agent resolved the most tickets this month?"
    )
    assert result["intent"]["month"] == 3
    assert result["result"]["agent_id"] == "A1"
    assert result["result"]["count"] == 1


def test_not_resolved_within_hours_includes_overdue_resolved_and_open():
    result = QueryProcessor(sample_df()).process(
        "Show me all Critical tickets not resolved within 12 hours."
    )
    assert result["result"]["count"] == 2
    assert {row["ticket_id"] for row in result["result"]["tickets"]} == {"T1", "T2"}


def test_weekly_resolution_anomaly_query_returns_anomaly_results():
    result = QueryProcessor(sample_df()).process(
        "Are there any anomalies in resolution times this week?"
    )
    assert result["intent"]["operation"] == "anomalies"
    assert result["result"]["reference_period"]["start"] == "2024-03-25T00:00:00"
    assert result["result"]["count"] == 0


def test_llm_unresolved_status_is_normalized_to_unresolved_filter():
    processor = QueryProcessor(sample_df())
    intent = processor._normalize_intent({
        "operation": "count",
        "filters": {"priority": "Critical", "status": "unresolved"},
    })
    assert intent["filters"] == {"priority": "Critical", "unresolved": True}


def test_llm_intent_is_corrected_for_critical_priority_and_average_field():
    processor = QueryProcessor(sample_df())
    processor.llm.extract_intent = lambda *_: {
        "operation": "count",
        "filters": {"category": "Critical", "unresolved": True},
    }
    count_result = processor.process("How many critical tickets are unresolved?")
    assert count_result["result"]["count"] == 1
    assert count_result["intent"]["filters"]["priority"] == "Critical"
    assert "category" not in count_result["intent"]["filters"]

    processor.llm.extract_intent = lambda *_: {
        "operation": "average",
        "filters": {"category": "Technical"},
    }
    average_result = processor.process(
        "What is the average customer rating for Technical category tickets?"
    )
    assert average_result["result"]["field"] == "customer_rating"
    assert average_result["result"]["value"] == 2.0
