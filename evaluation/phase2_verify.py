"""Replay the OCR acceptance queries through FastAPI in an isolated copy of one video index."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from backend import api, db
from backend.rebuild_ocr import rebuild
from evaluation.phase2_score import EDIT


def queries(client):
    hits = {}
    for query in EDIT:
        response = client.post("/search", json={"mode": "ocr", "query": query})
        response.raise_for_status()
        hits[query] = [row["timestamp_ms"] for row in response.json()]
    return hits


def verify(video_id, directory):
    schema_name = "ocr_trial_" + uuid4().hex
    schema = sql.Identifier(schema_name)
    with db.connect() as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        try:
            for name in ("videos", "modality_jobs", "ocr_frames", "frames"):
                table = sql.Identifier(name)
                target = sql.SQL("{}.{}").format(schema, table)
                admin.execute(sql.SQL("CREATE TABLE {} (LIKE public.{} INCLUDING ALL)").format(target, table))
                key = sql.Identifier("id" if name == "videos" else "video_id")
                admin.execute(sql.SQL("INSERT INTO {} SELECT * FROM public.{} WHERE {}=%s").format(target, table, key),
                              (video_id,))
            dsn = make_conninfo(db.DSN, options=f"-c search_path={schema.as_string(admin)},public")
            with patch.object(db, "DSN", dsn):
                with db.connect() as check:
                    assert check.execute("SELECT current_schema() AS s").fetchone()["s"] == schema_name
                # No lifespan: leave the production worker and media files alone.
                client = TestClient(api.app)
                before = queries(client)
                rebuild(video_id, directory)
                assert queries(client) == before
                rebuild(video_id, directory, apply=True)
                print(json.dumps({"before":before, "after":queries(client)}, indent=2))
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video_id", type=UUID)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    verify(args.video_id, args.directory)
