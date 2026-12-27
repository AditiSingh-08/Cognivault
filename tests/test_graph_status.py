"""API status flow. Needs: pip install pytest httpx"""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import document_routes as routes
from app.services import knowledge_extractor as kg

DOC = "a" * 32


def graph(missing, total=4):
    result = kg._Graph(
        concepts=[{"id": "x", "name": "X", "description": "", "references": []}],
        relationships=[])
    result.missing_chunks, result.total_chunks = missing, total
    return result


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    routes.running_jobs.clear()
    app = FastAPI()
    app.include_router(routes.router, prefix="/documents")
    return TestClient(app)


def extraction_returns(monkeypatch, result):
    monkeypatch.setattr(
        routes, "extract_knowledge_from_chunks", lambda chunks: result)


def status(client):
    return client.get(f"/documents/{DOC}/knowledge-graph").json()


def retry(client):
    return client.post(f"/documents/{DOC}/knowledge-graph/retry")


def upload_done(monkeypatch, result):
    routes.save_chunks(DOC, [{"text": "t", "metadata": {"page": 1}}])
    extraction_returns(monkeypatch, result)
    routes.start_job(DOC)
    routes.process_knowledge_graph(DOC, [])


def test_incomplete_then_retry_then_completed(client, monkeypatch):
    upload_done(monkeypatch, graph(3))
    body = status(client)
    assert body["status"] == "incomplete"
    assert (body["missing_chunks"], body["total_chunks"]) == (3, 4)
    assert body["retry_available"] and body["concepts"]

    extraction_returns(monkeypatch, graph(0))
    assert retry(client).json()["status"] == "processing"
    body = status(client)
    assert body["status"] == "completed" and not body["retry_available"]
    assert retry(client).status_code == 409


def test_completed_survives_a_later_incomplete_run(client, monkeypatch):
    upload_done(monkeypatch, graph(0))
    kg.save_knowledge_graph(DOC, graph(2))
    assert status(client)["status"] == "completed"


def test_processing_blocks_a_second_retry(client, monkeypatch):
    routes.save_chunks(DOC, [])
    routes.start_job(DOC)
    assert status(client)["status"] == "processing"
    assert retry(client).status_code == 409


def test_crash_is_reported_as_failed(client, monkeypatch):
    def boom(chunks):
        raise RuntimeError("boom")

    routes.save_chunks(DOC, [])
    monkeypatch.setattr(routes, "extract_knowledge_from_chunks", boom)
    routes.start_job(DOC)
    routes.process_knowledge_graph(DOC, [])

    assert status(client)["status"] == "failed"
    assert not routes.running_jobs


def test_unknown_document(client):
    assert client.get(f"/documents/{DOC}/knowledge-graph").status_code == 404
    assert retry(client).status_code == 404
