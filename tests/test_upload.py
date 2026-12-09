from fastapi.testclient import TestClient
from backend import api


def test_upload_limits_and_cleanup(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "DATA", tmp_path)
    monkeypatch.setattr(api, "MAX_BYTES", 8)
    client = TestClient(api.app)
    headers = {"content-type": "video/mp4"}
    assert client.post("/videos?name=clip.mp4", headers=headers, content=b"x" * 9).status_code == 413
    assert client.post("/videos?name=clip.mp4", headers=headers, content=b"x").status_code == 422
    assert client.post("/videos?name=clip.txt", headers=headers, content=b"x").status_code == 415
    assert list(tmp_path.iterdir()) == []


def test_query_limits():
    client = TestClient(api.app)
    for body in [{"query": " "}, {"query": ""}, {"query": "test", "limit": 51}]:
        assert client.post("/search", json=body).status_code == 422
