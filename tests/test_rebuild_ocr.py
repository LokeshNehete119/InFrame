import hashlib
import json
from uuid import uuid4

import pytest

from backend import rebuild_ocr


@pytest.mark.parametrize("rapid", [False, True])
def test_rebuild_requires_complete_frames_and_matching_original(tmp_path, monkeypatch, rapid):
    key = uuid4()
    video = tmp_path / str(key)
    video.mkdir()
    original = b"original"
    (video / "video.mp4").write_bytes(original)
    monkeypatch.setattr(rebuild_ocr, "DATA", tmp_path)
    manifest = {"dense": [10, 20, 510], "hybrid": [10], "source_sha256": hashlib.sha256(original).hexdigest()}
    (tmp_path / "groups.json").write_text(json.dumps(manifest))
    records = tmp_path / ("rapid.jsonl" if rapid else "paddle.jsonl")
    records.write_text('[10, "caption", 1, 0]\n')
    with pytest.raises(ValueError, match="Incomplete"):
        rebuild_ocr.staged_rows(key, tmp_path, rapid)
    with records.open("a") as stream:
        if not rapid:
            stream.write('[20, "", 1, 0]\n')
        stream.write('[510, "", 1, 0]\n')
    assert rebuild_ocr.staged_rows(key, tmp_path, rapid) == [(key, 10, "caption")]
    (video / "video.mp4").write_bytes(b"other")
    with pytest.raises(ValueError, match="different original"):
        rebuild_ocr.staged_rows(key, tmp_path, rapid)
