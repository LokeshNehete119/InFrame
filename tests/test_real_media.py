"""Opt-in acceptance checks with recorded narration, visible text and labeled field audio."""
import os
from fractions import Fraction
from pathlib import Path
import time
from uuid import uuid4
import wave

import av
import numpy as np
from psycopg import sql
from psycopg.conninfo import make_conninfo
import pytest


def sound_fixture(source, dog, rain, output):
    # Keep the first 20 s of actual footage. Give each known five-second recording
    # one ten-second search window by playing it twice.
    with av.open(str(source)) as video, av.open(str(output), "w") as out:
        track = out.add_stream_from_template(video.streams.video[0])
        audio = out.add_stream("aac", rate=44100)
        audio.layout = "mono"
        for packet in video.demux(video.streams.video[0]):
            if packet.dts is None:
                continue
            if packet.dts * packet.time_base >= 20:
                break
            packet.stream = track
            out.mux(packet)
        offset = 0
        for path in (dog, dog, rain, rain):
            with wave.open(str(path), "rb") as wav:
                assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (44100, 1, 2)
                while raw := wav.readframes(1024):
                    frame = av.AudioFrame.from_ndarray(np.frombuffer(raw, dtype="<i2").reshape(1,-1),
                                                       format="s16", layout="mono")
                    frame.sample_rate = 44100
                    frame.time_base = Fraction(1, 44100)
                    frame.pts = offset
                    offset += frame.samples
                    out.mux(audio.encode(frame))
        out.mux(audio.encode())


@pytest.fixture(scope="module")
def recorded_library(tmp_path_factory):
    source_dir = os.getenv("INFRAME_EVAL_MEDIA")
    if not source_dir:
        pytest.skip("set INFRAME_EVAL_MEDIA to the recorded fixture directory")
    from fastapi.testclient import TestClient
    from backend import api, worker, db

    source_dir = Path(source_dir)
    temp = tmp_path_factory.mktemp("recorded")
    film = source_dir / "wai-captions.mp4"
    events = temp / "field-audio.mp4"
    sound_fixture(film, source_dir / "dog.wav", source_dir / "rain.wav", events)
    schema = "recorded_" + uuid4().hex
    with db.connect() as admin, pytest.MonkeyPatch.context() as patch:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            patch.setattr(db, "DSN", make_conninfo(db.DSN, options=f"-c search_path={schema},public"))
            for module in (api, worker):
                patch.setattr(module, "DATA", temp / "library")
            with TestClient(api.app) as client:
                for path in (film, events):
                    result = client.post("/videos", params={"name":path.name}, content=path.read_bytes(),
                                         headers={"content-type":"video/mp4"})
                    assert result.status_code == 202
                deadline = time.monotonic() + 300
                while time.monotonic() < deadline:
                    rows = client.get("/videos").json()
                    states = [stage["status"] for row in rows for stage in row["modalities"].values()]
                    assert "failed" not in states, rows
                    if states == ["ready"] * 6:
                        break
                    time.sleep(.5)
                else:
                    pytest.fail(str(rows))
                yield client
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


@pytest.mark.parametrize("mode,exact,query,filename,start,end", [
    ("speech", True, "accessible", "wai-captions.mp4", 21000, 25000),
    ("speech", False, "watching movies in noisy places", "wai-captions.mp4", 24000, 30000),
    ("ocr", False, "more information on Video Captions", "wai-captions.mp4", 39000, 47000),
    ("sound", False, "a dog barking", "field-audio.mp4", 0, 0),
    ("sound", False, "rain falling", "field-audio.mp4", 10000, 10000),
])
def test_recorded_evidence(recorded_library, mode, exact, query, filename, start, end):
    client = recorded_library
    result = client.post("/search", json={"mode":mode, "exact":exact, "query":query})
    assert result.status_code == 200
    hits = result.json()
    assert hits, query
    first = hits[0]
    assert first["name"] == filename and start <= first["timestamp_ms"] <= end, hits[:3]
    assert first["modality"] == mode and first["evidence"]
    key = first["video_id"]
    assert client.get(f"/videos/{key}/frames/{first['thumbnail_ms']}").status_code == 200
    assert client.get(f"/videos/{key}/play", headers={"Range":"bytes=0-15"}).status_code == 206


