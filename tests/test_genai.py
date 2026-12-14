from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from backend import api, local_llm, qa

client = TestClient(api.app)


@pytest.mark.parametrize("error,detail", [
    (local_llm.ModelUnavailable("Check Ollama"), "Check Ollama"),
    (OSError("private resource path"), "local QA resources"),
])
def test_qa_reports_failing_service(monkeypatch, caplog, error, detail):
    def unavailable(*args):
        raise error

    monkeypatch.setattr(qa, "answer", unavailable)
    response = client.post("/qa", json={"video_id": str(uuid4()), "query": "What was said?"})
    assert response.status_code == 503
    assert detail in response.json()["detail"]
    assert "private resource path" not in response.text
    assert any(record.exc_info for record in caplog.records)


@pytest.mark.parametrize("source,abstained", [(0, True), (2, True), (1, False)])
def test_citation_resolved_from_scoped_evidence(monkeypatch, source, abstained):
    video = uuid4()
    row = dict(video_id=str(video), modality="speech", timestamp_ms=1230, end_ms=3310, evidence="The train leaves at noon.")
    def retrieve(encoder, question, key):
        assert key == video
        return [row]
    monkeypatch.setattr(qa, "retrieve", retrieve)
    monkeypatch.setattr(qa, "generate", lambda *args: qa.Support(supported=True)
                        if args[-1] is qa.Support else qa.Selection(source=source,answer="noon"))
    response = client.post("/qa", json={"video_id": str(video), "query": "When does it leave?"})
    assert response.status_code == 200
    result = response.json()
    assert result["abstained"] is abstained
    assert result["citations"] == ([] if abstained else [row])
    if not abstained:
        assert result["answer"] == "noon"


def test_visual_and_sound_only_abstain(monkeypatch):
    row = dict(video_id=uuid4(), timestamp_ms=1000, end_ms=None, evidence=None, modality="visual")
    monkeypatch.setattr(qa, "candidates", lambda *args: {"visual":[row],"sound":[dict(row, modality="sound", evidence="Audio excerpt",end_ms=3000)]})
    monkeypatch.setattr(qa, "search", lambda *args, **kwargs: [])
    result = client.post("/qa",json={"video_id":str(row["video_id"]), "query":"Which animal is visible?"}).json()
    assert result["abstained"] and result["citations"] == []


def test_abstain_when_generated_answer_changes_source(monkeypatch):
    monkeypatch.setattr(qa, "retrieve", lambda *args: [{"modality":"speech","evidence":"The platform is blue."}])
    monkeypatch.setattr(qa, "generate", lambda *args: qa.Selection(source=1, answer="The platform is red."))
    response = client.post("/qa", json={"video_id":str(uuid4()), "query":"What color is the platform?"})
    assert response.json()["abstained"] and response.json()["citations"] == []


def test_abstain_when_genuine_quote_does_not_answer_question(monkeypatch):
    row = {"modality":"speech","evidence":"The platform is blue."}
    monkeypatch.setattr(qa, "retrieve", lambda *args: [row])
    monkeypatch.setattr(qa, "generate", lambda *args: qa.Support(supported=False)
                        if args[-1] is qa.Support else qa.Selection(source=1, answer="blue"))
    response = client.post("/qa", json={"video_id":str(uuid4()), "query":"When does the train leave?"})
    assert response.json()["abstained"] and response.json()["citations"] == []


def test_empty_text_skips_context_encoders(monkeypatch):
    calls = []
    def search(encoder, question, limit, mode, **options):
        calls.append(mode)
        return []
    monkeypatch.setattr(qa, "search", search)
    monkeypatch.setattr(qa, "candidates", lambda *args: pytest.fail("unnecessary context inference"))
    result = client.post("/qa", json={"video_id":str(uuid4()), "query":"Which store is mentioned?"})
    assert result.json()["abstained"] and calls[0] == "speech" and "ocr" in calls
