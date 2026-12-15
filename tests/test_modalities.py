import os
from pathlib import Path
import time
from uuid import uuid4

import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo
from test_media import clip
from backend.audio import NoAudio, windows


def test_missing_audio(clip):
    with pytest.raises(NoAudio):
        list(windows(clip, 16000, 30))


@pytest.mark.skipif(os.getenv("INFRAME_INTEGRATION") != "1", reason="requires local models and pgvector")
def test_upgrade_and_retry(clip, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from backend import api, db, worker

    schema = "upgrade_test_" + uuid4().hex
    key = uuid4()

    def wait_for(client, mode, state):
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            row = client.get("/videos").json()[0]
            if row["modalities"][mode]["status"] == state:
                return row
            time.sleep(.2)
        pytest.fail(str(row))

    with db.connect() as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            monkeypatch.setattr(db, "DSN", make_conninfo(db.DSN, options=f"-c search_path={schema},public"))
            for module in (api, worker):
                monkeypatch.setattr(module, "DATA", tmp_path)
            directory = tmp_path / str(key)
            directory.mkdir()
            (directory / "video.mp4").write_bytes(clip.read_bytes())
            with db.connect() as conn:
                conn.execute(Path(db.__file__).with_name("schema.sql").read_text())
                conn.execute("INSERT INTO videos(id,name,duration,status,progress) VALUES (%s,'legacy',4,'ready',100)", (key,))
                legacy = str([1] + [0] * 511)
                conn.execute("INSERT INTO frames VALUES (%s,0,%s::vector)", (key, legacy))
                fingerprint = conn.execute("SELECT md5(embedding::text) AS hash FROM frames").fetchone()
            db.initialize()
            db.initialize()
            with monkeypatch.context() as mp:
                mp.setenv("INFRAME_OCR_DETECTOR", "missing-detector-for-test.onnx")
                with TestClient(api.app) as client:
                    assert wait_for(client, "ocr", "failed")["status"] == "ready"
                    wait_for(client, "speech", "no_audio")
                    wait_for(client, "sound", "no_audio")
                    assert client.post(f"/videos/{key}/retry/visual").status_code == 409
                    assert client.post("/search", json={"query":"100%","mode":"ocr"}).json() == []
            with TestClient(api.app) as client:
                assert client.post(f"/videos/{key}/retry/ocr").status_code == 202
                wait_for(client, "ocr", "ready")
            with db.connect() as conn:
                assert conn.execute("SELECT md5(embedding::text) AS hash FROM frames").fetchall() == [fingerprint]
                assert conn.execute("SELECT count(*) AS n FROM modality_jobs").fetchone()["n"] == 3
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
