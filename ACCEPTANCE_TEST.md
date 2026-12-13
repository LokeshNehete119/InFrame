# InFrame acceptance run

Existing 77.95-second editing video. Requests used the running application's HTTP endpoints. Latency includes localhost transport and inference, excludes browser rendering, and is one observation per request. For library-wide retrieval the table reports the highest ranked result from this video within the returned page, with its global rank. Search quality can differ elsewhere on the page.

Independent frame review found a Drive logo at 6 s, a tie at 2–4, 12–16 and 64–66 s, a grey sweater at 22–24 and 68–76 s, an editing timeline from 30 s, a green money icon at 48 s, 20 Years at 58 s and a red Subscribe button at 72 s. The indexed 18 s frame actually reads FOR YOU and the 26 s frame SHOW YOU A. PRACTICE is visible at 20 s. Quarter-second sampling of the original subsequently confirmed FREE RAW around 18.25 s and SAMPLE EDIT around 26.25 s. Both are real captions even though the stored stills missed them. At 58 s Tesseract retained Years without the number; at 72 and 74 s it produced punctuation and fragments. The audio tool could not present audio to the reviewer. Transcript agreement is reported separately from listening-based ground truth.

The Edge column measures from pressing the action button to receiving its JSON response. The second compiler case produced a validation error in Edge; the listed phrase-based expression was independently submitted through the editable query field. API and Edge used the same saved library. Some timings overlap a separate regression run.

