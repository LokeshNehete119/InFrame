# InFrame architecture

InFrame is a single-user, local-first video search engine. Four independent indexes share a video UUID and the original playback timeline. The All view searches across them. Each individual index can also be queried directly.

## Unified moments and ranking

For a request for K results, retrieve up to max(50, 3K) candidates from each enabled index. Each source retains its own ordering. All uses semantic speech and literal OCR. A readiness and row check skips empty sources before model loading. Search executes serially on CPU. An LRU cache holds up to 128 (model, query) vectors in memory. Every request still queries PostgreSQL, so an upload that finishes between two identical searches can appear immediately. Model revisions are fixed for the lifetime of the process.

Group candidates separately per video. Process point observations first, taking the strongest weighted reciprocal ranks as fixed anchors. A frame can join a point anchor within 2,200 ms, allowing for the two-second sampler and slight timestamp jitter. An audio interval can join a point anchor only when it contains the point, using half-open interval boundaries. If several anchors qualify, the closest midpoint wins among point anchors. Interval-only anchors use positive temporal overlap and interval IoU. A candidate joins one cluster. Leaving the anchor fixed bounds chains of adjacent frames. Nearby distinct events can still merge, and a long event can produce several moments.

For each cluster, sum **weight / (60 + best source rank)** once per contributing modality. Ranks start at one. The application fixes all four weights at one. Offline comparisons can disable a source. The constant 60 is a baseline setting. Repeated frames retain their individual evidence times without adding extra votes. An OCR literal match earns one OCR vote even when its text was misrecognized. A cosine score participates only in ordering its own modality. RRF has no abstention threshold, so populated neural indexes can return candidates for an irrelevant query.

The response gives the anchor's seek time, a contribution map and the original evidence items, including source ranks, scores, timestamps, nullable interval ends and text. Selecting an evidence item seeks to that observation. The interval end is null for a visual or OCR frame. RRF sorts ties by video UUID and timestamp. This is a read-only query-layer change and existing indexes require no migration or re-embedding.

### Offline supervised ranking

A scikit-learn logistic regression can reorder the same bounded candidates. Its features are reciprocal ranks and raw cosine values in separate columns for each modality, the number of modalities, and the number of best-evidence pairs that intersect in time. Missing values use zero alongside the corresponding rank feature. The serving artifact stores linear coefficients, feature order and training provenance in JSON. Its decision score is used only for ordering; RRF breaks ties. The baseline remains the default.

The labeling CLI records a reviewer's query and relevant intervals after review of the entire selected split. A negative query has an explicit empty target list. A published human-checked annotation can instead specify one reviewed video. Candidates still compete across the training corpus at retrieval time; only candidates from that reviewed video are eligible as supervised examples. This prevents unreviewed videos from being labeled negative. A corpus preparation step omits queries with annotations beyond the playable file duration.

Assign all versions derived from the same footage to one source group. SQL restricts the candidate corpus to the split before ranking. Validation rejects groups crossing splits and refuses evaluation when a ranker's training groups or filenames overlap the test corpus. The training gate requires 20 human-reviewed training queries, positive targets in three source groups, at least 20 positive and 20 negative candidate moments, and a separate judged test split. These minimum counts do not establish statistical adequacy. Offline training retrieves queries in modality batches to amortize CPU model switches. Learned ranking remains available for offline evaluation.

## From upload to playback

1. Next.js streams an H.264 MP4 to FastAPI. The server counts bytes, checks the first video stream with FFmpeg through PyAV, decodes a frame, and saves the original under a generated UUID. A database transaction creates the visual job and queues the other three modalities.
2. One background thread owns a PostgreSQL session advisory lock. It processes one stage at a time, prioritizing queued visual jobs to preserve the Phase 1 workflow. The frontend polls progress every 1.6 seconds.
3. The worker commits evidence, its time on the original media timeline, and its progress. Each completed modality becomes independently searchable. The highest scoring frame in a visual search can be available while speech indexing is still underway.
4. Search returns the evidence timestamp and, for audio, the end of the interval. The nearest indexed visual frame supplies a thumbnail when available. Selecting a result seeks the original video to the evidence start. The HTTP media route supports byte ranges.

