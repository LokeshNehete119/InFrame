# Phase 2.1 · CPU OCR deployment

On Windows x64, CPython 3.13 and the Ryzen 5 5600H, RapidOCR recovered all six localized phrases from the editing video and all three trophy labels. New uploads use the bundled PP-OCRv4 detector and recognizer through ONNX Runtime CPU. Visual sampling and previously completed jobs are unchanged.

| Clip | Identical cached frames | Localized positives, Rapid / Paddle | Absent-query errors, Rapid / Paddle | Rapid elapsed | Paddle frame-time sum | Rapid peak working set |
|---|---:|---:|---:|---:|---:|---:|
| Editing, 77.95 s | 156 | 6/6 · 5/6 | 0/1 · 0/1 | 70.75 s | 711.83 s | 287.8 MiB |
| Trophies, 4.03 s | 9 | 3/3 · 3/3 | 0/3 · 0/3 | 10.36 s | 33.81 s | 286.4 MiB |

One process per clip, one observation per engine and clip. Rapid time includes imports, engine initialization, reading cached PNGs, detection, recognition and writing results. Source-video decoding and database publication are separate from the cached-frame OCR benchmark. Paddle timings come from the previously measured half-second subset and exclude model initialization. Its previously measured full-run peak was 382.2 MiB for editing and 367.1 MiB for trophies; there is no independent half-second Paddle memory measurement. No Paddle inference was repeated.

The installed upstream package `rapidocr-onnxruntime==1.4.4` uses `onnxruntime==1.32.0`. The CPU detector uses upstream postprocessing and fast box scoring. The recognizer sorts text crops by aspect ratio and batches up to six per inference. Four intra-op threads, one inter-op thread, upright text and no rotation classification were used. The detector and recognizer weights ship in the wheel. Its image API has no cross-frame deduplication. FFmpeg's near-duplicate filter `mpdecimate` is unavailable in the installed PyAV build. Every selected frame was evaluated; skipping similar frames risks losing short overlays. [RapidOCR source](https://github.com/RapidAI/RapidOCR) · [Tested package](https://pypi.org/project/rapidocr-onnxruntime/1.4.4/)

## Live editing-video results

| Search Videos → On-screen Text | First localized hit | Library rank |
|---|---:|---:|
| FREE RAW | 18.500 s | 2 |
| PRACTICE | 20.000 s | 2 |
| SAMPLE EDIT | 26.500 s | 2 |
| 20 Years | 58.000 s | 1 |
| Subscribe | 71.000 s | 1 |
| Subscribed | 73.500 s | 2 |
| International Space Station | No editing-video hit | — |

The editing video's 37 original OCR rows were backed up privately before publication. One transaction published 151 nonempty frame observations under the existing UUID. Fingerprints of the video records, visual index, speech, sound, modality jobs and all other videos' OCR matched after publication. The rebuild verifies the source media digest. The half-second timestamps represent actual source frames; prior visual thumbnails still seek to their existing times.

## Reproduce or rebuild

Use the Phase 2 cached frame directory produced by `evaluation.phase2_ocr prepare`. For an uncached rebuild, run that preparation once against the original file. Run from the repository root with the updated project environment. Omit `--apply` to validate without publishing.

```powershell
.venv/Scripts/python -m evaluation.phase21_rapid .cache/ocr-edit
.venv/Scripts/python -m backend.rebuild_ocr 64133ab0-5df6-4fc5-91c4-687cc3717672 .cache/ocr-edit --rapid --apply
```

These are literal-query results on two previously evaluated clips. Four absent queries provide limited evidence about false positives elsewhere. OCR remains susceptible to small, rotated and stylized text. The normal upload worker also performs other modalities, so overall upload throughput will differ from these OCR-only times.

A recorded W3C fixture exposed a word-spacing regression. RapidOCR recognized “Video Captions” as `VideoCaptions`. OCR search now also checks word gaps at lowercase-to-uppercase transitions for multiword queries. Original literal matching and the evidence shown to the reader remain available. This adjustment does not rewrite stored text or inferred quotations.

Final verification passed all 42 backend tests with real integrations in 251.17 seconds, with one Starlette deprecation warning. Independent inspection of the W3C frame at 38.520 seconds confirmed the full phrase is already visible there; the old 39-second lower bound excluded this valid half-second observation. The Edge fixture suite passed upload, OCR failure and retry, indexing, search, playback and cited QA. A second Edge run against the production library verified all seven editing-video queries and playback at 58 seconds.