def test_all_search_contract(recorded_library, tmp_path, monkeypatch):
    client = recorded_library
    body = {"mode":"all","query":"Video Captions","limit":5}
    response = client.post("/search",json=body)
    assert response.status_code == 200
    hits = response.json()
    assert 0 < len(hits) <= 5
    assert any(len(h["contributions"]) > 1 for h in hits)
    assert all(h["score"] is None and h["items"] for h in hits)
    ocr_only = client.post("/search",json={**body,"weights":{"visual":0,"sound":0,"speech":0}}).json()
    assert ocr_only and all(list(h["contributions"]) == ["ocr"] for h in ocr_only)
    assert client.post("/search",json={**body,"weights":{"ocr":-1}}).status_code == 422
    if client.get("/search/options").json()["learned"]:
        response = client.post("/search", json={**body,"ranking":"learned"})
        assert response.status_code == 200
        learned = response.json()
        assert learned and all(h["items"] and h["contributions"] for h in learned)
        scores = [h["rerank_score"] for h in learned]
        assert scores == sorted(scores,reverse=True)
    artifact = tmp_path / "ranker.json"
    monkeypatch.setenv("INFRAME_RANKER", str(artifact))
    for content in (None, "{}"):
        if content:
            artifact.write_text(content)
        assert not client.get("/search/options").json()["learned"]
        fallback = client.post("/search",json={**body,"ranking":"learned"})
        assert fallback.status_code == 200 and fallback.json() == hits


def test_sequence_recorded(recorded_library):
    client = recorded_library
    response = client.post("/sequence",json={"query":'speech:"accessible" BEFORE ocr:"more information on Video Captions"'})
    assert response.status_code == 200
    result = response.json()
    assert result["matches"] and result["branches"][0]["edges"] > 0
    for match in result["matches"]:
        a,b = match["events"]
        assert a["video_id"] == b["video_id"] and a["end_ms"] <= b["timestamp_ms"]
    assert client.post("/sequence",json={"query":"bad"}).status_code == 422


def test_sequence_phrase_and_abstention(recorded_library):
    def result(event):
        response = recorded_library.post("/sequence", json={
            "query": event + ' BEFORE ocr:"more information on Video Captions"'
        })
        assert response.status_code == 200
        return response.json()

    match = result('phrase:"MAKE VIDEOS ACCESSIBLE"')["matches"][0]["events"][0]
    assert "make videos accessible" in match["evidence"].lower()
    assert match["modality"] == "speech" and match["score"] is None
    for event in ('phrase:"ccessible"', 'phrase:".*"', 'sound:"a ringing telephone"'):
        rejected = result(event)
        assert rejected["matches"] == []
        assert rejected["branches"][0]["status"] == "empty_layer"


@pytest.mark.skipif(os.getenv("INFRAME_GENAI") != "1", reason="requires the local Ollama model")
def test_qa_recorded_citation_and_playback(recorded_library):
    client = recorded_library
    film = next(v for v in client.get("/videos").json() if v["name"] == "wai-captions.mp4")
    response = client.post("/qa", json={"video_id":film["id"], "query":"What do captions make accessible?"})
    assert response.status_code == 200
    result = response.json()
    assert not result["abstained"] and "videos" in result["answer"].lower()
    hit, = result["citations"]
    assert hit["video_id"] == film["id"] and hit["modality"] == "speech"
    assert 21000 <= hit["timestamp_ms"] < 25000 and hit["end_ms"] > hit["timestamp_ms"]
    assert client.get(f"/videos/{film['id']}/play", headers={"range":"bytes=0-15"}).status_code == 206
