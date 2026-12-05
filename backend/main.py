from contextlib import asynccontextmanager
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .anomaly_detector import AnomalyDetector
from .analytics import AnalyticsEngine
from .data_loader import load_tickets
from .query_processor import QueryProcessor


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
configured_data_path = Path(os.getenv("DATA_PATH", "data/support_tickets.xlsx"))
DATA_PATH = configured_data_path if configured_data_path.is_absolute() else ROOT / configured_data_path
df = None
analytics = None
anomalies = None
processor = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global df, analytics, anomalies, processor
    try:
        df = load_tickets(DATA_PATH)
        analytics = AnalyticsEngine(df)
        anomalies = AnomalyDetector(df)
        processor = QueryProcessor(df)
    except Exception as exc:
        raise RuntimeError(f"Failed to initialize ticket system: {exc}") from exc
    yield


app = FastAPI(title="SupportIQ", version="1.0.0", lifespan=lifespan)


class QueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class QueryResponse(BaseModel):
    question: str
    answer: str
    intent: dict
    result: dict
    llm_provider: str


@app.get("/health")
def health():
    return {
        "status": "ok",
        "ticket_count": len(df),
        "llm_provider": processor.llm.provider,
        "last_query_provider": processor.llm.active_provider,
    }


@app.get("/stats")
def stats():
    return analytics.summary()


@app.post("/query", response_model=QueryResponse)
def query(request: QueryRequest):
    try:
        return processor.process(request.question)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to answer query: {exc}") from exc


@app.get("/anomalies")
def anomaly_detection():
    return anomalies.detect()
