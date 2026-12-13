from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path
from shutil import rmtree
from threading import Event, Thread
from uuid import UUID, uuid4
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .config import DATA, ROOT
from .db import connect, initialize
from .encoder import Encoder
from .media import inspect_video, InvalidVideo, MAX_BYTES
from .retrieval import search, universal
from .fusion import weights_for
from .ranker import Ranker
from .worker import run

encoder = Encoder()


@asynccontextmanager
async def lifespan(app):
    initialize()
    DATA.mkdir(parents=True, exist_ok=True)
    stop = Event()
    worker = Thread(target=run, args=(encoder, stop), daemon=True)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join()


app = FastAPI(title="InFrame", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:3000", "http://localhost:3000"],
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type", "Range"])


def enqueue(key, name, duration):
    with connect() as conn:
        conn.execute("INSERT INTO videos (id,name,duration) VALUES (%s,%s,%s)", (key, name, duration))


@app.post("/videos", status_code=202)
async def upload(request: Request, name: str = Query(min_length=1, max_length=240)):
    if Path(name).suffix.lower() != ".mp4" or request.headers.get("content-type") != "video/mp4":
        raise HTTPException(415, "Choose an H.264 MP4 file.")
    key = uuid4()
    directory = DATA / str(key)
    directory.mkdir()
    path = directory / "video.mp4"
    try:
        size = 0
        with path.open("xb") as dest:
            async for chunk in request.stream():
                size += len(chunk)
                if size > MAX_BYTES:
                    raise HTTPException(413, "Maximum file size is 512 MiB.")
                dest.write(chunk)
        duration = await run_in_threadpool(inspect_video, path)
        await run_in_threadpool(enqueue, key, Path(name).name, duration)
    except BaseException as exc:
        rmtree(directory)
        if isinstance(exc, InvalidVideo):
            raise HTTPException(422, str(exc)) from exc
        raise
    return {"id": key, "status": "queued"}


@app.get("/videos")
def library():
    with connect() as conn:
        return conn.execute("""SELECT id,name,duration,status,progress,error,
            (SELECT min(timestamp_ms) FROM frames WHERE video_id=v.id) AS thumbnail_ms,
            (SELECT jsonb_object_agg(mode, jsonb_build_object('status',state,'progress',j.progress,'error',j.error))
             FROM modality_jobs j WHERE j.video_id=v.id) AS modalities
            FROM videos v ORDER BY created_at DESC""").fetchall()


Mode = Literal["visual", "speech", "sound", "ocr"]


@app.post("/videos/{key}/retry/{mode}", status_code=202)
def retry(key: UUID, mode: Mode):
    with connect() as conn:
        if mode == "visual":
            result = conn.execute("""UPDATE videos SET status='queued',error=NULL
                                     WHERE id=%s AND status='failed'""", (key,))
        else:
            result = conn.execute("""UPDATE modality_jobs SET state='queued',error=NULL
                                     WHERE video_id=%s AND mode=%s AND state='failed'""", (key, mode))
        if not result.rowcount:
            raise HTTPException(409, "Only a failed indexing job can be retried.")
    return {"status": "queued"}


class SearchBody(BaseModel):
    mode: Literal["all", "visual", "speech", "sound", "ocr"] = "visual"
    weights: dict[Mode, float] | None = None
    ranking: Literal["rrf","learned"] = "rrf"
    exact: bool = False
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=12, ge=1, le=50)


def ranker_path():
    return Path(os.getenv("INFRAME_RANKER", ROOT / "evaluation" / "ranker.json"))


@app.get("/search/options")
def search_options():
    return {"learned": available_ranker() is not None}


def available_ranker():
    try:
        return Ranker.load(ranker_path())
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        return None


@app.post("/search")
def find(body: SearchBody):
    query = body.query.strip()
    if not query:
        raise HTTPException(422, "Enter a search query.")
    try:
        if body.mode == "all":
            try:
                weights = weights_for(body.weights)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            ranker = None
            if body.ranking == "learned":
                ranker = available_ranker()
            return universal(encoder, query, body.limit, weights, ranker)
        return search(encoder, query, body.limit, body.mode, body.exact)
    except OSError as exc:
        raise HTTPException(503, "Model unavailable. Check the local model download.") from exc


@app.get("/videos/{key}/play")
def play(key: UUID):
    return media_file(DATA / str(key) / "video.mp4", "video/mp4")


@app.get("/videos/{key}/frames/{ms}")
def thumbnail(key: UUID, ms: int):
    return media_file(DATA / str(key) / f"{ms}.jpg", "image/jpeg")


def media_file(path, mime):
    if not path.is_file():
        raise HTTPException(404, "Media unavailable.")
    return FileResponse(path, media_type=mime)


class SequenceBody(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    limit: int = Field(default=5, ge=1, le=20)
    depth: int = Field(default=25, ge=1, le=100)
    gap_penalty: float = Field(default=0.01, ge=0, le=1, allow_inf_nan=False)


@app.post("/sequence")
def sequence(body: SequenceBody):
    from .temporal import sequence_search
    try:
        return sequence_search(encoder, body.query, body.limit, body.depth, body.gap_penalty)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(503, "Local retrieval model unavailable.") from exc

class LanguageRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500, pattern=r"\S")


class Question(LanguageRequest):
    video_id: UUID


@app.post("/sequence/compile")
def interpret(body: LanguageRequest):
    from .local_llm import compile_query, InvalidGeneration, ModelUnavailable
    try:
        return compile_query(encoder, body.query)
    except InvalidGeneration as exc:
        raise HTTPException(422, str(exc)) from exc
    except ModelUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc


@app.post("/qa")
def question(body: Question):
    from .qa import answer
    from .local_llm import ModelUnavailable
    try:
        return answer(encoder, body.query, body.video_id)
    except ModelUnavailable as exc:
        logging.getLogger(__name__).exception("Local Ollama request failed during video QA")
        raise HTTPException(503, str(exc)) from exc
    except OSError as exc:
        logging.getLogger(__name__).exception("Local I/O failed during video QA")
        raise HTTPException(503, "Could not access local QA resources. Check the backend log for details.") from exc
