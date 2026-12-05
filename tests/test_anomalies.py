from datetime import datetime

import pandas as pd

from backend.anomaly_detector import AnomalyDetector


def test_iqr_bounds():
    detector = AnomalyDetector(pd.DataFrame())
    lower, upper = detector.iqr_bounds(pd.Series([1, 2, 3, 4, 100]))
    assert lower < upper
    assert upper == 7.0


def test_unresolved_high_priority_over_24h():
    df = pd.DataFrame({
        "ticket_id": ["T1", "T2", "T3"],
        "created_at": pd.to_datetime(["2024-01-01 10:00", "2024-03-01 10:00", "2024-01-02 10:00"]),
        "priority": ["Critical", "Low", "High"],
        "status": ["Open", "Resolved", "Escalated"],
        "response_time_hrs": [1.0, 2.0, 3.0],
        "resolution_time_hrs": [None, 4.0, None],
        "agent_id": ["A1", "A2", "A3"],
        "customer_rating": [None, 5.0, None],
    })
    result = AnomalyDetector(df).detect(datetime(2024, 3, 2, 12, 0))
    assert result["counts"]["unresolved_high_priority_over_24h"] == 2
    assert result["counts"]["unresolved_critical_over_24h"] == 1
