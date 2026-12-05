import re
from datetime import timedelta
from typing import Any

import pandas as pd

from .analytics import AnalyticsEngine
from .anomaly_detector import AnomalyDetector
from .llm_service import LLMService


class QueryProcessor:
    def __init__(self, df: pd.DataFrame):
        self.df = df
        self.analytics = AnalyticsEngine(df)
        self.anomalies = AnomalyDetector(df)
        self.llm = LLMService()

    def process(self, question: str) -> dict[str, Any]:
        if re.search(r"\b(anomal(?:y|ies|ous)|unusual)\b", question, re.IGNORECASE):
            return self._process_anomaly_question(question)

        schema_hint = "ticket_id, created_at, category, priority, status, response_time_hrs, resolution_time_hrs, agent_id, customer_rating, issue_summary"
        intent = self.llm.extract_intent(question, schema_hint)
        if not isinstance(intent, dict) or not intent:
            intent = self._fallback_intent(question)
        fallback = self._fallback_intent(question)
        if intent.get("operation") not in {
            "count", "average", "list", "group_count",
            "agent_resolved_most", "lowest_average_rating",
        }:
            intent = fallback
        if intent.get("operation") == "unsupported":
            raise ValueError(
                "I could not map that question to a supported ticket query. "
                "Try asking for a count, average, ticket list, agent ranking, or anomaly."
            )

        normalized = self._normalize_intent(intent)
        if fallback.get("operation") in {
            "count", "average", "list", "group_count",
            "agent_resolved_most", "lowest_average_rating",
        }:
            normalized["operation"] = fallback["operation"]
            if fallback.get("column"):
                normalized["column"] = fallback["column"]
            if fallback.get("filters"):
                filters = normalized["filters"]
                if "priority" in fallback["filters"]:
                    filters.pop("category", None)
                if "category" in fallback["filters"]:
                    filters.pop("priority", None)
                filters.update(fallback["filters"])
                normalized["filters"] = filters
            if fallback.get("limit"):
                normalized["limit"] = fallback["limit"]
            if fallback.get("month") is not None:
                normalized["month"] = fallback["month"]
            if "this month" in question.lower() or "current month" in question.lower():
                normalized["filters"].pop("created_after", None)
                normalized["filters"].pop("created_before", None)
        if (
            normalized.get("operation") == "agent_resolved_most"
            and re.search(r"\b(this|current) month\b", question, re.IGNORECASE)
            and not normalized.get("month")
        ):
            normalized["month"] = int(self.df["created_at"].max().month)
        result = self.analytics.execute(normalized)
        answer = self._render_answer(question, normalized, result)
        return {
            "question": question,
            "answer": answer,
            "intent": normalized,
            "result": result,
            "llm_provider": self.llm.active_provider,
        }

    def _process_anomaly_question(self, question: str) -> dict[str, Any]:
        q = question.lower()
        if "resolution" in q:
            anomaly_field = "resolution_time_outliers"
            anomaly_label = "resolution-time"
        elif "response" in q:
            anomaly_field = "response_time_outliers"
            anomaly_label = "response-time"
        else:
            anomaly_field = None
            anomaly_label = "ticket"

        result = self.anomalies.detect()
        if anomaly_field:
            rows = result[anomaly_field]
            start = end = None
            if "this week" in q or "this month" in q:
                latest_date = self.df["created_at"].max()
                if "this week" in q:
                    start = (latest_date - timedelta(days=latest_date.weekday())).normalize()
                else:
                    start = latest_date.replace(day=1).normalize()
                end = latest_date
                rows = [
                    row for row in rows
                    if start <= pd.Timestamp(row["created_at"]) <= end
                ]
            result = {
                "anomaly_type": anomaly_label,
                "count": len(rows),
                "reference_period": {
                    "start": start.isoformat() if start is not None else None,
                    "end": end.isoformat() if end is not None else None,
                    "basis": "latest dates available in the dataset" if start is not None else "entire dataset",
                },
                "anomalies": rows,
            }
            answer = f"Found {len(rows)} {anomaly_label} anomalies in the selected period."
        else:
            result["anomaly_type"] = "all"
            answer = (
                "Anomaly scan complete: "
                f"{result['counts']['unresolved_high_priority_over_24h']} high/critical unresolved tickets "
                "over 24 hours, "
                f"{result['counts']['resolution_time_outliers']} resolution-time outliers, and "
                f"{result['counts']['response_time_outliers']} response-time outliers."
            )
        return {
            "question": question,
            "answer": answer,
            "intent": {"operation": "anomalies", "field": anomaly_field},
            "result": result,
            "llm_provider": "rule_based_anomaly_detector",
        }

    def _normalize_intent(self, intent: dict[str, Any]) -> dict[str, Any]:
        normalized = dict(intent)
        normalized.setdefault("operation", "count")
        filters = normalized.get("filters")
        if not isinstance(filters, dict):
            filters = {}
        status_filter = filters.get("status")
        if isinstance(status_filter, str) and status_filter.lower() in {"unresolved", "not resolved"}:
            filters.pop("status")
            filters["unresolved"] = True
        for key, value in list(filters.items()):
            if key in {"cust_rating", "rating"}:
                filters["customer_rating"] = value
                del filters[key]
            if key in {"resp_time_hrs"}:
                filters["response_time_hrs"] = value
                del filters[key]
            if key in {"resol_time_hrs"}:
                filters["resolution_time_hrs"] = value
                del filters[key]
        normalized["filters"] = filters
        if normalized["operation"] == "average":
            field_aliases = {
                "rating": "customer_rating",
                "customer_rating": "customer_rating",
                "response": "response_time_hrs",
                "response_time": "response_time_hrs",
                "resolution": "resolution_time_hrs",
            }
            column = normalized.get("column") or normalized.get("field") or normalized.get("metric")
            normalized["column"] = field_aliases.get(column, column)
        return normalized

    def _fallback_intent(self, question: str) -> dict[str, Any]:
        q = question.lower()
        filters: dict[str, Any] = {}

        for value in ("critical", "high", "medium", "low"):
            if re.search(rf"\b{value}\b", q):
                filters["priority"] = value.title()
                break
        for value in ("billing", "technical", "general"):
            if re.search(rf"\b{value}\b", q):
                filters["category"] = value.title()
                break

        if "open" in q and "unresolved" not in q and "not resolved" not in q:
            filters["status"] = "Open"
        elif "unresolved" in q or "not resolved" in q:
            filters["unresolved"] = True
        elif "resolved" in q:
            filters["status"] = "Resolved"

        if "lowest average" in q and "rating" in q:
            return {"operation": "lowest_average_rating", "filters": filters}
        if "most tickets" in q or "resolved the most" in q:
            month_match = re.search(r"\b(january|february|march|april|may|june|july|august|september|october|november|december)\b", q)
            month = {"january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
                     "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12}
            selected_month = month.get(month_match.group(1)) if month_match else None
            if selected_month is None and ("this month" in q or "current month" in q):
                selected_month = int(self.df["created_at"].max().month)
            return {"operation": "agent_resolved_most", "month": selected_month, "filters": filters}

        hours_match = re.search(r"\b(?:within|in|after|over|more than)\s+(\d+(?:\.\d+)?)\s+hours?\b", q)
        if hours_match and ("not resolved" in q or "unresolved" in q) and "critical" in q:
            filters.pop("unresolved", None)
            filters["not_resolved_within_hrs"] = float(hours_match.group(1))

        if "lowest average" in q and "rating" in q:
            return {"operation": "lowest_average_rating", "filters": filters}
        if "average" in q or "avg" in q:
            if "rating" in q:
                return {"operation": "average", "column": "customer_rating", "filters": filters}
            if "response" in q:
                return {"operation": "average", "column": "response_time_hrs", "filters": filters}
            if "resolution" in q:
                return {"operation": "average", "column": "resolution_time_hrs", "filters": filters}
        if any(word in q for word in ("list", "show", "which", "tickets")) and "how many" not in q:
            if hours_match and "not_resolved_within_hrs" in filters:
                return {"operation": "list", "filters": filters, "limit": 50}
            return {"operation": "list", "filters": filters, "limit": 50}

        if any(word in q for word in ("how many", "count", "number of")):
            return {"operation": "count", "filters": filters}

        return {"operation": "unsupported", "filters": filters}

    @staticmethod
    def _render_answer(question: str, intent: dict[str, Any], result: dict[str, Any]) -> str:
        operation = intent["operation"]
        if operation == "count":
            return f"There are {result['count']} matching tickets."
        if operation == "average":
            value = result["value"]
            return "No matching values are available." if value is None else f"The average {result['field']} is {value}."
        if operation == "list":
            return f"Found {result['count']} matching tickets; showing up to {len(result['tickets'])}."
        if operation == "group_count":
            return f"Grouped matching tickets by {result['field']}."
        if operation == "agent_resolved_most":
            return f"The agent with the most resolved tickets is {result['agent_id']} with {result['count']} tickets."
        if operation == "lowest_average_rating":
            return f"The lowest average customer rating belongs to {result['agent_id']} at {result['average_rating']}."
        return "Query completed."
