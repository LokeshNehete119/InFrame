# Phase 3.1 · Grounded QA and summary acceptance

## Evidence and method

Baseline `d432ebd` and candidate use the installed CPU Qwen2.5:3b, the same encoders, and the same production indexes. The two reworded baseline questions were measured directly against the running baseline API. Other baseline observations come from the [Phase 3 browser report](PHASE_3_REPORT.md). Candidate measurements use actual Edge clicks through completion of the HTTP response. Citation playback was checked separately from latency. Each timing is a single observation with model residency, CPU load and browser overhead uncontrolled.

The editing film's decoded frames show 5 years at 56.67 s, 10 years at 57.20 s and 20 years at 57.70–58.03 s. Of those three values, only “20 Years” is legible in the stored RapidOCR text (58.00 s). The transcript says “will this pay dividends in five years,” at 55.10–56.94 s and “10 years, 20 years?” at 56.94–58.22 s. An OCR-only answer claiming three detections would misrepresent the index. The Phase 3 report records independent frame checks for editing skills, the free offer and closing actions and the NASA film's reference script.

The previous retriever searched for individual question words, merged hits from each two-second bucket and asked the model to choose one source. The baseline replay of the durations question returned **10 and 20 years**, both from one cue, while the reported user session returned only 20. Phase 3.1 retrieves time-unit mentions independently of the queried numbers. Plural noun queries can also retrieve mentions beyond the semantic top hits. The model proposes verbatim phrases tied to individual sources. The server checks each phrase against its source and verifies the resulting list against the quotations before returning it. Citations keep the original ASR intervals or OCR instants.

The duplicate summary came from rendering both the extractive sentence and its source blockquote in the same card. The frontend now shows the sentence once with timestamp buttons. Longer original excerpts are available on disclosure. Identical quotations use the visible sentence itself. The backend deduplicates normalized statements, filters short or incomplete speech, prefers speech in each timeline third and permits useful OCR in windows without usable speech. Candidate priority uses recurring content words and length normalization. One structured Qwen call selects from all three periods, with valid IDs constrained separately for each period. The server assembles the actual words and citations from selected sources.

## Reproducing local diagnostics

With the app stopped, set the following in a development PowerShell session and start the normal application. Each request writes one private JSON file beneath the ignored `.cache/qa-traces` directory. The file contains the query, video ID, candidates, selected evidence, prompts, raw model replies, support verdict if requested, final citations and stage timings in milliseconds. An early abstention or an extractive summary can have zero verification time. Total time includes in-process overhead. Keep these files local because they include indexed media text. To disable tracing, remove the variable and restart.

```powershell
$env:INFRAME_QA_TRACE = '1'
.\scripts\start.ps1
```

Regression commands assume the recorded fixtures from EVALUATION.md are present.

```powershell
$env:INFRAME_INTEGRATION = '1'
$env:INFRAME_GENAI = '1'
$env:INFRAME_EVAL_MEDIA = (Resolve-Path .cache).Path
.\.venv\Scripts\python.exe -m pytest -q
Push-Location frontend
npm run build
Pop-Location
```

## QA acceptance in Edge

| Question | Returned answer | Citation starts (s) | Baseline → current (s) | Retrieval / generation / verification (s) |
|---|---|---|---|---|
| How long does a sounding rocket flight last? | Soundy rocket lights last about 15 minutes. | 22.24 | 31.88 → 19.36 | 0.39 / 12.65 / 6.23 |
| What kind of trajectory does a sounding rocket follow? | Sounding rockets follow a parabolic trajectory, reaching the top of the atmosphere and coming back down. | 18.32, 22.24 | 24.35 → 21.44 | 0.55 / 14.27 / 6.56 |
| What does the video offer for free? | The video offers free raw footage that you can use to practice editing. | 15.85 | 22.93 → 19.88 | 0.46 / 13.32 / 6.04 |
| What skills does the presenter mention? | editing skills, video editing skills, build high income skills, content creation, highly paid skills | 0.43, 10.57, 30.0, 32.62, 45.98 | 18.92 → 17.72 | 0.39 / 12.68 / 4.62 |
| What durations are mentioned in the sample edit? | five years, 10 years, 20 years | 55.1, 56.94, 58.0 | 21.14 → 26.35 | 5.35 / 14.98 / 3.90 |
| What does the presenter ask viewers to do at the end? | The presenter asks viewers to like, subscribe, and hit the bell icon to stay updated. | 71.52 | 21.48 → 17.85 | 0.47 / 10.91 / 6.39 |
| What is the presenter's phone number? | Abstained | — | 26.93 → 13.56 | 0.49 / 13.02 / 0.00 |
| What is the presenter's bank account number? | Abstained | — | 16.38 → 13.08 | 0.42 / 12.62 / 0.00 |
| What is the presenter's home address? | Abstained | — | 14.83 → 12.07 | 0.37 / 11.66 / 0.00 |

