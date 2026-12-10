# InFrame

Search local H.264 MP4 videos by what appears, what someone says, what a sound resembles, or which words appear on screen. Choose a mode, enter a query and click a result to play the original at the evidence timestamp.

## Windows setup and Phase 1 upgrade

Use 64-bit Windows, Python 3.13, uv, Node.js 24 and Docker Desktop with Linux containers. Run backend commands from the repository root. Keep the original PostgreSQL volume, `data` directory and CLIP model when upgrading. Stop the previous app processes before starting the updated build. Existing Phase 1 environments can skip the virtual environment creation line.

```powershell
uv venv --python 3.13 .venv
uv pip sync requirements-windows.txt
winget install --id UB-Mannheim.TesseractOCR --exact --version 5.4.0.20240606
.\.venv\Scripts\python -m backend.download
docker compose up -d --wait db
.\.venv\Scripts\python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

The downloader accepts individual model names, for example `python -m backend.download whisper speech sound` in the activated environment. Setup downloads the pinned weights once. PyAV supplies FFmpeg decoding and resampling. Tesseract needs English language data. Set `TESSERACT_CMD` to the executable path for a nonstandard installation. Inference runs locally on CPU with the network disconnected.

In another terminal, from the repository root:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open [InFrame](http://127.0.0.1:3000). The API applies its additive migration at startup and queues three new jobs per existing video. Existing visual results remain available during backfill. New uploads accept H.264 MP4, up to 512 MiB, one hour and 4K frame area. H.264 8-bit 4:2:0 with AAC is suitable for browser playback.

## Searching and retrying

| Mode | Example | What to look for |
| --- | --- | --- |
| All | rocket launch | Fused moments, source contributions and individually playable evidence |
| Visual | a cyclist crossing a bridge | A sampled frame and its timestamp |
| Speech | watching movies in noisy places | A related transcript segment, its time range and cosine score |
| Speech with **Exact phrase** | accessible | Literal case-insensitive text inside one transcript segment |
| Sound | rain falling | A playable audio interval, representative thumbnail and cosine score |
| On-screen Text | more information | A sampled frame and the words Tesseract recognized |

The library shows progress for each modality. If a stage fails, correct the reported issue and choose **Retry** next to that stage. Completed samples and other modalities remain available. An absent audio track shows **No audio**. A silent audio track or a video with no detected speech can finish with empty results. Sound search does not generate captions. Listen to the returned interval when judging its relevance.

In **All**, expand **Evidence** to inspect the ranked frames, transcript segments, recognized text and audio windows for a moment. Click an evidence timestamp to seek. **Modality weights** accepts values from 0 to 100. The default is 1 for each source, and 0 disables a source. Scores are ranking signals. Check the evidence when a query might have no relevant moments.

## Unified retrieval evaluation

After preparing the recorded test fixtures below, run the explicit media setup once with network access. Measurement and inference use local files. The labeled corpus includes Charades-STA moment annotations, W3C subtitle and end-card references, and labeled ESC-50 audio intervals. Derived footage shares a split with its parent.

```powershell
.\.venv\Scripts\python evaluation/prepare.py .cache .cache/charades
.\.venv\Scripts\python -m backend.ranking_eval evaluate evaluation/phase3.json --media .cache/charades --k 5
.\.venv\Scripts\python -m backend.benchmark_search "rocket launch" "birds chirping"
```

For your own library, copy the JSON manifest format in `evaluation/phase3.json`. List unique indexed filenames, assign source groups and train/test splits, and start with an empty judgments list. Run `python -m backend.ranking_eval label judgments.json` to enter reviewed queries and intervals. Run `evaluate judgments.json` without `--media` to use the indexed library. With enough human labels, run `train judgments.json --ranker ranker.json`, then `evaluate judgments.json --ranker ranker.json`.

In **All**, the **Ranking** selector defaults to reciprocal rank fusion. Choose **Learned reranker** to reorder the same evidence clusters using the fitted linear model. The API accepts `"ranking":"learned"`. The default artifact location is `evaluation/ranker.json`. Set `INFRAME_RANKER` to use a different local JSON artifact. Reload the page after installing a model. If the learned artifact is missing or invalid, All search automatically uses RRF and the ranking options endpoint reports learned ranking as unavailable.

To reproduce the fit in a disposable database schema, prepare the held-out fixtures above, then run the commands below. The first command downloads ten additional annotated videos. Training and evaluation run offline. Use a fresh output filename for a new fit.

```powershell
.\.venv\Scripts\python evaluation/prepare_training.py .cache/charades .cache/training.json
.\.venv\Scripts\python -m backend.ranking_eval train .cache/training.json --media .cache/charades --ranker .cache/reproduced-ranker.json
.\.venv\Scripts\python -m backend.ranking_eval evaluate .cache/training.json --media .cache/charades --ranker .cache/reproduced-ranker.json
```

## Tests and performance

From the repository root:

```powershell
.\.venv\Scripts\python -m pytest -q
$env:INFRAME_INTEGRATION = "1"
.\.venv\Scripts\python -m pytest -q
```

To enable the recorded-media acceptance tests, prepare the following files once. The test combines real footage and two labeled field recordings in a temporary library.

```powershell
New-Item -ItemType Directory -Force .cache | Out-Null
Invoke-WebRequest https://media.w3.org/wai/perspective-videos/video-captions.mp4 -OutFile .cache/wai-captions.mp4
Invoke-WebRequest https://raw.githubusercontent.com/karolpiczak/ESC-50/master/audio/1-100032-A-0.wav -OutFile .cache/dog.wav
Invoke-WebRequest https://raw.githubusercontent.com/karolpiczak/ESC-50/master/audio/1-17367-A-10.wav -OutFile .cache/rain.wav
$env:INFRAME_INTEGRATION = "1"
$env:INFRAME_EVAL_MEDIA = (Resolve-Path .cache).Path
$env:HF_HUB_OFFLINE = "1"
.\.venv\Scripts\python -m pytest -q --durations=4
cd frontend
npm.cmd run build
```

Measure other footage from the repository root. The evaluator copies the supplied videos into a temporary library, uses the production processing and search functions, prints JSON lines, and removes its schema on completion.

```powershell
.\.venv\Scripts\python -m backend.evaluate .cache/wai-captions.mp4 --query speech "watching movies in noisy places" --query ocr "Video Captions"
```

See [EVALUATION.md](EVALUATION.md) for observed rankings, indexing time, latency, peak working set and limitations. The integration tests use a disposable schema under the configured database user.

## Operation

- Browse [local API documentation](http://127.0.0.1:8000/docs). `POST /search` accepts `query`, `limit`, `mode` and `exact`. The API default is visual for Phase 1 compatibility; the UI starts in All. Wire values are `all`, `visual`, `speech`, `sound` and `ocr`. Example request: `{"query":"rocket launch","mode":"all","weights":{"speech":2,"ocr":0.5},"ranking":"rrf"}`.
- `POST /videos?name=example.mp4` accepts a binary body with content type `video/mp4`. `GET /videos` lists status and per-modality errors. `POST /videos/{id}/retry/{mode}` requeues a failed stage.
- The database uses loopback port 55432. Back up the PostgreSQL volume and `data/<UUID>/` directories together. `docker compose stop` preserves the volume. Weights reside in `models/<revision>/`.
- Override `DATABASE_URL` or `INFRAME_DATA` for an alternate library. Set `NEXT_PUBLIC_API_URL` before starting or building Next.js for a different API origin. The API allows the local port-3000 browser origins. Use a single Uvicorn process and bind services to loopback. The default credentials and unauthenticated media routes are intended for one user.
- Read [ARCHITECTURE.md](ARCHITECTURE.md) for timestamp alignment, memory policy, model spaces and recovery, and [AGENTS.md](AGENTS.md) for contributor conventions.

## Sequence search

Select **Sequence**, choose a modality and description for each event, and choose how consecutive events relate. Add events for longer paths. The optional maximum gap is in seconds, inclusive. **Edit query / OR alternatives** opens the structured expression. Returning to the builder restores its rows. Select a timestamp in the result list to play that event.

```text
speech:"accessible" BEFORE WITHIN 20 SECONDS ocr:"Video Captions"
sound:"rain" AFTER sound:"barking"
visual:"door" AND sound:"bell" BEFORE speech:"welcome"
speech:"music" OVERLAPS sound:"music" OR visual:"bird" BEFORE visual:"tree"
```

`POST /sequence` accepts a JSON body with `query`, optional `depth` (candidates per event, default 25), `limit` (paths, default 5), and `gap_penalty` (score cost per second, default 0.01). Each OR alternative must be a complete chain. Each link constrains the two events immediately beside it. AND requires both in the same video in either order. WITHIN used alone means unordered maximum gap. An empty layer and a disconnected graph produce separate diagnostic statuses. Dense semantic retrieval can return irrelevant candidates even when the graph constraints are satisfied.

For exact dialogue in a sequence, select **Speech · exact phrase**, or enter `phrase:"make videos accessible" BEFORE ocr:"more information"`. The phrase must appear in one transcript segment and is case-insensitive. Use **speech** for semantic matches. Sequence search can return zero results when evidence for a required event is too weak. Each timestamp shows the event's rank and its cosine, RRF score or literal-match indicator. Click the timestamp to inspect the original footage.

## Local query interpretation and video questions

Install Ollama for Windows and start its local server. From the repository root, update the Python environment and download the language model once.

```powershell
uv pip sync requirements-windows.txt --python .venv/Scripts/python.exe
ollama pull qwen2.5:3b
ollama list
```

The tested Ollama model ID is 357c53fb659c (Q4_K_M). The API contacts Ollama on loopback port 11434. Restart the FastAPI and frontend processes after upgrading. Existing indexes require no migration. In **Sequence**, describe two or more events, click **Interpret query**, review the editable expression, then click **Find sequences**. In **Ask a video**, select a video and enter a question. A supported answer quotes a transcript or OCR excerpt and includes a button that seeks to its source. Review the interpreted modalities and time bounds before running a sequence. If interpretation fails, the structured builder remains available. Questions that need the model to see a color, identify a face or hear a sound can go unanswered.

`POST /sequence/compile` accepts `{"query":"Find barking followed by rain sounds"}` and returns an editable `query` accepted by `POST /sequence`. `POST /qa` accepts a video UUID in `video_id` and a question in `query`. Its response includes `abstained`, `answer` and `citations` with integer millisecond timestamps. Both features run locally. A 503 during generation means to check the local service and installed model. Model setup: [Ollama for Windows](https://ollama.com/download/windows).

## Phase 5.1 sequence queries

In **Sequence**, try “Find a visible green bus and a horn sounding in either order”, or “Find hearing a shutter followed within 0.375 seconds by seeing a flash”. For alternatives, describe both complete sequences, for example “Find either the on-screen word START before hearing cheering, or the on-screen word STOP before hearing silence”. Quotation marks preserve words such as “or” inside a title or spoken phrase. Review the returned expression and run it with the existing solver.

For visual questions, **Ask a video** can cite relevant speech or on-screen text. The SmolVLM CPU trial produced unsupported claims on all four unanswerable frame questions. The app therefore keeps that model outside the answer pipeline. [Measurements and offline reproduction](EVALUATION.md)
