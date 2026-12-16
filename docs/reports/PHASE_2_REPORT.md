# Phase 2 · Frame sampling and OCR

## Protocol

Baseline commit `a0827f6`. The 77.95-second editing video had six previously reviewed positive queries and one absent query. Success requires a literal, case-insensitive hit in the annotated time window; a matching string elsewhere is insufficient. The application additionally limits an ordinary results page to 12 hits. The fresh clip is a separate 4.03-second handheld recording of trophies. Inspection of the source established three legible words (KUDOS, PRIZE, WINNER) and three negative controls (International Space Station, Subscribe, FREE RAW). These are manually reviewed query labels, not character-level ground truth. Media and extracted frames are private and excluded from Git.

Original SHA-256 digests:
- Editing video: `b31ae86091aea1ff89b6f054aa7cd1727dc5eada04b3bece4316e0aae0ff9b71`
- Trophy video: `fbd86490164fe0652b1f81f065fe25cdc64f74ac4c9f49495379378071e724d0`

The [sampler](../../evaluation/phase2_ocr.py) adapts MomentSearch's FFmpeg scene-change filter to the existing PyAV libraries. It decodes once and uses the original presentation timestamps for all observations. The evaluated hybrid supplements the existing two-second grid with cuts at a scene score above 0.3 (upstream default 0.4). A separate quarter-second grid tests captions changing within shots. Both recognizers receive the very same lossless PNGs, downscaled to a maximum edge of 1280 pixels. The half-second and one-second comparisons select the first dense sample in each corresponding time bin. No visual embeddings were recomputed.

On the editing clip, hybrid sampling selected 59 frames versus 39 periodic frames. Inspection of the 20 additional frames showed numerous flash and dissolve transitions. It captured the editing timeline transition at 29.333 s but did not select either short caption at 18.266 or 26.266 s. On the trophy clip it added zero frames to the three periodic frames. These observations support testing OCR cadence separately. They do not establish a CLIP retrieval gain.

## Measured results

Each entry counts distinct positive queries localized at least once. Negative errors count absent queries with any returned row. Times sum recognition and per-frame image input over the relevant cached frame subset. They exclude model installation, cold model initialization, frame extraction and database publication. Sparse subset times are reconstructed from the common run. Peak RSS is sampled every 50 ms across the OCR process tree for the complete run, so it is shared across sampling comparisons. Processes can share pages. These are single laptop observations.

| Engine and sampling | Editing frames | Hits / 6 | Negative errors / 1 | OCR seconds | Trophy frames | Hits / 3 | Negative errors / 3 | OCR seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| tess/periodic | 39 | 0 | 0 | 16.89 | 3 | 0 | 0 | 1.44 |
| tess/hybrid | 59 | 0 | 0 | 24.68 | 3 | 0 | 0 | 1.44 |
| tess/dense | 312 | 0 | 0 | 133.7 | 17 | 1 | 0 | 8.31 |
| tess/500ms | 156 | 0 | 0 | 66.81 | 9 | 1 | 0 | 4.51 |
| tess/1000ms | 78 | 0 | 0 | 33.57 | 5 | 1 | 0 | 2.54 |
| tess/combined | 331 | 0 | 0 | 141.08 | 17 | 1 | 0 | 8.31 |
| paddle/periodic | 39 | 3 | 0 | 178.68 | 3 | 3 | 0 | 12.54 |
| paddle/hybrid | 59 | 3 | 0 | 254.32 | 3 | 3 | 0 | 12.54 |
| paddle/dense | 312 | 5 | 0 | 2293.18 | 17 | 3 | 0 | 62.63 |
| paddle/500ms | 156 | 5 | 0 | 711.83 | 9 | 3 | 0 | 33.81 |
| paddle/1000ms | 78 | 3 | 0 | 355.07 | 5 | 3 | 0 | 19.61 |
| paddle/combined | 331 | 5 | 0 | 2367.05 | 17 | 3 | 0 | 62.63 |

