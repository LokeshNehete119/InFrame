"""Opt-in real CPU, DB, decoder, worker and HTTP integration test."""
import os
import time
from uuid import uuid4

import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from test_media import clip  # shared four-second encoded fixture

pytestmark = pytest.mark.skipif(os.getenv("INFRAME_INTEGRATION") != "1", reason="requires CLIP and pgvector")


def test_pipeline(clip, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from backend import api, db, worker

    schema = "inframe_test_" + uuid4().hex
    with db.connect() as admin:
        admin.execute("CREATE EXTENSION IF NOT EXISTS vector")
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            monkeypatch.setattr(db, "DSN", make_conninfo(db.DSN, options=f"-c search_path={schema},public"))
            for module in (api, worker):
                monkeypatch.setattr(module, "DATA", tmp_path / "media")
            with TestClient(api.app) as client:
                headers = {"Content-Type": "video/mp4"}
                url = "/videos?name=colors.mp4"
                assert client.post(url, content=b"garbage", headers=headers).status_code == 422
                assert list(api.DATA.iterdir()) == []
                assert client.post(url, content=b"wrong").status_code == 415
                assert client.post("/search", json={"query": "   "}).status_code == 422
                response = client.post(url, content=clip.read_bytes(), headers=headers)
                assert response.status_code == 202, response.text
                key = response.json()["id"]
                deadline = time.monotonic() + 180
                while time.monotonic() < deadline:
                    video = client.get("/videos").json()[0]
                    if video["status"] in ("failed", "ready"):
                        break
                    time.sleep(0.25)
                assert (video["status"], video["progress"]) == ("ready", 100), video
                for color, ms in [("blue", 2000), ("red", 0)]:
                    hits = client.post("/search", json={"query": f"a solid {color} screen"}).json()
                    assert hits[0]["video_id"] == key
                    assert hits[0]["timestamp_ms"] == ms, hits
                    assert hits[0]["score"] > hits[1]["score"]
                    thumb = client.get(f"/videos/{key}/frames/{ms}")
                    assert thumb.content.startswith(b"\xff\xd8")
                played = client.get(f"/videos/{key}/play", headers={"Range": "bytes=0-15"})
                assert played.status_code == 206 and played.content == clip.read_bytes()[:16]
            # Recreate the durable state at an interrupted index write.
            with db.connect() as conn:
                conn.execute("UPDATE videos SET status='processing', progress=50 WHERE id=%s", (key,))
                missing = uuid4()
                conn.execute("INSERT INTO videos(id,name,duration) VALUES (%s,'missing.mp4',1)", (missing,))
            with TestClient(api.app) as client:
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    rows = {row["id"]: row for row in client.get("/videos").json()}
                    if rows[str(missing)]["status"] == "failed":
                        break
                    time.sleep(0.25)
                assert rows[key]["status"] == "ready"
                assert rows[str(missing)]["error"]
                hits = client.post("/search", json={"query": "blue"}).json()
                assert len(hits) == 2 and all(hit["video_id"] == key for hit in hits)
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))

def test_delete_during_indexing(clip, tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from fastapi.testclient import TestClient
    from backend import api, db, worker

    schema = "delete_test_" + uuid4().hex
    entered, resume = Event(), Event()
    original_samples = worker.samples

    def paused_samples(path):
        entered.set()
        assert resume.wait(20)
        yield from original_samples(path)

    monkeypatch.setattr(worker, "samples", paused_samples)
    monkeypatch.setattr(api.encoder, "encode", lambda **kwargs: [0.01] * 512)
    for module in (api, worker):
        monkeypatch.setattr(module, "DATA", tmp_path / "library")
    with db.connect() as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            monkeypatch.setattr(db, "DSN", make_conninfo(db.DSN, options=f"-c search_path={schema},public"))
            with TestClient(api.app) as client, ThreadPoolExecutor(1) as pool:
                def upload(name):
                    response = client.post("/videos", params={"name":name}, content=clip.read_bytes(),
                                           headers={"Content-Type":"video/mp4"})
                    assert response.status_code == 202
                    return response.json()["id"]

                active = upload("active.mp4")
                assert entered.wait(10)
                other = upload("keep.mp4")
                queued = upload("queued.mp4")
                with monkeypatch.context() as patch:
                    def fail_cleanup(directory):
                        (directory / "video.mp4").unlink()
                        raise PermissionError("simulated locked directory")
                    patch.setattr(api, "rmtree", fail_cleanup)
                    assert client.delete("/videos/" + queued).status_code == 503
                    assert queued in {v["id"] for v in client.get("/videos").json()}
                assert client.delete("/videos/" + queued).is_success
                deletion = pool.submit(client.delete, "/videos/" + active)
                try:
                    time.sleep(.2)
                    assert not deletion.done()
                finally:
                    resume.set()
                assert deletion.result(timeout=20).is_success
                assert client.delete("/videos/" + active).is_success
                assert [v["id"] for v in client.get("/videos").json()] == [other]
                assert client.get("/videos/" + other + "/play").content == clip.read_bytes()
                for key in (active, queued):
                    assert not (api.DATA / key).exists()
                    with db.connect() as conn:
                        for table in ("frames","modality_jobs","ocr_frames","sound_windows","speech_segments"):
                            assert not conn.execute(sql.SQL("SELECT 1 FROM {} WHERE video_id=%s").format(
                                sql.Identifier(table)), (key,)).fetchone()
        finally:
            resume.set()
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
