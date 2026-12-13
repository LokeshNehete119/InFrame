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


def test_compile_requires_parser_valid_output(monkeypatch):
    plan = local_llm.Plan(events=[{"mode":"ocr","text":"EXIT"},{"mode":"visual","text":"door opens"}],
                          links=[{"op":"OR"}])
    monkeypatch.setattr(local_llm, "generate", lambda *args: plan)
    assert client.post("/sequence/compile", json={"query":"EXIT or door opens"}).status_code == 422


def test_compilation_escapes_literals_and_preserves_boundary(monkeypatch):
    plan = local_llm.Plan(events=[{"mode":"phrase","text":'Say "go"'},{"mode":"visual","text":"door opens"}],
                          links=[{"op":"BEFORE","gap":"125 milliseconds"}])
    monkeypatch.setattr(local_llm, "generate", lambda *args: plan)
    response = client.post("/sequence/compile", json={"query":'Say "go" then the door opens within 125 milliseconds'})
    assert response.status_code == 200
    from backend.temporal import parse
    chain, = parse(response.json()["query"])
    assert chain.events[0].text == 'Say "go"'
    assert chain.links[0].bound_ms == 125


@pytest.mark.parametrize("gap,request_text", [("5 seconds","bell then door"), ("","bell then door within 5 seconds")])
def test_reject_changed_time_bound(gap, request_text):
    plan = local_llm.Plan(events=[{"mode":"sound","text":"bell"},{"mode":"visual","text":"door"}],
                          links=[{"op":"BEFORE","gap":gap}])
    with pytest.raises(local_llm.InvalidGeneration):
        local_llm.render(plan, request_text)


def test_ground_direction_from_original_event_order():
    assert local_llm.explicit_relation("bell after light","light","bell","AFTER") == "BEFORE"
    assert local_llm.explicit_relation("bell then light","bell","light","OVERLAPS") == "BEFORE"
    assert local_llm.explicit_relation("bell after bell","bell","bell","AFTER") == "AFTER"


def test_compiler_rejects_silently_dropped_alternative():
    plan = local_llm.Plan(events=[{"mode":"sound","text":"bell"},{"mode":"sound","text":"rain"}],
                          links=[{"op":"BEFORE"}])
    with pytest.raises(local_llm.InvalidGeneration, match="alternative"):
        local_llm.render(plan, "bell before rain or music before silence")

def test_compile_model_unavailable(monkeypatch):
    def unavailable(*args):
        raise local_llm.ModelUnavailable("Local model unavailable")
    monkeypatch.setattr(local_llm, "generate", unavailable)
    assert client.post("/sequence/compile", json={"query": "door then bell"}).status_code == 503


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


@pytest.mark.parametrize("request_text,expected", [
    ('Find seeing a door and hearing rain in either order.', 'visual:"a door" AND sound:"rain"'),
    ('Find the on-screen word START then hearing cheers or the on-screen word STOP before hearing silence.',
     'ocr:"START" BEFORE sound:"cheers" OR ocr:"STOP" BEFORE sound:"silence"'),
    ('Find hearing a sneeze followed within 1.5 seconds by someone saying the exact words bless you.',
     'sound:"a sneeze" BEFORE WITHIN 1.5 SECONDS phrase:"bless you"'),
    ('Find hearing a bell then seeing a light within .125 seconds.',
     'sound:"a bell" BEFORE WITHIN 0.125 SECONDS visual:"a light"'),
    ('Find someone saying the exact phrase "wait 2 seconds or go" and hearing wind in either order.',
     'phrase:"wait 2 seconds or go" AND sound:"wind"'),
])
def test_explicit_compiler_through_api(request_text, expected):
    response = client.post("/sequence/compile", json={"query":request_text})
    assert response.status_code == 200, response.text
    assert response.json()["query"] == expected


def test_empty_text_skips_context_encoders(monkeypatch):
    calls = []
    def search(encoder, question, limit, mode, **options):
        calls.append(mode)
        return []
    monkeypatch.setattr(qa, "search", search)
    monkeypatch.setattr(qa, "candidates", lambda *args: pytest.fail("unnecessary context inference"))
    result = client.post("/qa", json={"video_id":str(uuid4()), "query":"Which store is mentioned?"})
    assert result.json()["abstained"] and calls[0] == "speech" and "ocr" in calls
