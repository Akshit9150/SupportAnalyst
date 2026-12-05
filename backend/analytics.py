from typing import Any

import pandas as pd


class AnalyticsEngine:
    def __init__(self, df: pd.DataFrame):
        self.df = df

    def execute(self, intent: dict[str, Any]) -> dict[str, Any]:
        operation = intent.get("operation", "count")
        work = self.df.copy()

        work = self._apply_filters(work, intent)
        column = intent.get("column")

        if operation == "count":
            return {"operation": "count", "count": int(len(work)), "filters": intent.get("filters", {})}
        if operation == "average" and column:
            value = work[column].dropna().mean() if column in work else None
            return {"operation": "average", "field": column, "value": round(float(value), 2) if pd.notna(value) else None}
        if operation == "list":
            limit = min(max(int(intent.get("limit", 20)), 1), 100)
            columns = ["ticket_id", "created_at", "category", "priority", "status", "response_time_hrs",
                       "resolution_time_hrs", "agent_id", "customer_rating", "issue_summary"]
            available = [c for c in columns if c in work]
            rows = work.head(limit)[available].copy()
            if "created_at" in rows:
                rows["created_at"] = rows["created_at"].dt.strftime("%Y-%m-%d %H:%M")
            return {"operation": "list", "count": int(len(work)), "tickets": rows.where(pd.notna(rows), None).to_dict("records")}
        if operation == "group_count" and column:
            counts = work.groupby(column, dropna=False).size().sort_values(ascending=False)
            return {"operation": "group_count", "field": column, "groups": [
                {"value": str(k), "count": int(v)} for k, v in counts.items()
            ]}
        if operation == "agent_resolved_most":
            month = intent.get("month")
            resolved = work[work["status"].str.lower() == "resolved"]
            if month:
                resolved = resolved[resolved["created_at"].dt.month == int(month)]
            counts = resolved.groupby("agent_id").size().sort_values(ascending=False)
            if counts.empty:
                return {"operation": "agent_resolved_most", "agent_id": None, "count": 0}
            agent = counts.index[0]
            return {"operation": "agent_resolved_most", "agent_id": str(agent), "count": int(counts.iloc[0])}
        if operation == "lowest_average_rating":
            rated = work.dropna(subset=["customer_rating"])
            averages = rated.groupby("agent_id")["customer_rating"].mean().sort_values()
            if averages.empty:
                return {"operation": "lowest_average_rating", "agent_id": None, "average_rating": None}
            agent = averages.index[0]
            return {"operation": "lowest_average_rating", "agent_id": str(agent),
                    "average_rating": round(float(averages.iloc[0]), 2)}
        raise ValueError(f"Unsupported analytics operation: {operation}")

    @staticmethod
    def _apply_filters(df: pd.DataFrame, intent: dict[str, Any]) -> pd.DataFrame:
        work = df
        filters = intent.get("filters") or {}
        for field, value in filters.items():
            if field not in work.columns and field not in {"unresolved", "not_resolved_within_hrs"}:
                continue
            if value in (None, ""):
                continue
            if field in {"priority", "status", "category", "agent_id"}:
                work = work[work[field].str.lower() == str(value).lower()]
            elif field == "created_after":
                work = work[work["created_at"] >= pd.to_datetime(value)]
            elif field == "created_before":
                work = work[work["created_at"] <= pd.to_datetime(value)]
            elif field == "unresolved":
                if str(value).lower() in {"true", "yes", "1"}:
                    work = work[work["status"].str.lower() != "resolved"]
            elif field == "not_resolved_within_hrs":
                threshold = float(value)
                work = work[
                    (work["status"].str.lower() != "resolved")
                    | (work["resolution_time_hrs"] > threshold)
                ]
            elif field in {"resolution_time_hrs", "response_time_hrs"}:
                work = AnalyticsEngine._apply_numeric_filter(work, field, value)
        return work

    @staticmethod
    def _apply_numeric_filter(df: pd.DataFrame, field: str, value: Any) -> pd.DataFrame:
        if isinstance(value, dict):
            if "gte" in value:
                df = df[df[field] >= float(value["gte"])]
            if "lte" in value:
                df = df[df[field] <= float(value["lte"])]
        elif isinstance(value, (int, float)):
            df = df[df[field] == float(value)]
        return df

    def summary(self) -> dict[str, Any]:
        return {
            "total_tickets": int(len(self.df)),
            "open_tickets": int(self.df["status"].str.lower().eq("open").sum()),
            "resolved_tickets": int(self.df["status"].str.lower().eq("resolved").sum()),
            "escalated_tickets": int(self.df["status"].str.lower().eq("escalated").sum()),
            "critical_tickets": int(self.df["priority"].str.lower().eq("critical").sum()),
            "average_resolution_hrs": round(float(self.df["resolution_time_hrs"].mean()), 2),
        }
