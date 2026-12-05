import os

import pandas as pd
import requests
import streamlit as st


API_URL = os.getenv("SUPPORTIQ_API_URL", "http://localhost:8000")

st.set_page_config(page_title="Support Analytics", page_icon=":ticket:", layout="wide")
st.title("Support Analytics")


@st.cache_data(ttl=30)
def get_json(path: str):
    response = requests.get(f"{API_URL}{path}", timeout=10)
    response.raise_for_status()
    return response.json()


try:
    health = get_json("/health")
    stats = get_json("/stats")
    anomalies = get_json("/anomalies")
except Exception as exc:
    st.error(f"Cannot connect to the API at {API_URL}. Start it with `python run.py`.")
    st.stop()

if health["llm_provider"] == "none":
    st.warning(
        "No LLM is configured. Basic supported questions use the built-in parser; "
        "configure a Groq API key or start Ollama to enable LLM-based question understanding."
    )
elif health["last_query_provider"] == "deterministic_fallback":
    st.warning(
        "The configured LLM has not answered a query successfully yet. "
        "Check the API logs for provider or model errors."
    )

columns = st.columns(4)
metrics = [
    ("Total tickets", stats["total_tickets"]),
    ("Open", stats["open_tickets"]),
    ("Resolved", stats["resolved_tickets"]),
    ("Critical", stats["critical_tickets"]),
]
for column, (label, value) in zip(columns, metrics):
    column.metric(label, value)

tab1, tab2 = st.tabs(["Natural language query", "Anomalies"])

with tab1:
    question = st.text_input(
        "Ask about the ticket dataset",
        placeholder="How many critical tickets are unresolved?",
    )
    if st.button("Ask", type="primary") and question:
        response = requests.post(
            f"{API_URL}/query",
            json={"question": question},
            timeout=30,
        )
        if response.status_code == 200:
            data = response.json()
            st.success(data["answer"])
            result = data["result"]
            if "tickets" in result:
                st.dataframe(pd.DataFrame(result["tickets"]), use_container_width=True)
            else:
                st.json(result)
        else:
            st.error(response.text)

with tab2:
    st.subheader("Unresolved high/critical tickets older than 24 hours")
    overdue = anomalies["unresolved_high_priority_over_24h"]
    st.dataframe(pd.DataFrame(overdue), use_container_width=True)

    left, right = st.columns(2)
    with left:
        st.subheader("Resolution-time IQR outliers")
        st.dataframe(pd.DataFrame(anomalies["resolution_time_outliers"]), use_container_width=True)
    with right:
        st.subheader("Response-time IQR outliers")
        st.dataframe(pd.DataFrame(anomalies["response_time_outliers"]), use_container_width=True)
