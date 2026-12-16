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
    monkeypatch.setattr(qa, "search", lambda *args, **kwargs: [])
    result = client.post("/qa",json={"video_id":str(row["video_id"]), "query":"Which animal is visible?"}).json()
    assert result["abstained"] and result["citations"] == []


def test_abstain_when_generated_answer_changes_source(monkeypatch):
    monkeypatch.setattr(qa, "retrieve", lambda *args: [{"modality":"speech","evidence":"The platform is blue."}])
    monkeypatch.setattr(qa, "generate", lambda *args: qa.Support(supported=False) if args[-1] is qa.Support else qa.Selection(source=1, answer="The platform is red."))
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
    result = client.post("/qa", json={"video_id":str(uuid4()), "query":"Which store is mentioned?"})
    assert result.json()["abstained"] and calls[0] == "speech" and "ocr" in calls

def test_summary_skips_empty_intervals_and_preserves_citations(monkeypatch):
    rows = [dict(timestamp_ms=t, end_ms=t+900, evidence="fragment." if i == 1 else f"The film explains topic {i}.", modality="speech")
            for i, t in enumerate([0, 10000, 20000])]
    monkeypatch.setattr(qa, "timeline", lambda key, mode: rows if mode == "speech" else [])
    def choose(encoder, prompt, content, schema):
        return schema(points=[{"source":1,"topic":"topic 0"},{"source":2,"topic":"topic 2"}])
    monkeypatch.setattr(qa, "generate", choose)
    result = client.post("/summary", json={"video_id": str(uuid4())}).json()
    assert [b["citations"][0]["timestamp_ms"] for b in result["bullets"]] == [0, 20000]


def test_paraphrase_needs_verbatim_anchor(monkeypatch):
    row = dict(modality="speech", evidence="The train leaves at noon.")
    def generate(encoder, prompt, content, schema):
        if schema is qa.Support:
            return qa.Support(supported=True)
        return qa.Selection(source=1, answer="Departure is at midday.")
    monkeypatch.setattr(qa, "generate", generate)
    result = qa.select(None, "When does it leave?", [row])
    assert result["answer"] == "Departure is at midday."
    assert result["citations"][0]["evidence"] == row["evidence"]


def test_missing_detail_is_an_abstention_even_with_a_source(monkeypatch):
    def generate(*args):
        assert args[-1] is qa.Selection
        return qa.Selection(source=1, answer="No number is provided in the given excerpts.")
    monkeypatch.setattr(qa, "generate", generate)
    result = qa.select(None, "What is the number?", [{"modality": "speech", "evidence": "Welcome!"}])
    assert result["abstained"] and not result["citations"]


def test_summary_preserves_both_halves_of_a_statement():
    first = dict(evidence="The flight takes", timestamp_ms=120, end_ms=700, modality="speech")
    second = dict(evidence="15 minutes. Next topic.", timestamp_ms=700, end_ms=1500, modality="speech")
    assert qa.summary_sources([first, second], []) == [
        ("The flight takes 15 minutes.", [first, second]), ("Next topic.", [second])]


def test_list_qa_validates_phrases_and_keeps_distinct_sources(monkeypatch):
    rows = [
        dict(modality="ocr", evidence="12 weeks", timestamp_ms=2750),
        dict(modality="speech", evidence="We start with two days.", timestamp_ms=2500),
    ]
    def generate(encoder, prompt, content, schema):
        if schema is qa.Support:
            return schema(supported=True)
        return schema(items=[dict(source=i, phrase=s) for i,s in [
            (1, "12 weeks"), (2, "two days"), (2, "TWO days"), (1, "99 weeks")]])
    monkeypatch.setattr(qa, "generate", generate)
    result = qa.select(None, "What durations are listed?", rows)
    assert result["answer"] == "two days, 12 weeks"
    assert [c["timestamp_ms"] for c in result["citations"]] == [2500,2750]


def test_summary_uses_one_call_and_withholds_noisy_ocr(monkeypatch):
    speech = [
        dict(timestamp_ms=t, end_ms=t+500, modality="speech", evidence=s)
        for t,s in [(0, "The film explains a useful technique."), (5000, "is a stray fragment."),
                    (10000, "The film explains a useful technique!"), (15000, "We finish by reviewing the results.")]
    ]
    ocr = [dict(timestamp_ms=5500, end_ms=None, modality="ocr", evidence="@WATER_MARK XYZ")]
    monkeypatch.setattr(qa, "timeline", lambda key, mode: speech if mode=="speech" else ocr)
    calls = []
    def choose(encoder, prompt, content, schema):
        calls.append(content)
        assert "fragment" not in content and "WATER" not in content
        assert content.count("useful technique") == 1
        return schema(points=[{"source":1,"topic":"useful technique"},{"source":2,"topic":"reviewing results"}])
    monkeypatch.setattr(qa, "generate", choose)
    assert len(qa.summarize(None, uuid4())["bullets"]) == 2
    assert len(calls) == 1


def test_durations_reuse_simultaneous_ocr_without_inventing_an_onset(monkeypatch):
    speech = dict(modality="speech", evidence="Six hours, eight hours.", timestamp_ms=1000, end_ms=3400)
    screen = dict(modality="ocr", evidence="EIGHT HOURS", timestamp_ms=2500, end_ms=None)
    def generate(encoder, prompt, content, schema):
        if schema is qa.Support:
            return schema(supported=True)
        return schema(items=[dict(source=1, phrase=p) for p in ("six hours","eight hours")])
    monkeypatch.setattr(qa, "generate", generate)
    result = qa.select(None, "Which durations are mentioned?", [speech, screen])
    assert result["citations"] == [speech, screen]


def test_plural_subject_with_predicate_uses_ordinary_qa():
    assert not qa.LIST_QUERY.search("What colors need sufficient contrast?")
    assert qa.LIST_QUERY.search("Which ingredients are mentioned?")
    assert qa.LIST_QUERY.search("List the ingredients.")


def test_summary_draft_is_never_returned_as_a_fact(monkeypatch):
    rows = [dict(timestamp_ms=t, end_ms=t+400, modality="speech", evidence=s) for t,s in [
        (0,"The hikers study the mountain map."),
        (1000,"The return trip takes two hours."),
        (19000,"Everyone arrives home before sunset.")]]
    monkeypatch.setattr(qa,"timeline",lambda key,mode: rows if mode=="speech" else [])
    def choose(encoder,prompt,content,schema):
        return schema(points=[{"topic":"Mountain map and an invented compass", "source":1},
                              {"topic":"Return trip takes two hours", "source":1}])
    monkeypatch.setattr(qa,"generate",choose)
    result = qa.summarize(None,uuid4())
    assert [b["answer"] for b in result["bullets"]] == [r["evidence"] for r in rows[:2]]
    assert [b["citations"] for b in result["bullets"]] == [[rows[0]], [rows[1]]]
