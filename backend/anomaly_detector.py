from datetime import datetime, timedelta

import numpy as np
import pandas as pd


class AnomalyDetector:
    def __init__(self, df: pd.DataFrame):
        self.df = df

    @staticmethod
    def iqr_bounds(series: pd.Series) -> tuple[float, float]:
        clean = series.dropna().astype(float)
        if clean.empty:
            return float("nan"), float("nan")
        q1, q3 = clean.quantile([0.25, 0.75])
        iqr = q3 - q1
        return float(q1 - 1.5 * iqr), float(q3 + 1.5 * iqr)

    def detect(self, now: datetime | None = None) -> dict[str, object]:
        now = now or datetime.now()
        unresolved = self.df[
            self.df["status"].str.lower().isin(["open", "escalated"])
        ]
        overdue_cutoff = now - timedelta(hours=24)
        overdue_high_priority = unresolved[
            (unresolved["priority"].str.lower().isin(["high", "critical"]))
            & (unresolved["created_at"] < overdue_cutoff)
        ]
        overdue_critical = overdue_high_priority[
            overdue_high_priority["priority"].str.lower() == "critical"
        ]

        resolution_low, resolution_high = self.iqr_bounds(self.df["resolution_time_hrs"])
        response_low, response_high = self.iqr_bounds(self.df["response_time_hrs"])

        resolution_outliers = self.df[
            self.df["resolution_time_hrs"].notna()
            & ((self.df["resolution_time_hrs"] < resolution_low) | (self.df["resolution_time_hrs"] > resolution_high))
        ]
        response_outliers = self.df[
            self.df["response_time_hrs"].notna()
            & ((self.df["response_time_hrs"] < response_low) | (self.df["response_time_hrs"] > response_high))
        ]

        def tickets(rows: pd.DataFrame) -> list[dict[str, object]]:
            return [
                {
                    "ticket_id": str(row["ticket_id"]),
                    "priority": str(row["priority"]),
                    "status": str(row["status"]),
                    "created_at": row["created_at"].isoformat(),
                    "age_hrs": round(max((now - row["created_at"]).total_seconds() / 3600, 0), 2),
                }
                for _, row in rows.iterrows()
            ]

        def values(rows: pd.DataFrame, field: str) -> list[dict[str, object]]:
            result = []
            for _, row in rows.iterrows():
                result.append({
                    "ticket_id": str(row["ticket_id"]),
                    "value_hrs": round(float(row[field]), 2),
                    "agent_id": None if pd.isna(row["agent_id"]) else str(row["agent_id"]),
                    "created_at": row["created_at"].isoformat(),
                })
            return result

        return {
            "reference_time": now.isoformat(),
            "unresolved_high_priority_over_24h": tickets(overdue_high_priority),
            "unresolved_critical_over_24h": tickets(overdue_critical),
            "resolution_time_outliers": values(resolution_outliers, "resolution_time_hrs"),
            "response_time_outliers": values(response_outliers, "response_time_hrs"),
            "bounds": {
                "resolution_hrs": {"lower": round(resolution_low, 2), "upper": round(resolution_high, 2)},
                "response_hrs": {"lower": round(response_low, 2), "upper": round(response_high, 2)},
            },
            "counts": {
                "unresolved_high_priority_over_24h": len(overdue_high_priority),
                "unresolved_critical_over_24h": len(overdue_critical),
                "resolution_time_outliers": len(resolution_outliers),
                "response_time_outliers": len(response_outliers),
            },
        }
