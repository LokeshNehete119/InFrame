# InFrame architecture

InFrame is a single-user, local-first video search engine. Four independent indexes share a video UUID and the original playback timeline. The All view searches across them. Each individual index can also be queried directly.

## Unified moments and ranking

For a request for K results, retrieve up to max(50, 3K) candidates from each enabled index. Each source retains its own ordering. All uses semantic speech and literal OCR. A readiness and row check skips empty sources before model loading. Search executes serially on CPU. An LRU cache holds up to 128 (model, query) vectors in memory. Every request still queries PostgreSQL, so an upload that finishes between two identical searches can appear immediately. Model revisions are fixed for the lifetime of the process.

Group candidates separately per video. Process point observations first, taking the strongest weighted reciprocal ranks as fixed anchors. A frame can join a point anchor within 2,200 ms, allowing for the two-second sampler and slight timestamp jitter. An audio interval can join a point anchor only when it contains the point, using half-open interval boundaries. If several anchors qualify, the closest midpoint wins among point anchors. Interval-only anchors use positive temporal overlap and interval IoU. A candidate joins one cluster. Leaving the anchor fixed bounds chains of adjacent frames. Nearby distinct events can still merge, and a long event can produce several moments.

For each cluster, sum **weight / (60 + best source rank)** once per contributing modality. Ranks start at one. Default weights are one. Zero disables that source; it incurs no inference cost. The constant 60 is a baseline setting. Repeated frames retain their individual evidence times without adding extra votes. An OCR literal match earns one OCR vote even when its text was misrecognized. A cosine score participates only in ordering its own modality. RRF has no abstention threshold, so populated neural indexes can return candidates for an irrelevant query.

The response gives the anchor's seek time, a contribution map and the original evidence items, including source ranks, scores, timestamps, nullable interval ends and text. Selecting an evidence item seeks to that observation. The interval end is null for a visual or OCR frame. RRF sorts ties by video UUID and timestamp. This is a read-only query-layer change and existing indexes require no migration or re-embedding.

### Optional supervised ranking

A scikit-learn logistic regression can reorder the same bounded candidates. Its features are reciprocal ranks and raw cosine values in separate columns for each modality, the number of modalities, and the number of best-evidence pairs that intersect in time. Missing values use zero alongside the corresponding rank feature. The serving artifact stores linear coefficients, feature order and training provenance in JSON. Its decision score is used only for ordering; RRF breaks ties. The baseline remains the default.

The labeling CLI records a reviewer's query and relevant intervals after review of the entire selected split. A negative query has an explicit empty target list. A published human-checked annotation can instead specify one reviewed video. Candidates still compete across the training corpus at retrieval time; only candidates from that reviewed video are eligible as supervised examples. This prevents unreviewed videos from being labeled negative. A corpus preparation step omits queries with annotations beyond the playable file duration.

Assign all versions derived from the same footage to one source group. SQL restricts the candidate corpus to the split before ranking. Validation rejects groups crossing splits and refuses evaluation when a ranker's training groups or filenames overlap the test corpus. The training gate requires 20 human-reviewed training queries, positive targets in three source groups, at least 20 positive and 20 negative candidate moments, and a separate judged test split. These minimum counts do not establish statistical adequacy. Offline training retrieves queries in modality batches to amortize CPU model switches. Both serving modes keep the same model-residency policy.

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
| On-screen Text | English Tesseract runs sparse-text recognition on original frames sampled every 2 seconds, downscaled to a maximum edge of 1,280 pixels. Empty output advances the cursor. | Case-insensitive literal substring of the recognized frame text. |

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

Frame sampling can miss short text. Tesseract can interpret scene texture as characters. A 10-second sound result localizes a window, and mixed or overlapping sounds can be difficult to distinguish. Speech chunk boundaries can split a word or phrase. Spoken-language detection runs per chunk, OCR uses English, and the semantic text models are intended primarily for English queries. No relevance threshold has been calibrated for this library.

[CLIP model](https://huggingface.co/openai/clip-vit-base-patch32) · [Faster-Whisper Base](https://huggingface.co/Systran/faster-whisper-base) · [MiniLM model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) · [CLAP feature extraction settings](https://huggingface.co/laion/clap-htsat-unfused/blob/main/preprocessor_config.json)

## Phase 4 temporal graph

`backend/temporal.py` parses explicit modality names and JSON-quoted descriptions into immutable chains of events and links. OR is a union of complete chains; all other operators link adjacent layers. Limits are four alternatives, two to eight events per chain, up to 100 candidates per layer and 20 output paths. Parentheses, implied operators and natural-language interpretation are outside the grammar. Repeated event definitions share one retrieval call per request. All uses Phase 3 RRF; single modalities use their existing ranked evidence.

A node is a layer-local candidate carrying its video UUID, time, evidence and source rank. Frames are points; transcripts and sounds keep half-open intervals. BEFORE allows touching endpoints when starts differ; AFTER reverses that relation. OVERLAPS includes a point at an interval start and excludes its end. Two simultaneous points overlap. AND accepts either order. WITHIN tests the nearest-endpoint gap, which is zero for overlapping or touching events. Adjacent observations with identical video, modality and time bounds cannot fill both slots. Mixed-direction chains can revisit a nonadjacent observation. Each predicate applies to original playback times; declaration order can differ from chronological order.

The implicit directed acyclic graph has one layer per event. For each destination, inspect only predecessor candidates belonging to the same video. Each valid edge adds the destination reciprocal rank and subtracts the configured gap penalty times elapsed gap seconds. Keep the best K prefixes per destination. This pruning is exact within the retrieved pool because every future extension from that destination adds the same suffix score to competing prefixes. Ties use layer-local rank tuples. Divide the final sum by chain length for comparisons across OR alternatives; identical branches are evaluated once. Different alternatives can match the same footage. Rankings are retrieval heuristics.

For L layers of at most C nodes, adjacent candidate checks cost O(L C²) in a single-video worst case. With E valid edges, extending and selecting prefixes costs O(E K (L + log K)), accounting for path tuple copies (ties can additionally compare up to L indices). Working storage is O(L C K) for explicit prefixes and incoming alternatives at a destination, apart from retrieved evidence. Edges are evaluated while advancing layers; full video-length Cartesian paths are never materialized. Candidate depth is the lossy step: an omitted event cannot be recovered by the solver. This query-local design needs no migration, reindex or external graph service.

### Sequence event admission

A semantic candidate enters a sequence layer when its cosine meets the floor for its encoder in `evaluation/sequence-thresholds.json`. Semantic speech also admits a retrieved segment containing the complete query as a case-insensitive phrase with word boundaries. The explicit `phrase:` mode searches the transcript column directly, applying the literal predicate before the SQL limit. Punctuation is literal, and phrases must fit inside a single segment. OCR retains its existing case-insensitive substring rule.

For an `all:` event, filtering each source precedes clustering and reciprocal rank fusion. An empty layer yields zero paths. The graph still ranks admitted candidates by rank and temporal cost. Cosines shown alongside individual events are specific to their source models. Fused events expose the RRF score and their component evidence. Literal matches have no numeric similarity. Standalone search retains the Phase 3 behavior.

The evaluator fits one floor per model from positive and negative timestamp judgments, maximizing F0.5 to give precision more weight than recall. Ties prefer the stricter observed cutoff. The deployed floor is the midpoint between the lowest admitted score and the next lower observed score, preserving the fitted classifications. These are pilot settings for the pinned encoders. Changing encoders or domains calls for fresh labels and calibration.
