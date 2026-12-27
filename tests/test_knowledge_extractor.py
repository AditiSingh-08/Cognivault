"""Offline tests: a fake model stands in for Gemini. Run: pytest tests -q"""
import json
import os
import threading
import time
from types import SimpleNamespace

import pytest

from app.services import knowledge_extractor as new
from tests import legacy_knowledge_extractor as old


def answer_for(text):
    """Deterministic 'extraction' for a chunk of text."""
    topic = text.split()[0]
    return {
        "concepts": [
            {"name": "Neural Network", "description": "A model"},
            {"name": topic, "description": f"About {topic}"},
        ],
        "relationships": [
            {"source": topic, "target": "Neural Network", "relationship": "uses"}
        ],
    }


class Fake:
    def __init__(self, hook=None):
        self.hook = hook
        self.calls = 0
        self.lock = threading.Lock()

    def invoke(self, prompt):
        with self.lock:
            self.calls += 1
            number = self.calls
        if "DOCUMENT CHUNKS:" in prompt:
            items = json.loads(prompt.split("DOCUMENT CHUNKS:")[1])
            body = {"chunks": [
                {"chunk_id": i["chunk_id"], **answer_for(i["text"])}
                for i in items
            ]}
            texts = [i["text"] for i in items]
        else:
            text = prompt.split("DOCUMENT TEXT:")[1].strip()
            body, texts = answer_for(text), [text]
        if self.hook:
            body = self.hook(number, texts, body)
        return SimpleNamespace(content=json.dumps(body))


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in ("KG_PRIMARY_RPM", "KG_FALLBACK_RPM"):
        monkeypatch.setenv(name, "1000")
    monkeypatch.setattr(new, "_limiters", {})
    monkeypatch.setattr(old, "time", SimpleNamespace(sleep=lambda s: None))

    def install(hook=None):
        primary, fallback = Fake(hook), Fake(hook)
        models = {"primary": primary, "fallback": fallback}
        monkeypatch.setattr(new, "load_extraction_llm", lambda: models)
        return primary, fallback

    return install