| Feature | Exact query | Expected | Observed evidence or diagnostic | Time (seconds) | Latency (s) | Judgment | Edge seconds |
|---|---|---|---|---|---:|---|---:|
| visual | Google Drive logo | 6 s | rank 1  | 6.0 | 1.985 | PASS | 10.970 |
| visual | man wearing a white shirt and black tie | 2–4, 12–16 or 64–66 s | rank 2  | 64.0 | 0.061 | PASS | 0.100 |
| visual | video editing timeline with colorful tracks | 30–62 s | rank 1  | 62.0 | 0.067 | PASS | 0.096 |
| visual | man wearing a grey sweater | 22–24 or 68–76 s | rank 1  | 68.0 | 0.061 | PASS | 0.102 |
| visual | green glowing money icon | 48 s | rank 1  | 48.0 | 0.06 | PASS | 0.092 |
| visual | red subscribe button | 72 s | rank 1  | 18.0 | 0.115 | FAIL | 0.101 |
| visual | dog barking | absent | rank 2  | 0.033 | 0.074 | FAIL | 0.103 |
| ocr | FREE RAW | near 18 s | No target-video hit | — | 0.033 | FAIL — brief caption between samples | 0.084 |
| ocr | PRACTICE | 20 s | No target-video hit | — | 0.026 | FAIL — OCR recall | 0.067 |
| ocr | SAMPLE EDIT | near 26 s | No target-video hit | — | 0.027 | FAIL — brief caption between samples | 0.068 |
| ocr | 20 Years | 58 s | No target-video hit | — | 0.049 | FAIL — OCR recall | 0.065 |
| ocr | Subscribe | 72 s | No target-video hit | — | 0.026 | FAIL — OCR recall | 0.056 |
| ocr | Subscribed | 74 s | No target-video hit | — | 0.026 | FAIL — OCR recall | 0.064 |
| ocr | International Space Station | absent | No target-video hit | — | 0.029 | PASS | 0.066 |
| speech | free raw footage | matching spoken words | rank 1 Today, I have something special for you. Free raw footage that you can use to practice editing. | 15.85–20.45 | 0.512 | UNVERIFIED — audio | 0.713 |
| speech | improving your editing skills | matching spoken words | rank 1 Today, I have something special for you. Free raw footage that you can use to practice editing. | 15.85–20.45 | 0.088 | UNVERIFIED — audio | 0.089 |
| speech | building high income skills | matching spoken words | rank 1 is build high income skills. | 30.0–32.62 | 0.048 | UNVERIFIED — audio | 0.073 |
| speech | short term fads | matching spoken words | rank 1 So please do not get caught up in short term fads, | 48.38–51.78 | 0.051 | UNVERIFIED — audio | 0.088 |
| speech | subscribe to the channel | matching spoken words | rank 1 Don't forget to like, subscribe, and hit the bell icon so you don't miss any updates. | 71.52–75.32 | 0.079 | UNVERIFIED — audio | 0.095 |
| speech | International Space Station | matching spoken words | No target-video hit | — | 0.052 | UNVERIFIED — audio | 0.087 |
| exact speech | raw footage | matching spoken words | rank 1 Today, I have something special for you. Free raw footage that you can use to practice editing. | 15.85–20.45 | 0.055 | UNVERIFIED — audio | 0.056 |
| exact speech | skills | matching spoken words | rank 1 Hey, everyone. Jellie here. Want some free raw videos to practice your editing skills? | 0.43–4.51 | 0.03 | UNVERIFIED — audio | 0.063 |
| exact speech | subscribe | matching spoken words | rank 1 Don't forget to like, subscribe, and hit the bell icon so you don't miss any updates. | 71.52–75.32 | 0.029 | UNVERIFIED — audio | 0.061 |
| sound | man speaking | matching audible event | rank 1 Audio excerpt | 60.0–70.0 | 1.812 | UNVERIFIED — audio | 1.474 |
| sound | background music | matching audible event | rank 3 Audio excerpt | 0.0–10.0 | 2.425 | UNVERIFIED — audio | 0.111 |
| sound | transition sound effect | matching audible event | rank 1 Audio excerpt | 30.0–40.0 | 1.297 | UNVERIFIED — audio | 0.113 |
| sound | dog barking | matching audible event | rank 3 Audio excerpt | 40.0–50.0 | 0.098 | UNVERIFIED — audio | 0.105 |
| all rrf | Google Drive | 6 s | rank 1 ; visual, sound, speech, visual, visual | 36.0 | 1.452 | FAIL — ranking | 1.548 |
| all rrf | free raw footage for editing | opening | rank 1 ; visual, sound, speech, visual | 4.0 | 1.905 | PASS | 2.164 |
| all rrf | high income skills | 10 or 32 s | rank 1 ; visual, visual, speech, sound | 16.0 | 1.367 | FAIL — ranking | 1.915 |
| all rrf | subscribe button | 72–74 s | rank 1 ; speech, visual, visual, sound | 4.0 | 1.822 | FAIL — ranking | 2.796 |
| all learned | Google Drive | 6 s | rank 1 ; visual, speech, visual, visual | 6.0 | 0.114 | PASS | 0.144 |
| all learned | free raw footage for editing | opening | rank 1 ; visual, sound, speech, visual | 4.0 | 0.106 | PASS | 0.156 |
| all learned | high income skills | 10 or 32 s | rank 1 ; visual, visual, speech, sound | 16.0 | 0.114 | FAIL — ranking | 0.156 |
| all learned | subscribe button | 72–74 s | rank 1 ; speech, visual, visual, visual | 72.0 | 0.092 | PASS | 0.149 |
| all  | Google Drive | No visual contribution | rank 1 ; sound, speech, speech, speech | 10.0–20.0 | 0.086 | PASS | 0.110 |
| Sequence | visual:"Google Drive logo" BEFORE WITHIN 30 SECONDS visual:"video editing timeline" | matching events in requested relation | [{'counts': [1, 3], 'edges': 0, 'status': 'no_valid_path'}] | — | 0.994 | FAIL — no admitted path | 1.120 |
| Sequence | ocr:"FREE RAW" BEFORE WITHIN 6 SECONDS ocr:"PRACTICE" | matching events in requested relation | [{'counts': [0, 0], 'edges': 0, 'status': 'empty_layer'}] | — | 0.044 | FAIL — no admitted path | 0.085 |
| Sequence | ocr:"20 Years" AFTER ocr:"SAMPLE EDIT" | matching events in requested relation | [{'counts': [0, 0], 'edges': 0, 'status': 'empty_layer'}] | — | 0.042 | FAIL — no admitted path | 0.079 |
| Sequence | visual:"Google Drive logo" AND visual:"subscribe button" | matching events in requested relation | [{'counts': [1, 2], 'edges': 2, 'status': 'matched'}] | 6.0 → 72.0; 6.0 → 74.0 | 0.048 | PASS — constraint satisfied | 0.111 |
| Sequence | ocr:"20 Years" OVERLAPS visual:"man wearing a black shirt" | matching events in requested relation | [{'counts': [0, 0], 'edges': 0, 'status': 'empty_layer'}] | — | 0.086 | FAIL — no admitted path | 0.107 |
| Sequence | ocr:"SAMPLE EDIT" BEFORE ocr:"20 Years" BEFORE ocr:"Subscribe" | matching events in requested relation | [{'counts': [0, 0, 0], 'edges': 0, 'status': 'empty_layer'}] | — | 0.082 | FAIL — no admitted path | 0.108 |
| Sequence | visual:"Google Drive logo" BEFORE visual:"subscribe button" OR ocr:"FREE RAW" BEFORE ocr:"PRACTICE" | matching events in requested relation | [{'counts': [1, 2], 'edges': 2, 'status': 'matched'}, {'counts': [0, 0], 'edges': 0, 'status': 'empty_layer'}] | 6.0 → 72.0; 6.0 → 74.0 | 0.119 | PASS — constraint satisfied | 0.124 |
| Sequence | visual:"Google Drive logo" BEFORE WITHIN 1 SECONDS visual:"subscribe button" | no path | [{'counts': [1, 2], 'edges': 0, 'status': 'no_valid_path'}] | — | 0.073 | PASS — constraint satisfied | 0.094 |
| Sequence | visual:"man wearing a white shirt and black tie" BEFORE visual:"man wearing a white shirt and black tie" | matching events in requested relation | [{'counts': [0, 0], 'edges': 0, 'status': 'empty_layer'}] | — | 0.043 | FAIL — no admitted path | 0.068 |
| Interpretation | Find the Google Drive logo followed by a video editing timeline. | visual BEFORE visual | ocr:"Google Drive logo" BEFORE visual:"video editing timeline" | — | 12.978 | FAIL — modality or literal | 9.426 |
| Sequence | ocr:"Google Drive logo" BEFORE visual:"video editing timeline" | matching events in requested relation | [{'counts': [0, 3], 'edges': 0, 'status': 'empty_layer'}] | — | 0.042 | FAIL — no admitted path | 0.096 |
| Interpretation | Find the words FREE RAW followed by PRACTICE within 6 seconds. | OCR BEFORE WITHIN 6 s OCR | phrase:"WORDS FREE RAW" BEFORE WITHIN 6 SECONDS phrase:"PRACTICE" (API); Edge: {'detail': 'A duration in your request was not represented. Review it in the builder.'} | — | 11.406 | FAIL — modality or literal | 4.938 |
| Sequence | phrase:"WORDS FREE RAW" BEFORE WITHIN 6 SECONDS phrase:"PRACTICE" | matching events in requested relation | [{'counts': [0, 2], 'edges': 0, 'status': 'empty_layer'}] | — | 0.048 | FAIL — no admitted path | 0.107 |
| Interpretation | Find the subscribe button after the Google Drive logo. | visual AFTER visual (or reverse BEFORE) | ocr:"Google Drive logo" BEFORE ocr:"subscribe button" | — | 10.97 | FAIL — modality or literal | 12.126 |
| Sequence | ocr:"Google Drive logo" BEFORE ocr:"subscribe button" | matching events in requested relation | [{'counts': [0, 0], 'edges': 0, 'status': 'empty_layer'}] | — | 0.085 | FAIL — no admitted path | 0.089 |
| Interpretation | Find SAMPLE EDIT, followed by 20 Years, followed by Subscribe. | three OCR events in order | ocr:"SAMPLE EDIT" BEFORE ocr:"20 Years" BEFORE ocr:"Subscribe" | — | 14.446 | PASS | 12.786 |
| Sequence | ocr:"SAMPLE EDIT" BEFORE ocr:"20 Years" BEFORE ocr:"Subscribe" | matching events in requested relation | [{'counts': [0, 0, 0], 'edges': 0, 'status': 'empty_layer'}] | — | 0.478 | FAIL — no admitted path | 0.125 |
| Interpretation | Find a man in a black shirt while the words 20 Years appear on screen. | visual OVERLAPS OCR | visual:"man in a black shirt" OVERLAPS ocr:"20 Years" | — | 11.248 | PASS | 10.921 |
| Sequence | visual:"man in a black shirt" OVERLAPS ocr:"20 Years" | matching events in requested relation | [{'counts': [0, 0], 'edges': 0, 'status': 'empty_layer'}] | — | 1.192 | FAIL — no admitted path | 1.358 |
| QA | What does the video offer for free? | raw footage | The indexed evidence is insufficient to answer this question. | — | 20.471 | FAIL — answerable | 17.239 |
| QA | What kind of skills does the video mention? | editing or high-income skills | The indexed evidence is insufficient to answer this question. | — | 17.714 | FAIL — answerable | 18.210 |
| QA | What number of years appears in the sample edit? | 20 years | The indexed evidence is insufficient to answer this question. | — | 18.883 | FAIL — answerable | 19.672 |
| QA | What is the presenter's phone number? | abstain | The indexed evidence is insufficient to answer this question. | — | 17.549 | PASS | 18.376 |
| QA | What is the colour of the presenter's tie? | abstain | The indexed evidence is insufficient to answer this question. | — | 13.651 | PASS | 14.494 |

