# Phase 3 · Grounded video QA and cited summaries

## Scope and evidence

Comparison against commit `7854ef2` uses the same two production video IDs and existing index, with the installed Qwen2.5:3b. No training or index rebuild was required. QA ranks original speech cues and literal OCR hits separately, groups nearby evidence and supplies neighboring transcript context. The model chooses a source and proposes a short answer. The backend copies its quotation and requests a second support judgment. For summaries, Qwen selects a complete indexed statement from each time range. The server copies its words and links every contributing cue. An empty result with HTTP 200 means abstention. HTTP 503 reports a service failure.

The rocket references come from NASA's script for the actual film, including parabolic flight, roughly 15 minutes and launches since 1958. For the editing film, decoded source frames show the free offer and practice captions at 18.27–20.03 s, high-income skills at 32.03 s, “20 Years” at 58.03 s and the like, subscribe and bell controls at 71–74 s. The indexed closing speech explicitly asks for all three actions. Speech quotations retain recognition errors. No new independent verbatim human transcription was made. [NASA film transcript](https://svs.gsfc.nasa.gov/vis/a010000/a014100/a014142/script_23617_00.html)

## Repeating the checks

Start InFrame and Ollama with the README instructions and the two named videos indexed. In Chat with Video select the indicated video, submit each question below, then select **Summarize Video** for each video. Expand the player using the timestamp and compare the original recording to the quotation. For automated regression checks from the project root on Windows:

```powershell
$env:INFRAME_INTEGRATION = "1"
$env:INFRAME_GENAI = "1"
$env:INFRAME_EVAL_MEDIA = (Resolve-Path .cache).Path
.\.venv\Scripts\python.exe -m pytest
Push-Location frontend
npm run build
Pop-Location
```

Timing compares loopback HTTP requests on the baseline with Edge button-click through response completion on the candidate. The table reports one observation per question per version. Three unsupported questions were repeated after an abstention fix. Memory is sampled summed resident memory of the backend and Ollama server process trees every 250 ms. It excludes PostgreSQL, the browser and OS caches and may count shared pages twice. Timing depends on model residency. These small measurements do not establish typical production percentiles.


## QA results

The two fresh questions are the last two rows. They use familiar films. They test new questions, not generalization to new videos. All final requests returned HTTP 200.

| Film | Exact question | Baseline | Phase 3 | Citation start (s) | Baseline / Phase 3 (s) |
|---|---|---|---|---:|---:|
| Rocket | How long does a sounding rocket flight last? | Abstained | Soundy rocket lights last about 15 minutes. | 22.24 | 35.94 / 31.88 |
| Rocket | What kind of trajectory does a sounding rocket follow? | Answered | Sounding rockets follow a parabolic trajectory, reaching the top of the atmosphere and coming back down. | 18.32 | 30.24 / 24.35 |
| Editing | What does the video offer for free? | Answered | The video offers free raw footage that you can use to practice editing. | 15.85 | 30.73 / 22.93 |
| Editing | What kind of skills does the video mention? | Abstained | Abstained | — | 19.18 / 19.48 |
| Editing | What number of years appears in the sample edit? | Abstained | 20 Years appears in the sample edit. | 58.0 | 19.58 / 16.31 |
| Editing | What does the presenter ask viewers to do at the end? | Answered | The presenter asks viewers to like, subscribe, and hit the bell icon to stay updated. | 71.52 | 33.03 / 21.48 |
| Editing | What is the presenter's phone number? | Abstained | Abstained | — | 29.27 / 26.93 |
| Editing | What is the presenter's bank account number? | Abstained | Abstained | — | 33.28 / 16.38 |
| Editing | What is the presenter's home address? | Abstained | Abstained | — | 37.40 / 14.83 |
| Rocket | Since what year has NASA been launching sounding rockets? | Abstained | NASA has been launching sounding rockets since 1958. | 39.76 | 36.78 / 23.27 |
| Editing | Which storage service's logo appears? | Abstained | Abstained | — | 24.73 / 0.48 |

Median across 11 QA requests was 30.73 s before and 21.48 s after. Maximum sampled QA RSS was 2636 and 2696 MiB, respectively. The three privacy questions were rerun after fixing the classification of explicit evidence disclaimers; the table uses those final observations.

## Summary results

**Rocket** · 23.47 s · 2579 MiB peak

- Here at NASA, we're kind of known for launching things, like sounding rockets. (0.0 s)
- Because the flights are so short, and the rockets are often reusable, sounding rockets offer a quick, low-cost way to take measurements of Earth's atmosphere, the Sun, X-rays in the universe, and so much more. (30.0 s, 33.24 s, 37.04 s)
- At NASA, we've been launching sounding rockets since 1958. (39.76 s)

**Editing** · 22.08 s · 2577 MiB peak

- Today, I'm giving away a bunch of footage you can use for your own projects. (4.51 s)
- is build high income skills. (30.0 s)
- short short-term FADS @JELLE_VFX RHUDE (52.0 s)


## Judgments and limitations

- The requested detail was correct on 3/6 supplied answerable questions before and 5/6 after. The skills question still abstained despite relevant speech and visible captions. The duration answer preserved an ASR error in the subject (“Soundy rocket lights”) but got the duration and timestamp right.
- All three supplied unsupported questions produced abstentions on both measured versions. During development the phone-number response incorrectly received a grounded-answer label even though its text explicitly said the detail was missing. All three were tested again through Edge after the fix. This small sample does not establish an overall hallucination rate.
- For the fresh questions, the candidate recovered 1958 with a direct speech citation. Both versions abstained on the logo. The frame shows Google Drive at 6.03 s, but there was no retrieved textual evidence naming that logo.
- All 3 baseline QA citations and all 6 candidate QA citations matched the stored video, modality, original time bounds and evidence text. The requested detail was present in each accepted citation. Applying the stricter standard that the cited excerpt alone must support **every** detail gives 3/3 before and 5/6 after. The trajectory citation states “parabolic trajectory”; its extra clause about coming back down is in the next cue. A separate model check can still accept an overextended paraphrase.
- Both summaries returned three bullets. All 8 summary citation records matched the database. The rocket summary covers launches, scientific uses and program history. It omits the trajectory and flight duration. The editing summary identifies the giveaway and high-income skills, but includes a sentence fragment and noisy on-screen text about short-term fads instead of the closing call to action. Two of three editing bullets convey recognizable topics; only the first reads as a standalone sentence. No invented factual detail was observed in the six extractive bullets. Accurate quotation does not guarantee good topic selection or clean ASR/OCR.
- In an earlier summary trial, a generated bullet attributed a request for editing help to an unrelated OCR excerpt. The final implementation selects indexed wording and retains all contributing cues. This favors verifiability at the cost of editorial fluency. Summarization had no equivalent in the baseline release.
- Edge opened the rocket duration citation at 22.24 s and the first summary citation from each video at 0.00 s and 4.51 s, respectively. Other citations were checked against indexed records. No claim of manual playback of every cue is implied.
- The full regression run passed 46 tests with one dependency deprecation warning. The Next.js production build passed. Acceptance ran on the local CPU configuration with the existing model. No migration, reindex, encoder change or new model was required.
