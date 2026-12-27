
"""All communication with the FastAPI backend."""

import os
import time

import requests
import streamlit as st


API_URL = os.getenv(
    "COGNIVAULT_API_URL",
    "http://127.0.0.1:8000"
).rstrip("/")

UPLOAD_URL = f"{API_URL}/documents/upload"
ASK_URL = f"{API_URL}/documents/ask"
HEALTH_URL = f"{API_URL}/health"

HEALTH_TTL = 10


def _set_backend(ok):
    st.session_state.backend = {
        "ok": ok,
        "at": time.time()
    }


def check_health(force=False):
    state = st.session_state.get("backend")

    if (
        not force
        and state
        and time.time() - state["at"] < HEALTH_TTL
    ):
        return state["ok"]

    try:
        response = requests.get(
            HEALTH_URL,
            timeout=2
        )

        body = (
            response.json()
            if response.status_code == 200
            else {}
        )

        ok = (
            isinstance(body, dict)
            and body.get("status") == "healthy"
        )

    except (
        requests.exceptions.RequestException,
        ValueError
    ):
        ok = False

    _set_backend(ok)

    return ok


def _format_detail(detail):
    if isinstance(detail, str):
        return detail

    if isinstance(detail, list):
        return "; ".join(
            str(item.get("msg", item))
            if isinstance(item, dict)
            else str(item)
            for item in detail
        )

    return str(detail)


def _call(method, url, **kwargs):
    """Return (JSON response, None) or (None, readable error)."""

    try:
        response = requests.request(
            method,
            url,
            **kwargs
        )

    except requests.exceptions.ConnectionError:
        _set_backend(False)

        return None, (
            "Could not connect to Cognivault API. "
            "Start the backend using "
            "`uvicorn app.main:app --reload`."
        )

    except requests.exceptions.Timeout:
        return None, (
            "The request timed out. "
            "The server may be busy. Please try again."
        )

    except requests.exceptions.RequestException as exc:
        return None, f"Network error: {exc}"

    _set_backend(True)

    try:
        body = response.json()

    except ValueError:
        body = None

    if response.status_code != 200:

        if isinstance(body, dict) and body.get("detail"):
            return None, _format_detail(body["detail"])

        snippet = (
            (response.text or "").strip()[:200]
            or "no details"
        )

        return None, (
            f"The API returned status "
            f"{response.status_code} ({snippet})."
        )

    if not isinstance(body, dict):
        return None, (
            "The API sent an unexpected response. "
            "Expected a JSON object."
        )

    return body, None


def upload_pdf(uploaded_file):

    files = {
        "file": (
            uploaded_file.name,
            uploaded_file.getvalue(),
            "application/pdf"
        )
    }

    data, error = _call(
        "POST",
        UPLOAD_URL,
        files=files,
        timeout=300
    )

    if error:
        return None, error

    data.setdefault(
        "filename",
        uploaded_file.name
    )

    return data, None


def clean_sources(raw):
    """Extract unique filename and page references."""

    sources = []

    for item in raw if isinstance(raw, list) else []:

        if (
            not isinstance(item, dict)
            or item.get("filename") is None
        ):
            continue

        source = {
            "filename": str(item["filename"]),
            "page": item.get("page", "?")
        }

        text = item.get("text") or item.get("excerpt")

        if isinstance(text, str) and text.strip():
            source["text"] = text.strip()

        if source not in sources:
            sources.append(source)

    return sources


def ask_question(question, document_name):

    data, error = _call(
        "POST",
        ASK_URL,
        timeout=120,
        json={
            "question": question,
            "document_name": document_name
        }
    )

    if error:
        return None, error

    answer = data.get("answer")

    if not isinstance(answer, str) or not answer.strip():
        return None, (
            "The API responded but did not include an answer."
        )

    return {
        "answer": answer,
        "sources": clean_sources(
            data.get("sources")
        )
    }, None


def fetch_graph(document_id):
    """
    Fetch the actual knowledge graph for an uploaded document.

    document_id comes from the PDF upload API response.
    """

    if not document_id:
        return None, (
            "No document ID available. "
            "Please upload a document first."
        )

    graph_url = (
        f"{API_URL}/documents/"
        f"{document_id}/knowledge-graph"
    )

    data, error = _call(
        "GET",
        graph_url,
        timeout=30
    )

    if error:
        return None, error

    concepts = data.get("concepts", [])
    relationships = data.get("relationships", [])

    if not isinstance(concepts, list):
        return None, "Invalid concepts data received from API."

    if not isinstance(relationships, list):
        return None, "Invalid relationships data received from API."

    return {
        "document_id": document_id,
        # Never assume "completed" if the backend does not say so.
        "status": data.get("status", "unknown"),
        "concepts": concepts,
        "relationships": relationships,
        "missing_chunks": data.get("missing_chunks", 0),
        "total_chunks": data.get("total_chunks", 0),
        "retry_available": bool(data.get("retry_available"))
    }, None


def retry_graph(document_id):
    """Ask the backend to extract the missing chunks."""

    return _call(
        "POST",
        f"{API_URL}/documents/{document_id}/knowledge-graph/retry",
        timeout=30
    )
