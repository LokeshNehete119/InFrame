# InFrame

Search your local videos for a scene you remember, a sound you heard, a line someone said, or words that appeared on screen. Each result shows what matched and lets you play the original video from that moment. You can also ask a question about a single video and jump to the passage cited in the answer.

InFrame runs on a Windows CPU. After the initial setup downloads the models and dependencies, indexing, search, and answer generation run locally.

## Three workspaces

### Search Videos

Choose **Visual**, **Speech**, **Sound**, or **On-screen Text** to search one kind of evidence. Choose **All** to combine matches that occur close together in the same video.

Each result card shows the video name, a thumbnail, and labels for the types of evidence that contributed. When speech or on-screen text is available, the card shows an excerpt and highlights the submitted phrase if it appears in the text. Select **Play from** to open the video at the displayed timestamp, or expand **Evidence** to inspect individual matches and their playback times.

![Search Videos showing visual matches for two people talking on a city sidewalk](docs/screenshots/search.png)

### Chat with Video

Select a video to ask a question or generate a summary. Answers include quotations you can play in context. If the indexed speech and on-screen text do not support an answer, InFrame can abstain. Summaries use wording from the indexed material, so transcription errors can carry through.

![Chat with Video showing a grounded answer with a playable speech citation](docs/screenshots/chat.png)

### Video Library

Upload a video, filter by filename, sort by duration, and follow indexing progress. Each index becomes searchable as soon as it finishes. If one stage fails, you can retry it independently.

To remove a video, choose **Delete** on its library card. The confirmation shows the filename. Confirming removes InFrame’s local copy, thumbnails, and search index. Choosing **Cancel** keeps the video in your library.

![Video Library showing four videos with independent indexing states](docs/screenshots/library.png)

Screenshots feature Voice of America’s *Let’s Learn English, Lesson 1* and W3C WAI’s *Video Captions*. [Footage credits and model terms](docs/attribution.md)

## Run on Windows

You’ll need 64-bit Windows, Python 3.13, uv, Node.js 24 with npm, and Docker Desktop with Linux containers. The tested laptop had a Ryzen 5 5600H and 16 GB RAM. A GPU and API key are optional neither for search nor for chat: both run on the CPU without an API key. Allow disk space for model weights, uploaded videos, thumbnails, and the database.

1. Start Docker Desktop. For chat and summaries, also install and start Ollama.
2. Open PowerShell at the repository root. Run setup once with network access, then start the app.

   ```powershell
   .\scripts\setup.ps1
   .\scripts\start.ps1
   ```

   Setup installs the locked dependencies, downloads the retrieval models, pulls the database image and Qwen model, and builds the frontend. For search only, use `.\scripts\setup.ps1 -SkipLanguageModel` as the first command.