def make_chunks(count=36):
    return [
        {"text": f"Topic{i} text", "metadata": {"source": "a.pdf", "page": i // 3}}
        for i in range(count)
    ]


def test_same_output_as_original_with_fewer_calls(setup, monkeypatch):
    primary, _ = setup()
    legacy = Fake()
    monkeypatch.setattr(
        old, "load_llm", lambda: {"primary": legacy, "fallback": legacy})
    chunks = make_chunks()

    assert new.extract_knowledge_from_chunks(chunks) == \
        old.extract_knowledge_from_chunks(chunks)
    assert legacy.calls == 36
    assert primary.calls == 9


def test_second_run_is_fully_cached_and_keeps_new_pages(setup):
    primary, _ = setup()
    new.extract_knowledge_from_chunks(make_chunks())
    moved = make_chunks()
    moved[0]["metadata"] = {"source": "b.pdf", "page": 99}
    graph = new.extract_knowledge_from_chunks(moved)

    assert primary.calls == 9
    assert {"source": "b.pdf", "page": 99} in graph["concepts"][0]["references"]


def test_missing_chunk_is_retried_alone(setup):
    seen = []

    def drop_one(number, texts, body):
        seen.append(len(texts))
        if len(texts) == 4:
            body["chunks"].pop()
        return body

    setup(drop_one)
    graph = new.extract_knowledge_from_chunks(make_chunks(4))

    assert seen == [4, 1]
    assert graph.missing_chunks == 0


def test_daily_quota_keeps_finished_work(setup, monkeypatch):
    monkeypatch.setenv("KG_MAX_CONCURRENCY", "1")

    def quota(number, texts, body):
        if number > 1:
            raise RuntimeError("429 RESOURCE_EXHAUSTED PerDay")
        return body

    primary, fallback = setup(quota)
    graph = new.extract_knowledge_from_chunks(make_chunks(12))

    assert graph.missing_chunks == 8
    assert len(graph["concepts"]) == 5
    assert primary.calls == 2 and fallback.calls == 0


def test_short_rate_limit_is_retried(setup):
    def limit_once(number, texts, body):
        if number == 1:
            raise RuntimeError("429 Too Many Requests. retry in 0.01s")
        return body

    primary, _ = setup(limit_once)
    graph = new.extract_knowledge_from_chunks(make_chunks(4))

    assert graph.missing_chunks == 0 and primary.calls == 2


def test_parse_error_mentioning_429_does_not_stop(setup, monkeypatch):
    def fail_parse(content, count):
        monkeypatch.setattr(new, "_parse_batch", original)
        raise ValueError("Expecting value: char 4290")

    original = new._parse_batch
    monkeypatch.setattr(new, "_parse_batch", fail_parse)
    setup()

    assert new.extract_knowledge_from_chunks(make_chunks(4)).missing_chunks == 0


def test_incomplete_graph_does_not_replace_complete_one(setup):
    setup()
    full = new.extract_knowledge_from_chunks(make_chunks(8))
    path = new.save_knowledge_graph("doc", full)
    partial = new._Graph(concepts=[], relationships=[])
    partial.missing_chunks = 8
    new.save_knowledge_graph("doc", partial)

    with open(path, encoding="utf-8") as file:
        assert json.load(file) == full


def test_duplicates_merge_and_ids_stay_unique():
    names = ["Real-Time System", "real time  system", "C++", "C#"]
    graph = new._merge(
        [{"text": "t", "metadata": {}}],
        {"t": {"concepts": [{"name": n} for n in names], "relationships": []}},
    )
    ids = [c["id"] for c in graph["concepts"]]

    assert len(ids) == 3 and len(set(ids)) == 3


def test_rate_limiter_blocks_at_rpm():
    limiter, stop = new.RateLimiter(), threading.Event()
    assert limiter.acquire(1, 0, 10, stop)
    threading.Timer(0.2, stop.set).start()
    assert not limiter.acquire(1, 0, 10, stop)


# --- cache invalidation ---

@pytest.mark.parametrize("change", [
    lambda m: m.setattr(new, "PROMPT_VERSION", "other"),
    lambda m: m.setattr(new, "PRIMARY_MODEL", "other-model"),
    lambda m: m.setenv("GEMINI_EXTRACTION_THINKING_LEVEL", "medium"),
    lambda m: m.setenv("KG_BATCH_SIZE", "2"),
])
def test_cache_is_invalidated_by_settings(setup, monkeypatch, change):
    primary, _ = setup()
    new.extract_knowledge_from_chunks(make_chunks(4))
    change(monkeypatch)
    before = primary.calls
    new.extract_knowledge_from_chunks(make_chunks(4))

    assert primary.calls > before


def failing(message):
    def hook(number, texts, body):
        raise RuntimeError(message)
    return hook


def test_changing_fallback_model_invalidates_its_results(setup, monkeypatch):
    primary, fallback = setup()
    primary.hook = failing("400 bad request")
    new.extract_knowledge_from_chunks(make_chunks(4))
    new.extract_knowledge_from_chunks(make_chunks(4))
    assert fallback.calls == 1  # cached

    monkeypatch.setattr(new, "FALLBACK_MODEL", "other-model")
    new.extract_knowledge_from_chunks(make_chunks(4))
    assert fallback.calls == 2


# --- failures and partial results ---

@pytest.mark.parametrize("message", ["403 PERMISSION_DENIED", "404 NOT_FOUND"])
def test_primary_model_error_uses_fallback(setup, message):
    primary, fallback = setup()
    primary.hook = failing(message)
    graph = new.extract_knowledge_from_chunks(make_chunks(4))

    assert graph.missing_chunks == 0 and fallback.calls == 1


def test_both_models_failing_reports_missing_chunks(setup):
    primary, fallback = setup(failing("400 bad request"))
    graph = new.extract_knowledge_from_chunks(make_chunks(4))

    assert graph == {"concepts": [], "relationships": []}
    assert graph.missing_chunks == 4
    assert primary.calls == 1 and fallback.calls == 1


def test_bad_api_key_stops_everything(setup, monkeypatch):
    monkeypatch.setenv("KG_MAX_CONCURRENCY", "1")
    primary, fallback = setup(failing("400 API key not valid"))
    new.extract_knowledge_from_chunks(make_chunks(12))

    assert primary.calls == 1 and fallback.calls == 0


def test_temporary_server_error_is_retried_once(setup, monkeypatch):
    monkeypatch.setattr(new, "TRANSIENT_DELAY", 0)

    def once(number, texts, body):
        if number == 1:
            raise RuntimeError("503 UNAVAILABLE")
        return body

    primary, fallback = setup(once)
    graph = new.extract_knowledge_from_chunks(make_chunks(4))

    assert graph.missing_chunks == 0
    assert primary.calls == 2 and fallback.calls == 0


def test_blank_chunk_is_not_counted_as_missing(setup):
    setup()
    chunks = make_chunks(4) + [{"text": "  ", "metadata": {}}]

    assert new.extract_knowledge_from_chunks(chunks).missing_chunks == 0


def test_partial_file_is_kept_out_of_graph_folder(setup):
    setup()
    new.save_knowledge_graph("doc", new.extract_knowledge_from_chunks(make_chunks(4)))
    partial = new._Graph(concepts=[], relationships=[])
    partial.missing_chunks = 1
    new.save_knowledge_graph("doc", partial)

    assert os.listdir(new.GRAPH_DIR) == ["doc.json"]
    assert os.listdir(new.PARTIAL_DIR) == ["doc.json"]


# --- concurrency and limits ---

def test_requests_run_concurrently_up_to_the_cap(setup, monkeypatch):
    monkeypatch.setenv("KG_BATCH_SIZE", "1")
    lock, active, peak = threading.Lock(), [0], [0]
    primary, _ = setup()
    plain = primary.invoke

    def slow(prompt):
        with lock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        time.sleep(0.05)
        with lock:
            active[0] -= 1
        return plain(prompt)

    primary.invoke = slow
    new.extract_knowledge_from_chunks(make_chunks(12))

    assert peak[0] == 3 and primary.calls == 12


@pytest.mark.parametrize("rpm, tpm, tokens", [(3, 0, 10), (0, 300, 100)])
def test_limits_hold_across_threads(rpm, tpm, tokens):
    limiter, stop, admitted = new.RateLimiter(), threading.Event(), []
    threads = [
        threading.Thread(target=lambda: admitted.append(
            limiter.acquire(rpm, tpm, tokens, stop)))
        for _ in range(8)
    ]
    for thread in threads:
        thread.start()
    time.sleep(0.2)
    stop.set()
    for thread in threads:
        thread.join()

    assert admitted.count(True) == 3


def test_token_estimate_includes_optional_output(monkeypatch):
    base = new._estimate_tokens("x" * 300, 4)
    monkeypatch.setenv("KG_OUTPUT_TOKENS_PER_CHUNK", "500")

    assert base == 100 and new._estimate_tokens("x" * 300, 4) == 2100


def test_group_over_tpm_is_split(setup, monkeypatch):
    size = new._estimate_tokens(new._build_prompt(["Topic0 text"] * 2), 2)
    monkeypatch.setenv("KG_PRIMARY_TPM", str(size + 5))
    monkeypatch.setattr(new, "WINDOW_SECONDS", 0.05)
    sizes = []

    def record(number, texts, body):
        sizes.append(len(texts))
        return body

    setup(record)
    new.extract_knowledge_from_chunks(make_chunks(4))

    assert max(sizes) <= 2 and sum(sizes) == 4


# --- completed versus incomplete ---

def incomplete_graph():
    graph = new._Graph(
        concepts=[{"id": str(i)} for i in range(100)], relationships=[])
    graph.missing_chunks = 1
    return graph


def test_incomplete_never_overwrites_complete_even_if_larger(setup):
    setup()
    full = new.extract_knowledge_from_chunks(make_chunks(4))
    path = new.save_knowledge_graph("doc", full)
    new.save_knowledge_graph("doc", incomplete_graph())

    with open(path, encoding="utf-8") as file:
        assert json.load(file) == full
    assert new.get_graph_status("doc") == "completed"


def test_first_incomplete_run_is_not_completed(setup):
    setup()
    path = new.save_knowledge_graph("doc", incomplete_graph())

    assert path.startswith(new.PARTIAL_DIR)
    assert new.get_graph_status("doc") == "incomplete"
    assert new.get_graph_status("other") == "not_found"


def test_retry_extracts_only_missing_chunks(setup, monkeypatch):
    monkeypatch.setenv("KG_MAX_CONCURRENCY", "1")
    sent = []

    def quota(number, texts, body):
        if number > 1:
            raise RuntimeError("429 RESOURCE_EXHAUSTED PerDay")
        return body

    setup(quota)
    first = new.extract_knowledge_from_chunks(make_chunks(12))
    new.save_knowledge_graph("doc", first)
    assert (first.missing_chunks, first.total_chunks) == (8, 12)

    def record(number, texts, body):
        sent.extend(texts)
        return body

    setup(record)
    second = new.extract_knowledge_from_chunks(make_chunks(12))
    new.save_knowledge_graph("doc", second)

    assert sent == [c["text"] for c in make_chunks(12)[4:]]
    assert second.missing_chunks == 0
    assert new.get_graph_status("doc") == "completed"
    assert os.listdir(new.PARTIAL_DIR) == []