| Mode | Indexed unit | Search |
| --- | --- | --- |
| Visual | First decoded frame at or after each 2-second boundary. CPU CLIP ViT-B/32 produces 512 coordinates. | The original CLIP text projection, exact cosine ordering. |
| Speech | FFmpeg resamples the first audio stream to 16 kHz mono. Faster-Whisper Base uses CPU INT8, voice activity detection and greedy decoding. Each timestamped transcript segment receives a normalized 384-coordinate MiniLM embedding. | MiniLM semantic similarity or case-insensitive literal phrase within a single segment. |
| Sound | FFmpeg resamples to 48 kHz mono. Unfused HTSAT CLAP encodes each 10-second window and the final partial window. | CLAP's paired text projection searches 512-coordinate audio vectors. The evidence is a playable interval. |
| On-screen Text | RapidOCR runs bundled PP-OCRv4 detection and recognition on CPU every 500 ms, downscaled to a maximum edge of 1,280 pixels. Empty output advances the cursor. | Case-insensitive literal substring of the recognized frame text. |

## Why separate tables and jobs?

CLIP and CLAP both produce 512 numbers, but their coordinate systems have different meanings. The schema keeps visual vectors in `frames`, speech vectors in `speech_segments`, and sound vectors in `sound_windows`. OCR text lives in `ocr_frames`. Each vector query has exactly one paired encoder and one target table. Literal queries treat percent and underscore as ordinary characters. Literal hits have a null score and deterministic ordering by video ID and time. Cosine scores measure similarity within a modality.

Version 002 runs under a transaction and migration lock, records its version, installs the new tables and queues additional work for existing videos. It leaves the original video, visual vectors and thumbnails in place. A database trigger queues the same three jobs on future inserts. The existing top-level video status continues to describe visual indexing. The API adds a `modalities` map for the other jobs.

## Memory, timestamps and recovery

- A single inference lock protects model loading and forward passes. A model switch releases the previous model and processor. Use one Uvicorn process. CPU framework allocators and the OS may retain previously allocated pages. Alternating search modes has a model-load cost, and a query may wait for the current Whisper chunk.
- Audio is decoded incrementally into one bounded window at a time. Resampled presentation timestamps are mapped to the container start and discontinuities end the current window. Separate passes for speech and sound trade extra decoding for bounded memory and simpler recovery. Speech uses 30-second chunks, then embeds the completed transcript in a separate pass. Valid segments within a chunk keep Whisper's estimated time bounds.
- PostgreSQL stores completed evidence and vectors. Each speech chunk, sound window or OCR sample commits with its resume cursor. A retry decodes through earlier media but skips completed inference. Speech embedding resumes where vectors are null. Visual recovery reuses existing timestamped vectors. Ordinary restarts never requeue completed modalities.
- A missing audio track produces `no_audio`. Digital silence contributes no searchable audio vectors. An audio track with no detected speech can finish ready with zero transcripts. A failed job retains its error and checkpoints. The retry endpoint accepts failed jobs only. Other modalities can finish independently.
- JPEGs and originals are local filesystem files. PostgreSQL and disk have separate commit boundaries. An interrupted upload can leave an unreferenced directory. Back up the media directory and database together.
- Two-second sampling gives about 1,800 visual vectors per hour, about 3.52 MiB of raw coordinates. Exact scans give deterministic results and grow linearly with corpus size. Measure on the target library before introducing approximate indexes.

## Boundaries and limitations

`api.py` owns HTTP and lifecycle, `db.py` and `migrations/` own schema changes, `worker.py` owns scheduling, and `stages.py` owns per-modality progress. `audio.py`, `media.py` and `ocr.py` handle media and recognition. `encoder.py` owns neural model residency. `retrieval.py` selects the matching vector space or literal operator. Checkpoint identities are pinned in `model_files.py`. Replacing an encoder requires a versioned migration and reindex for that modality.

Frame sampling can miss short text. OCR can interpret scene texture as characters. A 10-second sound result localizes a window, and mixed or overlapping sounds can be difficult to distinguish. Speech chunk boundaries can split a word or phrase. Spoken-language detection runs per chunk, OCR uses English, and the semantic text models are intended primarily for English queries. No relevance threshold has been calibrated for this library.