3. Open [InFrame](http://127.0.0.1:3000) and choose **Add video**. Use an H.264 MP4 up to 512 MiB and one hour long, with a frame area of at most 3840 × 2160 pixels. For browser playback, prefer 8-bit 4:2:0 video and AAC audio.
4. Keep the start terminal open while using InFrame. On subsequent runs, use `.\scripts\start.ps1`. To shut down, run `.\scripts\stop.ps1` in a second terminal. The database volume persists between runs. Ollama runs separately.

The local services use port `3000` for the frontend, `8000` for [FastAPI](http://127.0.0.1:8000/docs), `55432` for PostgreSQL, and `11434` for Ollama. Keep them bound to loopback because they run without authentication. Back up the Compose volume and `data/` together. [Configuration, testing, and recovery](docs/reproduce.md)

## Verified examples

The first six examples use W3C WAI’s *Colors with Good Contrast*. Times are positions in the original video. [Source video](https://www.w3.org/WAI/perspective-videos/contrast/) · [Acceptance report](docs/reports/FINAL_ACCEPTANCE.md)

| Mode | Query or question | Observed result |
| --- | --- | --- |
| Visual | `an older man on a sofa looking at a tablet` | Man using a tablet at 42.00 s |
| Speech | `foreground and background colors need sufficient contrast` | Narration at 20.70 s |
| Speech · Exact phrase | `links, icons` | Transcript at 28.10 s |
| On-screen Text | `Good Contrast` | Title at 2.00 s |
| All | `colors with good contrast` | Opening at 2.52 s |
| Chat | What colors need sufficient contrast? | Answer cited “foreground and background colours” at 20.70 s on retest |
| Chat | What is the narrator’s bank account number? | Abstained because the available evidence did not support an answer |

In a separate Edge smoke test, an **All** search for `raw footage` returned a card labeled **Play from 0:04**. Clicking it opened the original video at **4.000 s**.

## How it works

```mermaid
flowchart TD
    UI["Next.js · React · TypeScript · Tailwind CSS"] --> API["FastAPI + Uvicorn"]
    API -->|Upload| Files["Original MP4 and thumbnails on disk"]
    API -->|Queue jobs| DB[("PostgreSQL 16 + pgvector")]
    Files --> Worker["Python worker · PyAV / FFmpeg"]
    DB -->|One stage at a time| Worker
    Worker --> V["CLIP · frames"]
    Worker --> S["Whisper + MiniLM · speech"]
    Worker --> A["CLAP · sounds"]
    Worker --> T["RapidOCR · screen text"]
    V & S & A & T --> DB
    API -->|Search| R["Per-modality retrieval"]
    DB -->|Completed indexes| R
    R -->|All| F["Group nearby matches and fuse ranks"]
    F --> P["Playable moments and evidence"]
    R -->|Single mode| P
    API -->|Question or summary| G["LangChain + Ollama"]
    DB -->|Selected video's indexed speech and text| G
    G --> C["Cited answer, extractive summary, or abstention"]
    P & C --> UI
```

| Index | What gets indexed |
| --- | --- |
| Visual | CLIP ViT-B/32 embeds one frame every 2 seconds. |
| Speech | Faster-Whisper Base INT8 transcribes speech. `all-MiniLM-L6-v2` embeds each transcript segment. An exact phrase must fit within one segment. |
| Sound | LAION CLAP HTSAT unfused embeds 10-second audio windows and the final partial window. |
| On-screen Text | RapidOCR with PP-OCRv4 and ONNX Runtime reads frames every 500 ms. Extracted text supports literal substring search. |

**Search ranking.** Each neural index has its own vector space. In **All** mode, InFrame groups nearby observations from the same video and combines their ranks using reciprocal rank fusion (RRF). A result can rise when several kinds of evidence point to the same moment.

**Grounded answers.** Qwen2.5 3B Instruct selects textual evidence from the chosen video and checks whether it supports the answer. Factual answers rely on speech or on-screen text. Visual and sound matches help locate moments to inspect. [Architecture and trade-offs](ARCHITECTURE.md)

## Measurements and limits

These measurements come from small evaluations on one machine. The conditions matter when interpreting them.

| Check | Result | Conditions |
| --- | --- | --- |
| Indexing | 95.55 s for 63.72 s of narrated video and 11.46 s for 5.76 s of park footage | From upload until all four indexes were ready, polled once per second |
| Search | 53–1,770 ms | Nine Edge searches across those two videos, measured from click to HTTP response, excluding playback |
| Grounded QA | 22.33–34.89 s | Three requests about the same free-footage offer, all citing 15.85 s |
| Memory | 2,901 MiB peak sampled RSS | Backend and Ollama during fresh indexing and retrieval. Excludes Edge, PostgreSQL, and the OS. Shared pages may count twice. |
| Historical ranking | RRF MRR@5 of 0.574 and Recall@5 of 0.889 | Nine answerable queries across three held-out videos. All six queries for absent content also returned hits. |

- **Ranking:** For `a green park in sunshine`, Visual ranked the park first. In a replay with both acceptance videos indexed, All ranked the first park result eighth because another video's nearby visual, speech, and sound matches accumulated more votes.
- **Sound timing:** A sound match identifies an audio window. In Sound mode, playback starts at the window’s beginning. In All mode, a grouped result can open at a nearby visual frame after a short sound has already ended.
- **Citations:** A playable citation lets you check the recording yourself. Transcription errors and missing on-screen text can still affect the answer.

The latest local smoke test passed all 52 backend tests, the frontend type check, and the production build. Edge checks confirmed timestamped search playback and that cancelling deletion sent no delete request and kept the video after refresh.

[Final acceptance report](docs/reports/FINAL_ACCEPTANCE.md) · [Benchmark methods and historical results](docs/reports/EVALUATION.md) · [Report archive](docs/reports/README.md) · [Contributor guide](AGENTS.md)

## License

InFrame’s original code is licensed under the [Apache License, Version 2.0](LICENSE).

InFrame adapts parts of MomentSearch by Traversaal.ai. See the [upstream license](docs/MomentSearch-LICENSE.txt) and [notice](docs/MomentSearch-NOTICE.txt). Third-party software, models, and media retain [their own terms and attribution](docs/attribution.md).
