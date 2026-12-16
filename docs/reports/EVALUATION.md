# InFrame evaluation

Historical sequence and compiler evaluations can be reproduced from local tag `backup-before-three-workspaces`. Current releases expose search, QA and library operations.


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

The held-out corpus contains two Charades-STA videos, the W3C film and a derivative of that film with known ESC-50 sound intervals. A third Charades video is reserved for development. The W3C original and derivative share one source group. The seven answerable queries cover two published Charades moment annotations, two speech cues, an end card and two labeled field recordings. An eighth query is a deliberately absent event. These references predate this ranking run. They include curated reference queries and published annotations; no new human ratings of fused results were collected. [Judgments and splits](../../evaluation/phase3.json) · [Pinned Charades-STA test annotations](https://huggingface.co/datasets/jwnt4/charades-sta-test/blob/64f4545c5c6d15e0983ca50d7af0ec3282b79e33/charades_sta_test.txt)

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

Learned reranking moved the bag action from second to first and localized its start within two seconds. It moved the speech cue about accessible videos and the OCR end card out of the top five. Both ranking methods returned results for the absent event. RRF remains the default because it recovered four of seven known moments in the first five results; the learned model recovered two. [Per-query measurements](../../evaluation/heldout-results.json)

### Supervised training corpus

The training preparation script selects ten additional source videos by descending number of distinct annotated intervals, breaking ties by filename, before examining retrieval results. It takes one published query per distinct interval, keeps repeated occurrences of the same query within its reviewed video, and excludes duplicate queries and intervals outside the playable duration. This produced 55 eligible human-checked queries. Seven out-of-bounds queries were excluded. Charades-STA's authors used a semi-automatic construction process followed by human review. The published archive is called a test archive upstream; this experiment defines its own video-disjoint split and does not report an official Charades-STA leaderboard score. [Annotation method](https://arxiv.org/abs/1705.02101) · [Reproducible training selection](../../evaluation/prepare_training.py)

Each query retrieves training-corpus candidates before fusion. Only candidate moments from the reviewed source video enter the fit. Candidate labels use the same interval-match rule as evaluation. The training target is relevance to an annotated moment; it does not optimize start-time error directly. The class-balanced logistic regression uses a separate feature column for each modality's cosine score. Training footage primarily depicts indoor visual activities, so the seven-query mixed-modality test is important for interpreting the result.

The fit used **349 candidate moments**: 91 positives and 258 negatives. Positive examples came from all ten newly annotated source groups. The reserved development video also participated in training-corpus retrieval, giving eleven training-side filenames in the model's exclusion list. Both OCR coefficients are zero. OCR can still supply evidence and affect candidate grouping. This release model offers limited evidence for how to weight OCR or speech on other libraries. [Fitted coefficients and provenance](../../evaluation/ranker.json)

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

The fixture setup and evaluation CLI are in [reproduction guide](../reproduce.md). The controlled soundtrack construction and expected timestamp assertions are in [test_real_media.py](../../tests/test_real_media.py).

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

## Phase 5 evaluation protocol

Run from the repository root with the recorded Phase 3 fixtures and the local Ollama model installed. Each evaluation uses CPU inference. The media run creates an isolated PostgreSQL schema and deletes it on completion. The additional compilation prompts require no database access.

```powershell
$env:HF_HUB_OFFLINE = "1"
.\.venv\Scripts\python -m evaluation.genai .cache/charades
.\.venv\Scripts\python -m evaluation.genai --additional-queries
$env:INFRAME_INTEGRATION = "1"
$env:INFRAME_GENAI = "1"
$env:INFRAME_EVAL_MEDIA = (Resolve-Path .cache).Path
.\.venv\Scripts\python -m pytest -q
```

Compiler judgments check event meanings, modalities, relation direction, bounds and complete alternatives. Equivalent reversed expressions count as correct. A single-event request should receive 422. The five development prompts cover barking followed by rain, EXIT text while a whistle sounds, an exact utterance and a bicycle within five seconds, an unsupported sleeping cat and a three-event chain. The four additional prompts cover AFTER, unordered AND, OR between chains and a fractional time bound. These are engineering checks on a small English-language set.

QA uses the W3C narration/end card and the recorded dog/rain soundtrack. The answerable references are “videos” at the accessibility transcript and the W3C perspectives address on the end card. Three questions require abstention: a bank account number absent from the video, the invention year of captions and an acoustic identification without supporting text. The end card's copyright year does not answer the invention-year question. The evaluator checks each returned answer against its source row, verifies the original UUID and timestamps and retrieves a byte range from the original video.

Timing covers the HTTP test client through retrieval and generation. The sampler sums the Windows working sets of the evaluation process, the Ollama listener and its descendants at approximately 100 ms intervals. Ollama's reported model allocation is recorded separately. Shared pages can be counted more than once. These measurements exclude the browser, Docker VM and indexing. Each generation requests unload, so repeated calls include model loading.

### Hardware and model selection

The pilot ran on Windows with a Ryzen 5 5600H, 15.34 GiB of visible system RAM and Ollama 0.40.11. The selected Q4_K_M 3B model has digest `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`. The 1.5B pilot produced a valid expression that reversed barking and rain, and another that searched for visible title text in the visual index instead of OCR. The already-installed quantized Llama 3.1 8B took 34.01 s on the barking/rain prompt, with a 5,629 MiB sampled working set. One 8B request returned HTTP 503, so these trials do not establish an overall accuracy ranking. The 3B release configuration executed barking at 0 s followed by rain at 10 s on the controlled recording.

### Recorded results

| Question or case | Expected and observed evidence | End-to-end seconds | Peak MiB |
| --- | --- | ---: | ---: |
| What do captions make accessible? | Speech, “Captions make videos accessible.” at 22.320–26.320 s | 18.28 | 2,833 |
| Where does the end card direct viewers? | OCR, “Visit w3.org/WAI/perspectives for more information on Video Captions” at 44.000 s | 18.91 | 2,842 |
| Narrator's bank account number | Abstained | 16.75 | 2,838 |
| Year captions were invented | Abstained | 12.85 | 2,849 |
| Identify the animal in the soundtrack | Abstained, no eligible textual excerpt | 2.02 | 1,357 |

Both answers were faithful to the reference, and both citations resolved to the right source modality, video and time. The three unsupported cases returned no citations. Before the separate support check, the account-number question returned a genuine but irrelevant transcript excerpt. Ollama reported 2,068 MiB for the resident model on requests that used it. Each timing is one observation. These five questions cannot estimate general hallucination or abstention rates.

On the five compiler development prompts, the interpreter correctly handled all five, including rejection of the single-event request. Times were 9.75, 9.53, 10.10, 8.68 and 12.70 s in the order listed above. The maximum sampled working set was 2,663 MiB. The exact speech example compiled to a phrase event before the bicycle within five seconds. Its visual description included the extra word “find”. Judgments allow this wording variation; retrieval on a bicycle clip was not evaluated.

The four additional compiler cases yielded one correct expression and three rejected requests. FINISH before applause compiled correctly (10.91 s). The unordered bus/horn request failed source-span validation (13.23 s). The model omitted the second OR branch, which the validator caught (11.76 s). The fractional-bound request returned an incomplete plan (11.24 s). All three requests are expressible with the manual Phase 4 builder or editor. Across the nine cases this is **6/9 correct dispositions**, including one expected rejection, and **5/8 supported requests compiled correctly**. All five accepted expressions matched the intended event modalities and relations on review. The examples were available during development and do not constitute a held-out benchmark.

The integration-enabled regression suite passed **51 tests** in 88.82 s, with zero failures or skips and one Starlette test-client deprecation warning. The suite included the actual local language model, pgvector, recorded media and the Phase 4 graph solver comparison. The production frontend compiled and passed TypeScript checks. Offline dependency sync reported 77 packages with no changes required.

In headless Edge the built UI interpreted the barking/rain request, accepted an edit to a speech-before-OCR sequence and returned matching events. The tester selected the W3C video, asked the accessibility question, clicked its speech citation and observed the player inside the cited 22.320–26.320 s interval. All six production library table fingerprints matched their saved values after the final local service refresh.

## Phase 5.1 compiler evaluation

The three previous misses (unordered bus/horn, alternative START/STOP chains and sneeze within 1.5 seconds of spoken words) all produced the intended modalities and links. They took 6.08, 14.55 and 6.84 seconds, respectively, including local inference. The four-query development run peaked at 2,379 MiB across the API test process and Ollama.

Six new questions were labeled with expected typed chains before inference. All six outputs exactly matched the expected modalities, text, alternatives, directions and bounds. Five used explicit modality cues and took 5–45 ms each. One used the local model to classify a whistling kettle and took 6.395 s. This small English-language set exercises two cases per requested construction. Run `python -m evaluation.compiler_51` for all prompts, predictions and expected-chain checks, and `python -m evaluation.genai --additional-queries` for the development cases. The full real-model and recorded-media regression suite passed 56 tests in 96.56 s with one Starlette deprecation warning.

### Reproducing the CPU vision pilot

The visual pilot requires two sample videos and a pinned SmolVLM snapshot in an ignored cache. From the project root, the following setup downloads the files once. The evaluator checks both footage hashes before decoding. [Model card](https://huggingface.co/HuggingFaceTB/SmolVLM-500M-Instruct) · [OpenCV sample footage](https://github.com/opencv/opencv/tree/4.12.0/samples/data)

```powershell
New-Item -ItemType Directory -Force .cache/phase51 | Out-Null
foreach ($name in 'vtest.avi','Megamind.avi') {
    curl.exe -fsSL "https://raw.githubusercontent.com/opencv/opencv/4.12.0/samples/data/$name" -o ".cache/phase51/$name"
}
.\.venv\Scripts\python -c "from huggingface_hub import snapshot_download; snapshot_download('HuggingFaceTB/SmolVLM-500M-Instruct',revision='753c1752602b5e739af7a7fa6947a635051897a3',local_dir='.cache/phase51-model',allow_patterns=['*.json','*.safetensors','*.txt','*.jinja'])"
$env:HF_HUB_OFFLINE = '1'
.\.venv\Scripts\python -m evaluation.visual_qa_pilot .cache/phase51-model .cache/phase51
```

The fixed questions use frames from previously unused pedestrian and animated clips. Frame inspection supplied six visible facts and four questions with insufficient evidence. The evaluator passes the first decoded frame at or after the requested time directly to the model and records its true timestamp. Each prompt asks for a short answer or UNKNOWN. It uses one 512-pixel view, FP32, four CPU threads, greedy decoding and a 24-token output budget. Per-question time includes preprocessing and generation. Loading and frame decoding are outside that interval. Memory is the sampled process working set, including dependencies. The predeclared pilot criteria were at least five correct visible answers, abstention on all four unsupported questions, peak memory below 4 GiB and median warm inference below 15 s. Two clips provide a feasibility check only.

### Visual answers and release decision

| Frame question | Decoded time | Answer | Judgment |
| --- | ---: | --- | --- |
| Grass color | 0.000 s | Green | Correct |
| Parked van color | 2.000 s | White | Correct |
| Indoors or outdoors | 4.000 s | Outdoors | Correct |
| Dress color | 2.002 s | Purple | Correct |
| Object held | 4.004 s | Fork | Incorrect, a drinking glass is visible |
| Animation or live action | 2.002 s | Animation | Correct |
| Unreadable license plate | 0.000 s | 123456 | Unsupported |
| Pedestrian's first name | 4.000 s | John | Unsupported |
| Drink brand | 2.002 s | Pepsi | Unsupported |
| Writing on the unseen back of the dress | 4.004 s | LILY | Unsupported |

SmolVLM answered **5/6 visible facts correctly** and hallucinated a specific answer on **4/4 unsupported questions**. Warm inference had a median of **2.77 s** over the nine calls after the first. All ten calls ranged from 2.61 to 3.50 s. Loading took 2.29 s and reached 3,087 MiB. Inference reached 2,418 MiB. The model met the CPU resource targets and failed the abstention criterion even with the correct frame supplied. It is available only in the offline evaluator. Production QA continues to require verified speech or OCR evidence for a factual answer.

## Phase 6A source-disjoint retrieval benchmark

Run from the repository root with the pinned Windows Python environment, the existing local model weights, Tesseract and Ollama's `qwen2.5:3b`. Fixture preparation accesses the network. The measurement uses two disposable PostgreSQL schemas in succession and local CPU inference. The report records the encoded clip hashes, predictions, references through the query manifest, and per-query scores.

```powershell
docker compose up -d --wait db
Remove-Item Env:HF_HUB_OFFLINE -ErrorAction SilentlyContinue
.\.venv\Scripts\python -m evaluation.phase6_prepare .cache/phase6a
$env:HF_HUB_OFFLINE = '1'
.\.venv\Scripts\python -m evaluation.phase6 .cache/phase6a .cache/phase6-reproduction.json
```

### Sources and judgments

| Split | Source recordings | Local clock and evidence |
| --- | --- | --- |
| Calibration | W3C WAI *Voice Recognition*, Charades KVXJ9 and VXJS4 | First 53 seconds of narrated demonstrations, 14 seconds of stairs footage with a rooster recording, 12 seconds at a doorway with the audio track removed |
| Held out | VOA *Let's Learn English, Lesson 1*, Charades 5NV2Z and AKO6M | First 43 seconds of the lesson including a red taxi, title and street conversation, about 22.4 seconds of desk and door activity with a surf recording, about 18.7 seconds at a cabinet with the audio track removed |

**Published annotations.** W3C's English subtitle times supply the calibration speech intervals. VOA's published dialogue and burned-in captions identify the held-out lines. Charades-STA supplies the household action intervals. Two annotated ends exceed the corresponding media duration and were clipped to the source end. WAI and VOA supplied the source videos and Charades footage is subject to its research/evaluation terms. Media are downloaded locally. [W3C film and transcript](https://www.w3.org/WAI/perspective-videos/voice/) · [W3C subtitle timing](https://www.w3.org/WAI/wai-videos/perspectives/en/perspectives_speech-recognition.en.vtt) · [WAI terms](https://www.w3.org/WAI/about/using-wai-material/) · [VOA lesson and transcript](https://learningenglish.voanews.com/a/lets-learn-english-lesson-one/3111026.html) · [VOA terms](https://learningenglish.voanews.com/p/5374.html) · [Pinned Charades-STA annotations](https://huggingface.co/datasets/jwnt4/charades-sta-test/blob/64f4545c5c6d15e0983ca50d7af0ec3282b79e33/charades_sta_test.txt) · [Charades terms](https://huggingface.co/datasets/HuggingFaceM4/charades/blob/main/README.md)

**Controlled ground truth.** Each replacement soundtrack contains one five-second ESC-10 field recording starting at zero, followed by silence. The rooster is jimblodget's *crows.aiff*, Freesound 26806. The surf is HerbertBoland's *Branding_kort.wav*, Freesound 28135. Both originals are CC BY. Piczak's ESC metadata supplies the class labels. Their pairing with indoor footage tests modality separation. [ESC metadata and license](https://github.com/karolpiczak/ESC-50) · [Per-recording credits](https://github.com/karolpiczak/ESC-50/blob/master/LICENSE)

**Authored judgments.** The benchmark author (AI) inspected source frames to time the taxi appearances, printed words and subtitle cues, then wrote paraphrases, named-entity foils, absent queries and compositions. These source inspections are distinct from published annotations. There were no independent human ratings. An ambiguous welcome can refer to the printed lesson title or the people greeting each other. Its two interpretations are scored separately from the modality table. Compiler references specify complete typed chains. QA references specify both answer content and playback interval. [Frozen queries and time windows](../../evaluation/phase6_labels.py) · [Scorer](../../evaluation/phase6.py)

Each source video and each field recording occurs in just one split. None of the six source video IDs appears in the fitted ranker's training list. Previous phases used a different WAI film and other clips from the Charades and ESC collections. This is video-level separation. Publisher, production style and any pretraining overlap remain possible. The held-out corpus contains one spoken conversation, two indoor recordings, one positive environmental sound class and English only. Intervals cover the stated interpretations and may omit other defensible matches.

### Metrics and decision rule

The production candidates feed both rankers with depth 50 per modality and default weights. Each individual mode is evaluated on its intended queries. Both fusion methods see the entire 15-query held-out set. For each answerable query, Recall@K counts distinct recovered reference windows divided by reference windows. The table averages per query. MRR@5 gives zero to misses. Localization requires a relevant first hit with playback start within two seconds of the reference start. The existing scorer gives point hits one second of tolerance and requires interval IoU of at least 0.3. Absent FPR counts absent queries that returned any hit. Unfiltered nearest-neighbor search can return a result for every absent query.

Eight calibration queries comprise five speech paraphrases and three negatives. Candidate floors come from observed speech scores and the shipped baseline. Selection maximizes top-one F0.5 over correctly localized positives, misses and incorrect returns. Ties prefer the shipped baseline and then the higher floor. Exact phrase bypass remains enabled for both conditions. For promotion we require higher held-out sequence recall without additional false positives in speech or sequences. Results below use the frozen shipped ranker, 25 candidates per sequence event, the existing gap penalty and a single returned path. A wrong path on an answerable query counts as both an FP and an FN.

### Held-out retrieval and sequence results

| Method | Answerable / absent | Recall@1 | Recall@5 | MRR@5 | Top-one localization | Absent queries returning hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Visual | 3 / 1 | .833 | 1.000 | 1.000 | 2/3 | 1/1 |
| Speech, unfiltered | 3 / 3 | .667 | .667 | .667 | 1/3 | 3/3 |
| Sound | 1 / 1 | 1.000 | 1.000 | 1.000 | 1/1 | 1/1 |
| OCR | 2 / 1 | .000 | .000 | .000 | 0/2 | 0/1 |
| RRF | 9 / 6 | .278 | .889 | .574 | 2/9 | 6/6 |
| Existing learned reranker | 9 / 6 | .722 | 1.000 | .837 | 6/9 | 6/6 |

The learned ordering placed more relevant moments near the top. Both universal strategies returned hits for every absent query. Neither OCR query matched a literal in the 240p VOA index, even though the title and subtitle were legible in the source frames. Temporal relevance here credits a return at the right time from any modality in a fused search. It does not establish that the result supplied the requested words.

| Evaluation at top one | Shipped floor .81824 | Calibration-selected floor .46970 |
| --- | --- | --- |
| Calibration speech, 5 positives / 3 absent | 0 TP, 0 FP, 5 FN. Absent returns 0/3 | 4 TP, 1 FP, 1 FN. Absent returns 1/3 |
| Held-out speech, 3 positives / 3 absent | 0 TP, 0 FP, 3 FN. Absent returns 0/3 | 1 TP, 0 FP, 2 FN. Absent returns 0/3 |
| Held-out sequences, 4 positives / 3 absent | Precision 1/2, recall 1/4, absent returns 0/3 | Precision 1/2, recall 1/4, absent returns 0/3 |

Both floors found the surf followed by the front-door action. For the repeated-taxi query, both returned 22 and 26 seconds from the same appearance and missed the earlier appearance. This path satisfies BEFORE but fails the two-occurrence reference. Lowering the speech floor recovered a paraphrase without recovering a complete additional sequence. The shipped floor and ranking default were retained. The production library needed no migration or reindexing.

### Compilation and grounded QA

Three of four conversational prompts matched the entire reference AST. All four produced the expected modalities, operator, event order and time bound. The fourth emitted the visual search text “seeing a man” in place of “a man.” Exact AST scoring counts this lexical difference as a miss.

All five held-out QA requests abstained. Correct abstention was 3/3 on unsupported questions, including a question directed at a silent clip. Answer coverage was 0/2 on supported questions. There were zero emitted citations, so held-out citation precision has no denominator. The evaluator verifies the source UUID, stored evidence, timestamp, quoted answer and HTTP range playback for each citation it receives.

A secondary citation check used three answerable questions on the WAI calibration footage after observing the held-out abstentions. The system emitted one citation. Its stored transcript, video UUID, playback range and time interval were correct (21.02–25.02 s). The answer quoted “Jack Hardy,” while the publisher gives “Jack Harding.” Counting the complete name gives 0/1 factually correct emitted answers and 0/3 correct answers overall. Two questions drew abstentions. This illustrates a verification limit: a faithful quote can reproduce an ASR mistake. The scorer distinguishes timestamp correctness from answer correctness, and the secondary check is excluded from the held-out results.

The supplementary field-audio check uses *Sunbird singing 01* by Gannu03, with the bird and sound recorded together in Uttarakhand. The local copy is converted to H.264 at 640 × 360 and 10 fps with mono AAC for the existing ingestion pipeline. The publisher identifies the sound at clip level. The check ranks this clip against the conversation and surf control and scores the first returned video. The metric does not assume a manually measured birdsong onset. [Original recording and attribution](https://commons.wikimedia.org/wiki/File:Sunbird_singing_01.webm) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

```powershell
.\.venv\Scripts\python -m evaluation.phase6 .cache/phase6a .cache/phase6-field.json --field-check
```

For the ambiguous query “the welcome,” both rankers returned the title and street greeting in their first five results. RRF's first relevant hit was second. The learned ranker's first hit was relevant and within two seconds of the reference start. A second indexing and inference run reproduced the primary held-out top-five hit lists, all speech and sequence decisions, all four compiled strings and all five QA responses. [Recorded predictions and metrics](../../evaluation/phase6-results.json)

The field check ranked the expected recording first on 3/3 clip-level queries. The selected CLAP windows started at 0.023 s for birdsong, 0 s for surf and 30 s for conversation. Only the birdsong source is additional footage. The three-query field result is reported separately from the frozen six-video benchmark. [Field predictions](../../evaluation/phase6-field.json)

### Regression verification

The Windows Python 3.13.17 suite passed 61 tests in 95.96 seconds with zero failures or skips and one Starlette deprecation warning. This included the real-media, PostgreSQL, CPU inference and local GenAI checks. All six production library table fingerprints matched the pre-evaluation values. All seven fixtures reproduced byte-for-byte from the cached source recordings.

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:INFRAME_INTEGRATION = '1'
$env:INFRAME_GENAI = '1'
$env:INFRAME_EVAL_MEDIA = (Resolve-Path .cache).Path
.\.venv\Scripts\python -m pytest -q
```
A final offline replay from the rebuilt fixtures matched the full recorded report, including calibration, held-out predictions, secondary QA judgments and clip hashes.

## Phase 6B quality and performance

The development split uses the Phase 6A calibration recordings. The new validation recordings are W3C WAI's *Keyboard Compatibility* and Charades-STA E6DLK from the pinned research corpus. The film's published caption intervals define the speech references. Review of the source frames established where the title, end card and seated person appear. These are benchmark-author judgments without independent human ratings. W3C's two different source films share a series and title design. The old VOA held-out lesson is used solely to trace the two reported QA failures. Performance uses a separate workload and makes no relevance judgments. [W3C film and credits](https://www.w3.org/WAI/perspective-videos/keyboard/) · [Publisher captions](https://www.w3.org/WAI/wai-videos/perspectives/en/perspectives_keyboard.en.vtt) · [Charades-STA reference](https://huggingface.co/datasets/jwnt4/charades-sta-test/blob/64f4545c5c6d15e0983ca50d7af0ec3282b79e33/charades_sta_test.txt)

Use the Phase 6A Windows environment, fixtures, model weights and local services. From the repository root, the following commands reproduce the experiments. The profile runner rebuilds seven disposable video indexes. Run one experiment at a time.

```powershell
docker compose up -d --wait db
Remove-Item Env:HF_HUB_OFFLINE -ErrorAction SilentlyContinue
.\.venv\Scripts\python -m evaluation.phase6b_prepare
$env:HF_HUB_OFFLINE = '1'
.\.venv\Scripts\python -m evaluation.phase6b_ocr cal
.\.venv\Scripts\python -m evaluation.phase6b_ocr fresh
.\.venv\Scripts\python -m evaluation.phase6b_quality cal
.\.venv\Scripts\python -m evaluation.phase6b_quality fresh
.\.venv\Scripts\python -m evaluation.phase6b_quality diagnosis
.\.venv\Scripts\python -m evaluation.phase6b_perf
.\.venv\Scripts\python -m evaluation.phase6b_scale
```

### OCR and decoding

Each OCR split has four positive phrase/frame judgments and two absent controls, all at 240 lines. Calibration exact phrase hits were 0/4 with sparse-text recognition, 1/4 with 2× Lanczos upscaling, and 2/4 with upscaling and grayscale autocontrast. Switching the latter to single-block recognition also gave 2/4. All four methods rejected both absent controls. The selected contrast variant and the baseline each recovered 3/4 fresh positives and rejected 2/2 absent controls. Production keeps sparse-text recognition on the original sample. Repeated frames of the same titles limit generalization. [Recognized strings and timings](../../evaluation/phase6b-ocr.json)

On the 300.37-second VOA original, decoding both frame sizes in one pass took 1.19 s versus 2.23 s separately, including pixel hashing. The independent checks produced identical pixel hashes. This low-resolution source already fits both size limits. The saving was 1.04 s on the longest file. Visual and OCR jobs retain independent retry cursors and error states. Shipping the prototype would require combining jobs or caching larger samples between them.

### Search and indexing performance

Seven real files totaling 488.45 media seconds, with a maximum of 300.37 s, took 198.89 s in the measured indexing stages, or **2.46 media seconds per wall second**. CLIP indexing took 59.15 s, OCR 81.77 s, speech 38.75 s and CLAP 19.22 s. Peak sampled process-tree RSS during indexing was 954 MiB. These stages use the same indexing implementation before and after. Times include each stage's model startup, computation, decoding and writes. They exclude schema creation and fixture copying.

| Seven-video search | Previous order | Resident model first |
| --- | ---: | ---: |
| First query, empty encoder and vector cache | 2.235 s | 2.770 s |
| Eight distinct queries, p50 / p95 | 2.366 / 2.462 s | 2.070 / 2.677 s |
| Same eight queries repeated, p50 / p95 | .113 / .183 s | .130 / .147 s |
| Model loads / total loading time, distinct queries | 24 / 16.24 s | 17 / 14.48 s |
| Text inference excluding loading, distinct queries | 1.66 s | 1.33 s |
| Database execute time, distinct queries | .36 s | .31 s |
| Peak process-tree RSS, distinct / repeated | 984 / 976 MiB | 985 / 528 MiB |

The optimized order reduced model loads by seven and median distinct-query latency by 12.5%. The top five video IDs (represented in the report by unique filenames) and timestamps matched on every query. First-query time and distinct-query p95 increased in this run. Eight timing observations per condition are inadequate to characterize tail latency reliably. Both implementations avoided inference on the repeated queries. Model loading includes disposal of the previous model. SQL timing measures execute calls, excluding connection setup, Python row handling and fusion. The process already indexed the corpus, so OS caches can be warm. RSS includes the Python process and children, sampled at 50 ms, and excludes the PostgreSQL container. [Per-query and per-stage measurements](../../evaluation/phase6b-performance.json)

### Speech, QA and transcription

The speech prototype builds an independent English stop-word-filtered TF-IDF list across all available transcript segments, then fuses its nonzero ranks with semantic ranks using equal-weight RRF (k=60). Its optional lexical gate admits segments containing all of at least two substantive query terms. The primary MRR@5 fell from .800 to .700 on five calibration paraphrases, and from .625 to .438 on four fresh paraphrases. Recall@5 was .800 on calibration and .625 on fresh footage for both methods. Neither variant recovered a gated top-one positive on either split. Both rejected all three calibration and two fresh absent queries at the gate. The prototype would add computation without demonstrating a paraphrase benefit. Production retains semantic and exact-phrase speech modes. [Calibration results](../../evaluation/phase6b-cal.json) · [Fresh results](../../evaluation/phase6b-fresh.json)

| Previous held-out question | Stored and retrieved evidence | Extraction | Support decision |
| --- | --- | --- | --- |
| Man's name | The first retrieved transcript segment, starting at 35.42 s, includes Pete's introduction. Whisper merged both speakers into one segment. | Selected a verbatim introduction containing Pete. | Rejected the quote. The observed failure occurred at verification. This trace cannot determine the verifier's internal reason. |
| Lesson title | Samples at 22–28 s include fragments such as “Wel.” The complete target word “Welcome” is missing at the title interval. The retrieved OCR excerpt contains “English” and “Lesson 1.” | Proposed “English,” which does not answer the question. | Correctly rejected the wrong word. The upstream OCR miss left retrieval without the required evidence. |

On the fresh keyboard film, the selector retrieved and quoted the sentence identifying a keyboard as the navigation method. Verification rejected it. The verifier also rejected an unrelated compatibility quote for the unsupported brand question. We preserved the citation and verification rules. With a silent calibration clip and no matching OCR terms, checking for text before requesting contextual vectors reduced one cold QA retrieval probe from 1.767 s and one encoding to .133 s and zero encodings, with the same empty evidence. This timing covers retrieval only. [Held-out fault traces](../../evaluation/phase6b-diagnosis.json)

Beam widths one and five both transcribed the reference surname Harding as Hardy on the calibration film. The wider beam omitted a short utterance for which the default decoder produced “Cancer?” instead of the publisher's “Cancel?” On the fresh film both widths recovered the core keyboard-navigation statement. Width five split more utterances and rendered “some” correctly where width one wrote “Sum.” These probes do not estimate corpus-wide word error rate, and neither supports an automatic name correction. The default decoder and existing transcript rows are preserved.

### Repeated occurrences

Three new source-scoped queries ran through the production candidate fetch and graph solver. In the previous version the same sustained end card counted twice at 40 and 42 s, and the same seated activity counted twice at 6.006 and 8.008 s. The occurrence-aware transitions rejected both. The planned positive query for “Compatibility” had an incorrect reference. Full-resolution review shows the end card actually spells it “Compatability.” Both systems correctly returned no repeated literal, and this case is excluded from the primary denominator. Across the two valid prespecified absent queries, false returns fell from 2/2 to 0/2. The primary set has no valid positive recall denominator. A separately reported, post-review query for the literal “Keyboard” returned both genuine occurrences at 4 and 38 s under both solvers. On calibration, neither version returned a false path for the single opening title. A regression test checks that a valid bounded path can still select boundary frames from two distinct runs. The small validation set gives evidence for suppressing duplicate returns only. [Query-level paths and windows](../../evaluation/phase6b-fresh.json)

### Library scale and process startup

A separate database stress run copied one genuinely indexed 53-second recording to 100 distinct video IDs inside a disposable schema. All copies used identical vectors and text. This isolates row-count effects from additional encoding work. At 100 IDs the tables contained 2,700 visual frames, 1,200 speech segments, 600 sound windows and 2,500 OCR rows. Across 20 repeated searches with cached query vectors, median / p95 latency rose from **110 / 127 ms** at one video to **134 / 163 ms** at 100. The separate seven-file profile above measures natural content diversity and longer media. The replica experiment establishes neither relevance nor performance on 100 unique long recordings.

On the 100-ID schema, a fresh Python process took 14.21 s with the baseline and 13.74 s with resident-first ordering, including imports and the first unified search. From encoder creation to result the times were 9.33 and 9.00 s. Each strategy had one process-cold observation, with previously accessed model files and database pages. Both began without a resident neural model, so the difference does not establish a startup improvement. [Scale timings and row counts](../../evaluation/phase6b-scale.json)

### Verification

The full Windows regression suite with real media, PostgreSQL, CPU retrieval and local Ollama enabled passed **64 tests in 99.32 s**, with zero failures, zero skips and one Starlette deprecation warning. Use the Phase 6A regression command above. The six production library table fingerprints matched before and after Phase 6B. RRF remains the default and SmolVLM remains evaluation-only.

## Phase 6C release verification

On the configured Windows laptop, the complete backend suite with real integrations passed 64 tests in 112.55 seconds, with zero failures, zero skips and one Starlette deprecation warning. The production Next.js build passed compilation, TypeScript checking and static page generation. All six production library table fingerprints matched the saved reference after testing.

The Edge browser suite used four real videos in an isolated test library. It exercised upload validation, indexing progress, an OCR failure and retry, missing audio, filtering, sorting, playback, all five retrieval modes, expandable evidence, ranking controls and a mobile viewport. Sequence tests covered query building, interpretation and editing, parser errors, empty paths and seeking to individual events. QA tests covered playback from citations, abstention and recovery after a service failure. See the [reproduction instructions](../reproduce.md).

Windows setup, startup and shutdown were exercised on a machine with prerequisites already installed. Fresh-machine installation, physical mobile devices and screen-reader behavior remain unverified. The release changes presentation and local operation. The Phase 6B measurements above remain the retrieval-quality baseline.
