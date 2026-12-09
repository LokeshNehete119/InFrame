# InFrame evaluation

## Phase 4 temporal search

The complete suite passed 35 tests in 72.34 s, including all Phase 3 regressions, with one Starlette test-client deprecation warning. The Next.js production build passed. Edge submitted a two-event query through the builder and sought the original video to the second event at 20 s. All six production library table fingerprints matched the pre-Phase-4 values.

On the three-video local library, `visual:"rocket" BEFORE WITHIN 12 SECONDS sound:"rumbling"` retrieved 25 visual nodes and 8 audio nodes. The graph contained 24 valid edges. In a fresh CPU process retrieval took 9,554.63 ms and graph construction plus top-five search took 0.47 ms. Repeating the query took 41.24 ms for retrieval and 0.58 ms for the graph. These measurements exclude browser and HTTP overhead. They check constraint satisfaction; semantic relevance of these five paths has not been manually rated.

| Candidates per layer (four layers) | Valid edges | Graph and top-five search, median of five runs |
| ---: | ---: | ---: |
| 10 | 165 | 0.51 ms |
| 25 | 975 | 2.75 ms |
| 50 | 3,825 | 11.50 ms |
| 100 | 15,150 | 49.02 ms |

The scaling fixture uses one video, offset point timestamps and three BEFORE links. Run `python -m backend.benchmark_sequence` to repeat both measurements. The optimized top-K path list matched exhaustive enumeration on 80 seeded four-layer graphs. Separate hand-specified cases checked edge semantics, repeated events, missing layers, touching endpoints, exact gap limits, reverse direction and multiple valid paths. A recorded-media API test found ordered transcript and end-card OCR evidence from the same video. An empty layer signals missing retrieval candidates; nonempty layers with no complete path indicate constraint failure within the bounded pool. A semantic miss can also produce nonempty but irrelevant candidates.

## Phase 3 unified retrieval

