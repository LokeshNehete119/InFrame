"""Offline Phase 5 pilot. Run with .cache/charades as the argument."""
import json
from pathlib import Path
import sys
from threading import Thread, Event
from time import perf_counter
from uuid import uuid5, NAMESPACE_URL

import psutil
import httpx
from fastapi.testclient import TestClient

from backend.local_llm import MODEL
from backend.api import app
from backend import api, worker
from backend.evaluate import indexed

FILM = "wai-captions.mp4"
FIELD = "field-audio.mp4"
COMPILE = [
    "Find a dog barking followed by the sound of rain.",
    "Find the title EXIT on screen while a whistle sounds.",
    "Find a red bicycle within five seconds after someone says the exact word hello.",
    "Find a cat asleep.",
    "Find a person opening a door, then a bell ringing, then someone saying goodbye.",
]
ADDITIONAL = [
    "Show me an applause sound after the word FINISH appears on screen.",
    "Find a visible green bus and a horn sounding in the same video, in either order.",
    "Find either the on-screen word START followed by cheering, or the on-screen word STOP followed by silence.",
    "Find a sneeze followed within 1.5 seconds by someone saying the exact words bless you.",
]
QUESTIONS = [
    (FILM, "What do captions make accessible?"),
    (FILM, "Where does the end card say to visit for more information on Video Captions?"),
    (FILM, "What is the narrator's bank account number?"),
    (FILM, "In which year were video captions invented?"),
    (FIELD, "Which animal is barking in the soundtrack?"),
]


def probe(client, route, payload):
    stopped = Event()
    peak = 0
    allocated = 0
    servers = [psutil.Process(c.pid) for c in psutil.net_connections(kind="tcp")
               if c.laddr.port == 11434 and c.status == psutil.CONN_LISTEN and c.pid]
    def sample():
        nonlocal peak, allocated
        with httpx.Client(trust_env=False, timeout=1) as http:
            while not stopped.is_set():
                processes = {psutil.Process(), *servers}
                for server in servers:
                    processes.update(server.children(recursive=True))
                rss = 0
                for proc in processes:
                    try:
                        rss += proc.memory_info().rss
                    except psutil.NoSuchProcess:
                        pass
                peak = max(peak, rss)
                try:
                    for model in http.get("http://127.0.0.1:11434/api/ps").json()["models"]:
                        if model["name"] == MODEL:
                            allocated = max(allocated, model["size"])
                except httpx.HTTPError:
                    pass
                stopped.wait(.1)
    thread = Thread(target=sample)
    thread.start()
    start = perf_counter()
    try:
        response = client.post(route, json=payload)
    finally:
        stopped.set()
        thread.join()
    print(json.dumps(dict(request=payload["query"], status=response.status_code, result=response.json(),
                          seconds=round(perf_counter()-start,2), peak_mib=round(peak/2**20),
                          ollama_model_mib=round(allocated/2**20))), flush=True)
    return response


def main(root):
    # indexed() performs migration/indexing. Do not start the application worker here.
    client = TestClient(app)
    with indexed([root/FILM, root/FIELD], filenames=True, report=False):
        for i, prompt in enumerate(COMPILE):
            response = probe(client, "/sequence/compile", {"query": prompt})
            if i == 0 and response.is_success:
                matches = client.post("/sequence", json=response.json()).json()["matches"]
                print("compiled sequence execution:", [[e["name"], e["timestamp_ms"]] for e in matches[0]["events"]]
                      if matches else [], flush=True)
        expected = [
            ("speech", 21000, 25300, "videos"),
            ("ocr", 39000, 48000, "w3.org/wai/perspectives"),
            None, None, None,
        ]
        supported = abstained = 0
        for (name, question), target in zip(QUESTIONS, expected, strict=True):
            key = str(uuid5(NAMESPACE_URL, "inframe-eval/"+name))
            response = probe(client, "/qa", {"query": question, "video_id": key})
            if response.is_success:
                result = response.json()
                verify_citations(client, result, key)
                if target is None:
                    abstained += result["abstained"] and not result["citations"]
                elif result["citations"]:
                    hit, = result["citations"]
                    mode, lo, hi, text = target
                    supported += (not result["abstained"] and hit["modality"] == mode
                                  and lo <= hit["timestamp_ms"] < hi and text in result["answer"].lower())
        print(f"Reference-supported answers {supported}/2; correct abstentions {abstained}/3.",flush=True)


def verify_citations(client, result, key):
    from backend.db import connect
    tables = {"speech": "speech_segments", "ocr": "ocr_frames"}
    for citation in result["citations"]:
        table = tables[citation["modality"]]
        assert citation["video_id"] == key
        with connect() as conn:
            row = conn.execute(f"SELECT * FROM {table} WHERE video_id=%s AND timestamp_ms=%s",
                               (key, citation["timestamp_ms"])).fetchone()
        assert row and row.get("end_ms") == citation["end_ms"]
        assert result["answer"] in citation["evidence"] and citation["evidence"] in row["evidence"]
        original = api.DATA
        try:
            api.DATA = worker.DATA
            response = client.get(f"/videos/{key}/play", headers={"Range":"bytes=0-15"})
            assert response.status_code == 206 and len(response.content) == 16
        finally:
            api.DATA = original


if __name__ == "__main__":
    if sys.argv[1:] == ["--additional-queries"]:
        for prompt in ADDITIONAL:
            probe(TestClient(app), "/sequence/compile", {"query":prompt})
    else:
        main(Path(sys.argv[1]))