Peak process-tree RSS on the editing run was 71.8 MiB for Tesseract and 382.2 MiB for Paddle. On trophies the corresponding peaks were 69.1 and 367.1 MiB. Decoding, resizing and writing the shared frames took 41.75 s for the editing video and 9.95 s for trophies. The editing PNGs occupied 150.1 MiB. Machine load, caching and concurrent processes affect these observations.

### Concrete search replay

First localized result among the search API’s default twelve returned rows. Database replay used the editing video alone. The absent control required zero returned rows.

| Exact query | Original OCR | Staged Paddle OCR |
|---|---|---|
| FREE RAW | No results | 18.266 s (rank 3) |
| PRACTICE | No results | 19.766 s (rank 2) |
| SAMPLE EDIT | No results | 26.266 s (rank 3) |
| 20 Years | No results | No results |
| Subscribe | No results | 71.000 s (rank 6) |
| Subscribed | No results | 73.500 s (rank 3) |
| International Space Station | No results | No results |

## Windows CPU compatibility

Tested in a disposable CPython 3.13 Windows x64 environment with PaddlePaddle 3.3.1, PaddleOCR 3.8.0 and PaddleX 3.8.0. Default oneDNN execution raised `NotImplementedError` converting a double-array attribute. Disabling MKLDNN allowed the same mobile detector and English recognizer to run with four CPU threads. Local-directory loading reproduced the first trophy-frame result offline. The normal InFrame environment does not load Paddle. [Upstream attribution, license and model links](../attribution.md)

## Reproduce

From PowerShell at the repository root, set `$video` to the local editing MP4 and `$fresh` to the independent trophy MP4 for exact reproduction. Use previously unused cache directories. Dependency installation and model setup require network access once.

```powershell
uv venv .cache/ocr-check --python .venv/Scripts/python.exe
uv pip install --python .cache/ocr-check/Scripts/python.exe paddlepaddle==3.3.1 paddleocr==3.8.0 paddlex==3.8.0 psutil==7.2.2
.cache/ocr-check/Scripts/python -m evaluation.phase2_ocr fetch-models
.venv/Scripts/python -m evaluation.phase2_ocr prepare $video .cache/ocr-edit
.venv/Scripts/python -m evaluation.phase2_ocr prepare $fresh .cache/ocr-fresh
.venv/Scripts/python -m evaluation.phase2_ocr tess .cache/ocr-fresh .cache/ocr-edit
.cache/ocr-check/Scripts/python -m evaluation.phase2_ocr paddle .cache/ocr-fresh .cache/ocr-edit
.venv/Scripts/python -m evaluation.phase2_score .cache/ocr-edit .cache/ocr-fresh
.venv/Scripts/python -m evaluation.phase2_verify 64133ab0-5df6-4fc5-91c4-687cc3717672 .cache/ocr-edit
```

The last command exercises the FastAPI OCR search route against the old and candidate indexes in a disposable PostgreSQL schema. The source video UUID and OCR-ready job must exist locally. To preview a staged rebuild in the normal library, run the following command. Adding `--apply` explicitly publishes that video's OCR rows in one transaction. Preview verifies the source digest, complete timestamp set and ready state. Review text and search results before publication. Failed or interrupted staging leaves the served index available. A concurrent search sees the old or new committed OCR. The command does not schedule other indexing jobs or replace any media.

```powershell
.venv/Scripts/python -m backend.rebuild_ocr 64133ab0-5df6-4fc5-91c4-687cc3717672 .cache/ocr-edit
```

## Decision and limits

Keep Paddle available as an opt-in OCR-only rebuild. Automatic uploads retain Tesseract. The full staged API comparison recovered five of six target phrases. At 58.000 s Paddle recognized both “20” and “Years”, but placed unrelated editing-interface text between them in reading order. The indexed string therefore fails the literal phrase search. Scene cuts added cost without recovering another target. The 500 ms subset is the most economical tested cadence that recovered all five observed matches on this clip. Its 711.83 seconds is a subset timing, not a separate end-to-end run. One additional short clip and four total absent-query controls cannot establish general accuracy or a deployment-wide false-positive rate.

Verification completed with 41 backend tests passed, zero skipped, one Starlette deprecation warning and a successful production frontend build. Publication was exercised in the disposable database. The production library retains its original OCR until an explicit rebuild is applied.