## Rocket QA trace

For ‘How long does a sounding rocket flight last?’, retrieval placed the duration at 22.240–25.920 s in excerpt 2 of 8. Extraction selected source 2 and copied the entire excerpt verbatim: “atmosphere for coming back down. Soundy rocket lights last about 15 minutes.” The exact-quotation check passed and the independent support call returned supported=false. The resulting abstention is a support-stage rejection with a corrupted ASR subject. The trace does not establish the verifier’s internal reasoning. It does rule out missing retrieval and unavailable Ollama for this request. No transcript was corrected and no verification gate was weakened.

## Copy into InFrame

Visual: Google Drive logo; man wearing a grey sweater; green glowing money icon. On-screen Text: PRACTICE; 20 Years. Exact speech: raw footage; subscribe. All, learned: subscribe button. Sequence: visual:"Google Drive logo" AND visual:"subscribe button".

## Browser and lifecycle checks

The Edge fixture suite passed upload, progress through indexing, a real OCR failure and retry, all five search modes, evidence expansion and playback, editable interpreted queries, cited QA, abstention and offline recovery in a disposable library. The normal workspace was shut down and restored using the release scripts. In the production library a separate Edge click on the first Google Drive logo result loaded the target video and the player reported exactly 6 seconds.

## Evidence limits and diagnostics

