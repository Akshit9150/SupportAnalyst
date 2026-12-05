# SupportAnalytics

SupportAnalytics is a local-first AI analytics system for the provided 500-row customer support ticket dataset.

## Features

- XLSX/CSV ingestion and schema validation
- Natural-language queries with structured LLM intent extraction
- Groq free-tier integration, with Ollama local-model fallback
- Deterministic fallback parser when no model is configured
- Rule-based unresolved High/Critical tickets older than 24 hours
- IQR anomaly detection for response and resolution times
- FastAPI REST API and Streamlit dashboard

## Architecture

```text
Streamlit UI -> FastAPI -> Query Processor -> Analytics Engine
                         \-> LLM Service (Groq or Ollama)
Excel/CSV -> Data Loader -> Clean Pandas DataFrame -> Anomaly Detector
```

The FastAPI and Streamlit processes use the same loaded dataset but remain independently replaceable.

## Setup

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
python run.py
```

Open the UI at `http://127.0.0.1:8501`. The API is at `http://127.0.0.1:8000`.

For API-only startup:

```powershell
python -m uvicorn backend.main:app --reload
```

The dataset is already copied to `data/support_tickets.xlsx`. The loader accepts CSV and Excel. To use a CSV, set `DATA_PATH=data/support_tickets.csv` in `.env` and place that file under `data/` (or set an absolute path).

## Free LLM setup

### Groq free tier

Copy `.env.example` to `.env`, add `GROQ_API_KEY`, and optionally change `GROQ_MODEL`.
The default model is `openai/gpt-oss-20b`.

### Ollama local model

Install Ollama, then run:

```powershell
ollama pull llama3.2
ollama serve
```

The service automatically detects Ollama. When neither provider is available, a tested deterministic fallback parser keeps count, filter, average, and agent queries working.

Check `/health` to see the active intent provider. `deterministic_fallback` means no LLM is currently answering questions; configure Groq or Ollama to meet the assessment's LLM requirement. The dashboard also displays this status.

For this historical dataset, phrases such as "this month" and "this week" refer to the latest month/week represented in the dataset, rather than the machine's current date.

## Example API queries

Health:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/health
```

Natural-language query:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/query -Method Post -ContentType 'application/json' -Body '{"question":"How many tickets are currently open?"}'
```

Example questions and outputs for the included dataset:

| Question | Example output |
|---|---|
| "How many tickets are currently open?" | There are **111** matching tickets. |
| "Which agent resolved the most tickets this month?" | **AGT-01**, with **16** resolved tickets (latest dataset month: March 2024). |
| "Show me all Critical tickets not resolved within 12 hours." | **34** matching tickets, returned as a ticket table. |
| "What is the average customer rating for Technical category tickets?" | The average rating is **3.74**. |
| "Are there any anomalies in resolution times this week?" | **5** resolution-time anomalies for the latest week present in the dataset. |

Anomalies:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/anomalies
```

## Tests

```powershell
pytest -q
```
## Screenshots
![Alt text description](homepage.png)
![Alt text description](HomepageResult.png)
![Alt text description](Anomalies.png)


## Known limitations

- The unresolved High/Critical-over-24-hours rule uses the system clock; because the supplied dataset is historical, many tickets are considered overdue relative to 2026.
- The IQR method is dataset-wide and does not group by category or priority.
- Groq/Ollama JSON parsing is validated by normalizing into supported operations; unsupported model output falls back safely.
- Natural-language coverage is broad for counts, averages, status/category/priority filters, ticket lists, and agent rankings, but not arbitrary ad hoc joins.