Median across these nine observations was 21.48 s before and 17.85 s after.

## Summaries

**GG_SoundingRocket_Final.mp4** · 7.80 s (baseline 23.47 s).

- Here at NASA, we're kind of known for launching things, like sounding rockets. (0 s)
- Because the flights are so short, and the rockets are often reusable, sounding rockets offer a quick, low-cost way to take measurements of Earth's atmosphere, the Sun, X-rays in the universe, and so much more. (30 s, 33.24 s, 37.04 s)
- We've launched an at-wallops as well as around the world, from Australia to Alaska, giving everyone from experienced researchers to students a chance to launch their science. (47.92 s, 51.96 s)

**FREE Raw Footage For Your Edits!.mp4** · 7.72 s (baseline 22.08 s).

- If you're new here, I'm Jellie, and I love helping people improve their video editing skills. (10.57 s)
- So please do not get caught up in short term fads, short term trends, ask yourself, if I learned this skill today, will this pay dividends in five years, 10 years, 20 years? (48.38 s, 51.78 s, 53.7 s, 55.1 s, 56.94 s)
- Don't forget to like, subscribe, and hit the bell icon so you don't miss any updates. (71.52 s)

**W3C Keyboard Compatibility** · 9.41 s (fresh summary evaluation).

- Many people use only the keyboard to navigate websites, either through preference or circumstance. (10 s)
- Whether it's temporarily limited mobility, a permanent physical disability, or simply a broken mouse, the result is the same. (17 s)
- Web Accessibility, Essential for Sum, Useful for All. (31.68 s)

## Acceptance judgments

- **QA.** All six answerable requests returned the requested core information. The free-offer answer identifies practice footage; it does not explicitly say “personal projects.” The skills answer includes both editing and high-income skills, but repeats the concept of editing and includes a generic “highly paid skills” phrase. These are supported excerpts, and the answer would benefit from tighter wording. The rocket duration is correct despite a garbled ASR subject. The trajectory answer now links the adjacent cue that supports its final clause. All three unsupported questions abstained without citations. The duration list took longer than the baseline's incomplete response.
- **Rocket summary.** Three distinct statements cover the subject, the research purpose, and who can launch experiments. The first is introductory and the third preserves an ASR error around Wallops. Flight duration and trajectory are omitted. The statements are traceable to the film, with no newly generated factual claims.
- **Editing summary.** Three distinct speech statements cover the presenter, the sample's long-term skills advice and the closing request. This removes the baseline's incomplete “is build high income skills” and stray OCR watermark text. The middle sentence is long, and the opening misses the free-footage offer. Coverage remains partial.
- **Fresh summary.** W3C's *Keyboard Compatibility* was new to this summary evaluation and had previously featured in retrieval tests. It was indexed and served in a disposable schema. Source frames and publisher captions establish keyboard-only navigation, mobility limitations, a broken mouse and the need for keyboard-operable sites. The first two bullets cover the users and examples. The middle bullet depends on context and the summary misses the explicit website-design requirement. The final bullet reproduces “Sum” for the spoken “some.” [Film and publisher captions](https://www.w3.org/WAI/perspective-videos/keyboard/)
- **Rendering and citations.** Across three summaries, all nine bullet texts appeared once each in the default visible cards. Across QA and summaries, all 29 returned citation visits matched the stored quotation, modality, video and time bounds. Edge opened each citation and reached the target within 0.4 s. Verification checked extractive provenance separately from topic selection and transcription quality.
- **Latency and safeguards.** One Qwen call per summary replaced up to three. QA still uses an independent support call for accepted answers. A declined answer can finish without this call. The median is descriptive; the runs do not isolate every source of timing variation. The bounded list retriever is intended for short videos and modest lists. It can miss values outside its candidate budget or questions whose phrasing does not trigger list retrieval.
- **Regression and integrity.** 49 backend tests passed, including recorded-media and local-model integration tests, with one dependency deprecation warning. The Next.js production build passed. All six production table counts and row hashes matched across the isolated fixture and regression runs. Four existing video IDs were preserved. No encoder, model weight, index or media migration was required.
- **Local restart observation.** After repeated Edge playback, two test-server shutdowns stopped listening but held the process lock. The stalled app processes were released and normal startup succeeded with PostgreSQL left running. This audit did not establish the cause. Development tracing was disabled for the final running app.