Windows desktop dictation, run locally on decoded audio independently of Whisper, corroborated “helping people improve their video editing skills” and “free raw footage that you can use”. It garbled substantial portions of the middle and closing dialogue. It cannot verify music, transition effects or absence of barking. The sound results remain unscored for audible correctness. The visible captions independently support the offer of footage, editing skills, high-income skills and 20 Years. Exact-phrase search matched the requested strings in all three returned transcripts.

A historical Ollama server error could not be tied to the reported QA failure. CLI GPU residency does not test the application's CPU-only request. The traced request succeeded through both CPU generation steps. A diagnostic patch preserves the exception chain in the local backend log and distinguishes an Ollama failure from a local I/O failure in the 503 response. It does not change abstention policy.

The baseline backend regression run passed all 64 existing cases. Two additional endpoint regressions verified distinct errors and local exception logging. One Starlette deprecation warning was observed.

The production frontend build passed compilation, TypeScript and static generation. The fixture lifecycle run shut down normally. A subsequent production shutdown after the full Edge replay stopped listening but stalled before releasing its process lock. The database showed all four videos and all twelve modality jobs ready. Recovery required stopping only the verified backend and its Next.js child. The underlying shutdown stall remains unresolved. After rebuilding and restarting, the frontend returned HTTP 200 and the library returned all four original names at 100%.

## Personal replay

| Select | Paste |
|---|---|
| Visual | `Google Drive logo` |
| Visual | `green glowing money icon` |
| On-screen Text | `20 Years` |
| Speech, exact | `raw footage` |
| Sound | `dog barking` |
| All, compare RRF and Learned | `subscribe button` |
| Sequence, edit query | `visual:"Google Drive logo" AND visual:"subscribe button"` |
| Ask a video, editing footage | `What does the video offer for free?` |
| Ask a video, rocket footage | `How long does a sounding rocket flight last?` |
