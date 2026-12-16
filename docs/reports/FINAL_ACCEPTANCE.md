# Final local acceptance

## Scope and references

Compared against `4aeeb00` with the installed Qwen2.5:3b, CPU inference and unchanged media encoders. Edge exercised the production frontend. Fresh uploads used a disposable PostgreSQL schema, temporary storage and the real indexing worker. All measurements are single-machine observations. Search times include click through HTTP response; indexing includes upload through the first poll reporting visual and all three additional jobs ready (one-second polling). Playback time is separate.

Two sources were new to this evaluation corpus. W3C WAI's 63.72-second *Colors with Good Contrast* includes an opening title, a woman outdoors, and an older man using a tablet near 42 s. Publisher captions establish the discussion of foreground/background contrast at 20.92–25.88 s and mentions of links and icons at 25.90–30.82 s. The 5.76-second Samplelib clip shows a sunny green park and bench near a road throughout. References were established before retrieval by decoding both source files and examining W3C's captions and visual descriptions. Sound judgments require independent listening, which was unavailable in this evaluation. [W3C film, transcript and credits](https://www.w3.org/WAI/perspective-videos/contrast/) · [Samplelib video](https://download.samplelib.com/mp4/sample-5s.mp4)

## Intermittent free-offer abstention

Three consecutive requests used the exact question and editing-video ID from the report. All three returned the raw-footage offer for practicing editing. In every local trace the offer was among the candidates, Qwen selected source 3, and the support verifier accepted the answer. The cited speech cue spans 15.85–20.45 s. There is no failing trace from the personal test, so its cause remains undetermined. The QA selection and support rules were preserved.

## Fresh library and search

Both uploads reached 100% on all modalities. Complete indexing took **95.55 s** for the narrated film and **11.46 s** for the park. Filename filtering, duration sorting, opening the filtered park video and closing the player worked. Each nonempty search's first result was opened in Edge. The table judges the returned content as well as the endpoint.

| Mode and exact query | Expected | First result | Time | Judgment |
|---|---|---|---:|---|
| Visual · a leafy green park with trees and a bench | Park, 0–5.76 s | Park, 0.00 s | 951 ms | Pass |
| Visual · an older man on a sofa looking at a tablet | Contrast film, around 42 s | Contrast, 42.00 s | 100 ms | Pass |
| Speech · foreground and background colors need sufficient contrast | Contrast narration near 21 s | Matching cue at 20.70 s | 356 ms | Pass |
| Exact speech · links, icons | Contrast narration near 26–31 s | Matching words at 28.10 s | 65 ms | Pass |
| Sound · traffic passing on a road | Possible road traffic in park clip; audio reference unavailable | Park, 0.00 s | 859 ms | Unverified |
| On-screen Text · Good Contrast | Opening title | Contrast, 2.00 s | 77 ms | Pass |
| On-screen Text · lunar observatory | Absent | No matches | 53 ms | Pass |
| All · colors with good contrast | Opening title or related explanation | Contrast, 2.52 s | 1,292 ms | Pass |
| All · a green park in sunshine | Park | Contrast, 6.00 s; first three hits all from wrong film | 1,770 ms | Fail |

The park clip supplies no independently established positive speech or OCR target. The positive tests for those channels use the narrated film. The park result demonstrates a real fusion-ranking miss even though visual-only search retrieved the right clip. No ranking or encoder changes were made on this small acceptance set.

## Production QA and playback

| Exact question | Expected | Returned | Citation starts (s) | Latency (s) |
|---|---|---|---|---:|
| What does the video offer for free? | Free footage to practise editing | The video offers free raw footage that you can use to practice editing. | 15.85 | 34.89 |
| What does the video offer for free? | Free footage to practise editing | The video offers free raw footage that you can use to practice editing. | 15.85 | 23.57 |
| What does the video offer for free? | Free footage to practise editing | The video offers free raw footage that you can use to practice editing. | 15.85 | 22.33 |
| What skills does the presenter mention? | Editing and high-income skills | editing skills, video editing skills, build high income skills, content creation, highly paid skills | 0.43, 10.57, 30, 32.62, 45.98 | 21.29 |
| What durations are mentioned in the sample edit? | 5, 10 and 20 years | five years, 10 years, 20 years | 55.1, 56.94, 58 | 23.71 |
| What does the presenter ask viewers to do at the end? | Like, subscribe, bell | The presenter asks viewers to like, subscribe, and hit the bell icon to stay updated. | 71.52 | 19.85 |
| How long does a sounding rocket flight last? | Approximately 15 minutes | Soundy rocket lights last about 15 minutes. | 22.24 | 22.26 |
| What kind of trajectory does a sounding rocket follow? | Parabolic flight | Sounding rockets follow a parabolic trajectory, reaching the top of the atmosphere and coming back down. | 18.32, 22.24 | 23.73 |
| What is the presenter's phone number? | Abstain | Abstained | — | 14.82 |
| What is the presenter's bank account number? | Abstain | Abstained | — | 14.67 |
| What is the presenter's home address? | Abstain | Abstained | — | 13.45 |

Peak sampled backend and Ollama resident memory was **2901 MiB** across fresh indexing and retrieval. The sampler collected 602 observations at approximately 250 ms, adding each unique server or child process once. This excludes Edge, PostgreSQL and the OS, and shared resident pages can be counted in more than one process.

## Summary decision

A bounded pilot asked Qwen for four cited paraphrases on each production film and made a separate support check on each film's claims and quotations. Only 4/8 proposed claims passed that model check. Manual inspection confirmed a substantive scope error: the rocket pilot described an alternative to launching satellites, while its linked quotation concerned launching science. The editing pilot also inferred a target audience beyond its citations. A boolean support check by the generating model is not independent ground truth.

The shipped summary instead uses Qwen's draft topics to retrieve original statements. References can come from the same timeline segment. A draft with invented wording cannot insert that wording into a bullet. The previous extractive rendering and original playback intervals are preserved. Topic coverage and ASR quality still need to be judged separately from quotation fidelity.

## Lifecycle

The baseline reproduced Windows 10054 errors after Edge range playback. In the installed CPython 3.13 proactor transport, a reset during socket shutdown raises before socket close and server detach. A detached-listener wait can consequently remain outstanding while the application owns its process lock. The actual lock timeout was observed in Phase 3.1; this run reproduced the transport exception but the baseline stop itself completed in 1.00 s. The Windows-only launcher now uses the standard asyncio selector loop. Worker shutdown, database persistence and supervisor ownership remain unchanged.

After multiple QA requests and playback seeks, the patched launcher stopped in 0.78 s and restarted successfully. An isolated application request pointed the existing Ollama client at a closed loopback port. It returned HTTP 503 with the model-service diagnostic. Restoring the endpoint in the same backend process returned HTTP 200, the correct free-offer answer and the 15.85 s citation. The user's Ollama service remained running. Successful abstentions returned HTTP 200 and no citations.
## Repeating the checks

The [W3C MP4](https://media.w3.org/wai/perspective-videos/colors-with-good-contrast.mp4) has SHA-256 `9f37748385f670d3fafbe3dba32f9b24e0e90e3bb970115492dde592ea327d34`. The Samplelib clip has SHA-256 `05bd857af7f70bf51b6aac1144046973bf3325c9101a554bc27dc9607dbbd8f5`. Use the publisher's [timed captions](https://www.w3.org/WAI/wai-videos/perspectives/en/perspectives_contrast.en.vtt) and the exact queries above for comparison. Both videos and private diagnostic traces are excluded from Git.

On Windows, after the README setup and recorded test fixture preparation:

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:INFRAME_INTEGRATION = '1'
$env:INFRAME_GENAI = '1'
$env:INFRAME_EVAL_MEDIA = (Resolve-Path .cache).Path
.\.venv\Scripts\python.exe -m pytest -q
Push-Location frontend
npm run build
Pop-Location
.\scripts\start.ps1
```

For a lifecycle check, open a cited result in Edge, seek, close playback and submit another QA request. From a second terminal run `.\scripts\stop.ps1 -KeepDatabase`, then restart normally. Private request tracing is opt-in as documented in the [QA report](PHASE_3_1_REPORT.md).
## Final summary and fresh QA observations

**Sounding rockets** · 14.57 s

- Here at NASA, we're kind of known for launching things, like sounding rockets. (0 s)
- Unlike larger rockets, launching satellites are people, which can be hundreds of feet tall, sounding rockets are about 40 to 80 feet tall. (9.68 s, 13.44 s)
- Because the flights are so short, and the rockets are often reusable, sounding rockets offer a quick, low-cost way to take measurements of Earth's atmosphere, the Sun, X-rays in the universe, and so much more. (30 s, 33.24 s, 37.04 s)
- NASA's Wall-Up's flight facility oversees our sounding rockets program. (44.92 s)

**Editing footage** · 14.47 s

- Want some free raw videos to practice your editing skills? (0.43 s)
- Stick around to see a sample edit I made with one of these clips. (7.75 s)
- A high income skill could be content creation, it could be sales, it could be copywriting. (32.62 s, 34.9 s)
- So please do not get caught up in short term fads, short term trends, ask yourself, if I learned this skill today, will this pay dividends in five years, 10 years, 20 years? (48.38 s, 51.78 s, 53.7 s, 55.1 s, 56.94 s)

All 31 production QA and summary citation visits were checked against their source rows and playback times. Each summary bullet appeared once in its default visible card.

| Fresh video and exact request | Expected | Actual | Time |
|---|---|---|---:|
| contrast initial · What colors need sufficient contrast? | Foreground and background colors | Colorswith Good Contrast, Colours with good contrast, Colors with Good Contrast, good colours (2 s, 2.5 s, 4 s, 42.2 s) | 24.55 s |
| contrast initial · What is the narrator's bank account number? | Abstain | Abstained | 13.14 s |
| street initial · What is the address of this park? | Abstain | Abstained | 0.13 s |
| contrast retest · What colors need sufficient contrast? | Foreground and background colors | Good design means sufficient contrast between foreground and background colours. (20.7 s) | 18.93 s |
| contrast retest · summary | Explain design contrast and accessibility | There's something about great design that allows it to go practically unnoticed. (4.78 s, 7.62 s) / Choosing colours with poor contrast makes navigating, reading, and interacting a real pain. (14.74 s, 18.26 s) / Good design means sufficient contrast between foreground and background colours. (20.7 s) / And this is essential that people with low contrast sensitivity, which becomes more common as we age. (35.32 s, 40.32 s) | 13.24 s |
| street retest · summary | Abstain unless useful text exists | Abstained | 0.07 s |


## Final verification and limitations

- The complete backend suite passed **51 tests in 121.46 s**, with one Starlette dependency deprecation warning. The Next.js production build succeeded.
- The running frontend and library API both returned HTTP 200 after restart. The four original library entries remained present, all six production table fingerprints matched, and the backend process had diagnostic tracing disabled.
- The plural-routing retest recovered the foreground/background relationship at 20.70 s. Explicit list questions about skills and durations still returned multiple cited values.
- The editing summary recovered the main free-footage offer. The rocket summary covered size and scientific uses but omitted trajectory and flight duration. Both details were available through direct QA. Extractive wording preserves ASR errors, including the launch-site name.
- The personal free-offer abstention remains unexplained without a failing trace. The park miss in unified search and unverified sound correctness remain limitations of this acceptance run.