[CLIP model](https://huggingface.co/openai/clip-vit-base-patch32) · [Faster-Whisper Base](https://huggingface.co/Systran/faster-whisper-base) · [MiniLM model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) · [CLAP feature extraction settings](https://huggingface.co/laion/clap-htsat-unfused/blob/main/preprocessor_config.json)

## Phase 5 local language inference

Qwen2.5 3B Instruct uses Q4_K_M weights (1.9 GB download) through Ollama on Windows. Requests use a 4,096-token context, four CPU threads, zero GPU layers, greedy decoding and a JSON response schema. Generation holds the same encoder lock as indexing and query embedding, drops the current encoder weights and requests immediate unload with `keep_alive: 0`. Use one Uvicorn worker per machine. Independent applications and additional server processes have their own model lifetimes. The client uses a fixed loopback endpoint with proxy discovery disabled. [Model details](https://ollama.com/library/qwen2.5:3b) · [Structured generation](https://docs.ollama.com/capabilities/structured-outputs)

The LangChain QA chain ranks transcript segments within the selected video and searches OCR for question terms. Single-answer retrieval interleaves up to eight speech and OCR excerpts. For list questions, the retriever also considers literal mentions throughout the transcript and distinct time-unit observations for duration lists. It supplies at most sixteen candidates. Each returned phrase must match its chosen source and the list must pass a separate support check. Ready speech cues are grouped into passages of approximately fifteen seconds, with breaks for silence. Neighboring words supply context while individual citations retain the selected source timestamp. Embedding scores and frame appearance cannot establish a factual answer.

Qwen selects a source and proposes a concise answer. The server copies the indexed quotation, checks numeric literals and requests a separate local entailment judgment. Insufficient evidence or invalid generated output leads to abstention. A service failure returns HTTP 503. Summarization rejoins adjacent transcript cues and draws up to ten candidate statements from each timeline third. Speech takes precedence over noisy screen text. Qwen proposes up to four topics across the entire pool. Each draft is used as a query to select an original statement by shared content words, weighted by inverse square root of document frequency, with the cited ID breaking ties. Only indexed wording reaches the response. Each bullet copies the selected text and links every contributing cue. A sparse interval can yield no bullet. No chat history is stored.

SmolVLM-500M-Instruct is a lightweight candidate for a separate image-reading step because it accepts the actual frame with a question. A CLIP ranking alone cannot verify what a frame depicts. This phase uses textual evidence for factual answers; enabling a VLM would require frame-grounded evaluation and CPU latency and memory measurements of that model. [SmolVLM model card](https://huggingface.co/HuggingFaceTB/SmolVLM-500M-Instruct)

## Phase 6B CPU retrieval

Universal retrieval checks which encoder is resident when a query starts and visits that modality first if enabled. Each other enabled modality still supplies its own ranked list. The caller receives the original modality order, so fusion, tie breaking, weights and evidence provenance stay consistent. The encoder lock still owns model switches. Concurrent work can change the resident model after the ordering decision, which only affects the scheduling benefit. The existing per-encoder query-vector cache handles repeated queries.

QA uses only ready speech and OCR indexes for factual evidence. If neither supplies a candidate, the response abstains before invoking Qwen. Visual and sound search remain available for navigation.

## Release workspace and lifecycle

The Next.js client has three workspaces: Search Videos, Chat with Video and Video Library. Binary uploads report bytes transferred before the API completes validation. Polling the existing library endpoint supplies per-modality indexing state. The endpoint also returns the earliest stored frame timestamp for each video cover. This is a read of the existing frame index and requires no migration. Selecting a moment or citation opens the same native video player and converts integer milliseconds to seconds at the playback boundary.

On Windows, setup installs the pinned dependencies and model snapshots and builds Next.js once. Startup requests the locally installed Compose image, enables offline model lookup, and runs one API worker plus the production frontend on loopback. A repository-local file lock lets the shutdown command signal the owning supervisor. The Windows launcher uses a selector event loop to avoid the Python 3.13 proactor reset path observed after range playback. Uvicorn finishes active requests and the worker's current sample before the owned web process and database stop. The volume survives shutdown. Ollama has its own lifecycle. The browser verification harness uses the release server with an isolated schema, a temporary media directory and real Edge playback. [Verification guide](docs/reproduce.md)

## Optional OCR-only rebuild

The worker reuses a RapidOCR engine through the single-model residency lock. Visual frames retain their two-second cadence. Existing completed jobs are preserved. The offline rebuild validates the source digest and timestamp coverage before atomically swapping one video's OCR rows. [Phase 2.1 benchmark and commands](docs/reports/PHASE_2_1_REPORT.md)