The held-out corpus contains two Charades-STA videos, the W3C film and a derivative of that film with known ESC-50 sound intervals. A third Charades video is reserved for development. The W3C original and derivative share one source group. The seven answerable queries cover two published Charades moment annotations, two speech cues, an end card and two labeled field recordings. An eighth query is a deliberately absent event. These references predate this ranking run. They include curated reference queries and published annotations; no new human ratings of fused results were collected. [Judgments and splits](evaluation/phase3.json) · [Pinned Charades-STA test annotations](https://huggingface.co/datasets/jwnt4/charades-sta-test/blob/64f4545c5c6d15e0983ca50d7af0ec3282b79e33/charades_sta_test.txt)

Use the same eligible corpus and query for each system. Recall@5 counts distinct labeled moments recovered, with each result matching at most one target. MRR@5 uses the reciprocal rank of the first match, or zero. A point matches inside the reference interval with 1 s tolerance; an interval requires temporal IoU of at least 0.30. Localization accuracy also requires the first result's playback start within 2 s of the target start. For fused results the seek target is the anchor. The evaluator does not search all the attached evidence for a more favorable timestamp.

The table averages the seven answerable queries. The absent-event query is reported separately. Equal-weight RRF uses the default candidate depth of 50 at K=5.

| Retrieval | Recall@5 | MRR@5 | Top-1 localized |
| --- | ---: | ---: | ---: |
| Visual | 0.429 | 0.200 | 1/7 |
| Speech, semantic | 0.429 | 0.357 | 2/7 |
| Sound | 0.429 | 0.429 | 2/7 |
| OCR | 0.143 | 0.143 | 1/7 |
| Weighted RRF, equal weights | 0.571 | 0.290 | 0/7 |
| Learned reranking of the same candidate pool | 0.286 | 0.171 | 1/7 |

The neural modes and RRF returned candidates for the absent event. OCR returned an empty list. An uncalibrated rank list can contain irrelevant results. Seven positives give each query substantial influence on these averages.

Learned reranking moved the bag action from second to first and localized its start within two seconds. It moved the speech cue about accessible videos and the OCR end card out of the top five. Both ranking methods returned results for the absent event. RRF remains the default because it recovered four of seven known moments in the first five results; the learned model recovered two. [Per-query measurements](evaluation/heldout-results.json)

### Supervised training corpus

The training preparation script selects ten additional source videos by descending number of distinct annotated intervals, breaking ties by filename, before examining retrieval results. It takes one published query per distinct interval, keeps repeated occurrences of the same query within its reviewed video, and excludes duplicate queries and intervals outside the playable duration. This produced 55 eligible human-checked queries. Seven out-of-bounds queries were excluded. Charades-STA's authors used a semi-automatic construction process followed by human review. The published archive is called a test archive upstream; this experiment defines its own video-disjoint split and does not report an official Charades-STA leaderboard score. [Annotation method](https://arxiv.org/abs/1705.02101) · [Reproducible training selection](evaluation/prepare_training.py)

Each query retrieves training-corpus candidates before fusion. Only candidate moments from the reviewed source video enter the fit. Candidate labels use the same interval-match rule as evaluation. The training target is relevance to an annotated moment; it does not optimize start-time error directly. The class-balanced logistic regression uses a separate feature column for each modality's cosine score. Training footage primarily depicts indoor visual activities, so the seven-query mixed-modality test is important for interpreting the result.

The fit used **349 candidate moments**: 91 positives and 258 negatives. Positive examples came from all ten newly annotated source groups. The reserved development video also participated in training-corpus retrieval, giving eleven training-side filenames in the model's exclusion list. Both OCR coefficients are zero. OCR can still supply evidence and affect candidate grouping. This release model offers limited evidence for how to weight OCR or speech on other libraries. [Fitted coefficients and provenance](evaluation/ranker.json)

### CPU search measurements

Three local videos contained 62 visual vectors, 15 speech segments, 8 sound windows and 53 OCR entries. Each measured request returned 12 moments. Wall time includes candidate SQL, model loading, query encoding, grouping and fusion. The memory sampler measures the Python process tree every 50 ms and excludes Docker, PostgreSQL and the browser.

| Request | Search wall time | Model load/switch time | Sampled peak MiB |
| --- | ---: | ---: | ---: |
| First query in a fresh process | 13.737 s | CLIP 11.093 s, MiniLM 0.714 s, CLAP 1.376 s | 731 |
| Exact repeat | 0.116 s | No loads | 756 |
| Different query, warm process | 2.555 s | CLIP 1.037 s, MiniLM 0.286 s, CLAP 0.843 s | 762 |

The cold measurement starts after creating the encoder and includes lazy framework imports. The OS file cache was uncontrolled. A repeated query reuses three small text vectors and fetches current database candidates. A different query still switches models sequentially. These single-request observations do not establish p95 latency or system-wide memory demand.

The final regression run passed all 24 tests in 57.19 s with integration and recorded-media fixtures enabled. Starlette emitted one test-client deprecation warning. The production frontend built successfully. Edge verified a fused visual, sound and speech result, sought to its 30-second evidence timestamp, and switched to learned ranking, which returned 12 ordered moments. Fingerprints of all six original library and indexing tables matched the pre-Phase-3 values.

## Phase 2 evaluation

Measured locally on Windows with Python 3.13, CPU inference, the pinned model files, and PostgreSQL 16 with pgvector 0.8.1. Tests ran with Hugging Face offline mode enabled.

## Inputs and checks

The first input was W3C's 47.95-second *Video Captions*. Its published subtitles provide an independent reference for dialogue timing. A second input used the first 20 seconds of the same footage with a controlled soundtrack. The ESC-50 dog recording plays twice in the first ten seconds and the rain recording twice in the next ten. This supplies known acoustic events and boundaries. The MP4 container duration was 20.04 seconds. The regular library retained its two original videos. [W3C footage and transcript](https://www.w3.org/WAI/perspective-videos/captions/) · [ESC-50 recordings, labels and attribution](https://github.com/karolpiczak/ESC-50)

| Query or check | Observed result |
| --- | --- |
| Exact speech, “accessible” | Narrated video, 22.32 seconds. The corresponding reference subtitle begins at 22.44 seconds. |
| Semantic speech, “watching movies in noisy places” | The passage about watching video in a loud environment ranked first at 26.32 seconds. Cosine similarity was 0.533. |
| Sound, “a dog barking” and “rain falling” | Each query ranked the correct field recording first, at 0 and 10 seconds respectively. |
| On-screen Text, “more information on Video Captions” | End card at 40 seconds. The returned evidence contains the recognized phrase. |
| Visual regression | The original red/blue ranking, JPEG and range-playback test passed. On a separate run with the bird clip, “a bird” ranked its 6-second frame first. |
| Migration and retry | A legacy visual-vector fingerprint survived two initializations and an OCR failure/retry. A video without an audio track completed both audio stages as no audio. |
| Regular library | Before and after migration, the two original videos had 16 and 17 visual vectors with identical per-video checksums. |

The complete suite passed **12 tests** in 72.80 seconds, including all five unchanged Phase 1 tests. A Starlette test-client dependency emitted one deprecation warning. The Next.js production build passed compilation and TypeScript checks.

## Indexing

Elapsed wall time per stage includes model loading, media processing and evidence persistence. The evaluator samples the Python process and child-process resident working sets every 50 ms, including the Tesseract subprocess during OCR. The measurements exclude PostgreSQL, the browser and other system processes. Short memory spikes may fall between samples. Each stage begins with a fresh encoder in the same interpreter, so imports and OS file caches can carry over.

| Stage | W3C video, seconds | Peak MiB | Controlled soundtrack, seconds | Peak MiB |
| --- | ---: | ---: | ---: | ---: |
| Visual | 19.922 | 784 | 5.680 | 856 |
| Speech | 6.044 | 629 | 1.560 | 709 |
| Sound | 2.228 | 630 | 1.590 | 638 |
| OCR | 19.102 | 455 | 8.204 | 526 |

Visual processing and OCR accounted for about 39 seconds of the 47.3-second indexing total on the narrated clip. OCR decodes a separate, higher-resolution frame pass. The controlled soundtrack contained no labeled speech, so its speech time is a poor estimate for a recording with continuous dialogue.

## Search latency

The evaluator ran each query twice over the two-video corpus. The first call for a neural mode loads its model. The second immediately repeats it. Both include the production retrieval function, database connection, SQL ordering and thumbnail timestamp lookup. HTTP, browser rendering, and waiting behind concurrent indexing are outside these measurements.

| Mode | First call, ms | Repeat, ms | Highest sampled working set across both calls, MiB |
| --- | ---: | ---: | ---: |
| Visual | 985 | 43 | 730 |
| Speech, exact | 18 | 18 | 565 |
| Speech, semantic | 290 | 47 | 565 |
| Sound | 974 | 79 | 965 |
| On-screen Text | 38 | 18 | 619 |

## Limits observed

- OCR successfully read the end card but also returned fragments from scene textures. Searching for “accessibility” produced no OCR hit in the initial two-video evaluation.
- In a separate search over the narrated video and the user's bird footage, “birds chirping outdoors” ranked intervals from the narrated video ahead of the bird video. A visible bird gives no audio ground truth. The controlled recording test establishes discrimination of two known sounds only.
- Whisper detected no speech in the two original clips. Their audio tracks were present. One had zero-valued samples throughout. Digital silence is skipped during indexing.
- Two short inputs and one repeat per query do not establish percentile latency, large-library performance, multi-hour memory behavior, transcription accuracy or accuracy across acoustic classes. Longer inputs, mixed sounds, other languages and busy concurrent use remain unevaluated.

The fixture setup and evaluation CLI are in [README.md](README.md). The controlled soundtrack construction and expected timestamp assertions are in [test_real_media.py](tests/test_real_media.py).

## Phase 4 sequence retrieval precision

On the three recorded fixtures, seven query cases exercised three known sequences and four absent sequences. The comparison uses the same production solver, candidate depth 25, gap penalty 0.01 and one returned path per query. A true positive requires the correct video and every event start inside its labeled interval. A returned path at an incorrect time counts as a false positive and a miss for a present sequence. The false-positive rate is the fraction of absent queries returning any path.

| Top-1 sequence metric | Original retrieval | Filtered retrieval |
| --- | ---: | ---: |
| Precision of returned paths | 2/7 (28.6%) | 2/2 (100%) |
| Recall of known sequences | 2/3 (66.7%) | 2/3 (66.7%) |
| False-positive rate on absent sequences | 4/4 (100%) | 0/4 (0%) |

The dog-before-rain sequence stayed correct. Filtering removed the reversed sequence and three absent-content paths. The word “accessible” moved from the wrong event at 34.00 s to its transcript at 22.32 s. The previously correct semantic query “watching movies in noisy places” lost its path. Its correct transcript scored about 0.533, below the fitted speech floor.

| Encoder | Positive candidate labels | Negative candidate labels | Cosine floor (rounded) |
| --- | ---: | ---: | ---: |
| CLIP visual | 4 | 28 | 0.27039 |
| MiniLM speech | 3 | 33 | 0.81824 |
| CLAP sound | 2 | 7 | 0.28939 |

Calibration scores come from the annotated picture-hanging interval in Charades-STA, W3C narration intervals and the known ESC-50 dog/rain soundtrack. Within each labeled query and video, starts outside the target interval are counted as negative. Absent queries label all candidates in that video negative. This is a small, same-footage diagnostic with different calibration and evaluation queries. W3C and its soundtrack derivative share video imagery. It does not establish performance on unseen videos or precision beyond the first path. Nearby paraphrases and imperfect transcription remain sources of misses.

After preparing the README's Phase 3 reference corpus, run `python -m evaluation.sequence_quality .cache/charades` from the repository root. It indexes the fixtures in a disposable schema, refits the local threshold artifact and prints both sets of predictions and counts. Restart the API to load a newly fitted artifact.
