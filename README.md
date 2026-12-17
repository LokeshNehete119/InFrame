# InFrame

Search a local video library by **what you see, hear, read or remember someone saying**. Open a result to play the original recording at the matching moment. Ask a question about one video and follow its citations back to the source.

InFrame runs on a Windows CPU. Once dependencies and models are installed, indexing, search and answer generation run locally.

## Three workspaces

### Search Videos

Search one modality or choose **All** to combine nearby matches. Expand **Evidence** to see which frames, transcript segments, sounds and on-screen words contributed to a result. Each observation keeps its own playback time.

![Search Videos showing visual matches for two people talking on a city sidewalk](docs/screenshots/search.png)

### Chat with Video

Select a video to ask a question or generate a summary. Answers include playable quotations and can abstain when evidence is insufficient. Summary bullets use the indexed wording, so transcription errors can carry through.

![Chat with Video showing a grounded answer with a playable speech citation](docs/screenshots/chat.png)

### Video Library

Upload an original, filter by filename, sort by duration and check progress. Each index becomes searchable when it finishes. Retry a failed stage independently.

![Video Library showing four videos with independent indexing states](docs/screenshots/library.png)

Screenshots feature Voice of America’s *Let’s Learn English, Lesson 1* and W3C WAI’s *Video Captions*. [Footage credits and model terms](docs/attribution.md)

## Run on Windows

Use 64-bit Windows, Python 3.13, uv, Node.js 24 with npm and Docker Desktop with Linux containers. The tested laptop had a Ryzen 5 5600H and 16 GB RAM. No GPU or API key is required. Allow disk space for model weights, originals, thumbnails and the database.

1. Start Docker Desktop. For chat and summaries, install and start Ollama.
2. From PowerShell at the repository root, run setup once with network access. It syncs the dependency locks, downloads the retrieval models, pulls the database image and Qwen, then builds the frontend. For search alone, substitute `.\scripts\setup.ps1 -SkipLanguageModel` for the first command.

   ```powershell
   .\scripts\setup.ps1
   .\scripts\start.ps1
   ```

3. Open [InFrame](http://127.0.0.1:3000) and choose **Add video**. Use an H.264 MP4 up to 512 MiB, one hour and 3840 × 2160 pixels in frame area. For browser playback, prefer 8-bit 4:2:0 video and AAC audio.
4. Keep the start terminal open. On subsequent runs, use only `.\scripts\start.ps1`. To shut down, run `.\scripts\stop.ps1` in a second terminal. The database volume persists. Ollama runs separately.

Keep these unauthenticated services on loopback. The frontend uses port 3000, [FastAPI](http://127.0.0.1:8000/docs) uses 8000, PostgreSQL uses 55432 and Ollama uses 11434. Back up the Compose volume and `data/` together. [Configuration, testing and recovery](docs/reproduce.md)

## Verified examples

These results come from [local acceptance testing](docs/reports/FINAL_ACCEPTANCE.md) with W3C WAI’s [Colors with Good Contrast](https://www.w3.org/WAI/perspective-videos/contrast/) and a short park clip. Times are playback positions.

| Mode | Query or question | Observed result |
| --- | --- | --- |
| Visual | `an older man on a sofa looking at a tablet` | Man using a tablet at 42.00 s |
| Speech | `foreground and background colors need sufficient contrast` | Narration at 20.70 s |
| Speech · Exact phrase | `links, icons` | Transcript at 28.10 s |
| On-screen Text | `Good Contrast` | Title at 2.00 s |
| All | `colors with good contrast` | Opening at 2.52 s |
| Chat | What colors need sufficient contrast? | Foreground and background colours, cited at 20.70 s on retest |
| Chat | What is the narrator's bank account number? | Abstained |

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
    R -->|All| F["Group by time and fuse ranks"]
    F --> P["Playable moments and evidence"]
    R -->|Single mode| P
    API -->|Question or summary| G["Grounded RAG · LangChain + Ollama"]
    DB -->|Selected video · ready speech and OCR| G
    G -->|Verify answer or select original statements| C["Citations or abstention"]
    P & C --> UI
```

| Index | CPU model and granularity |
| --- | --- |
| Visual | CLIP ViT-B/32 embeds a frame every 2 seconds. |
| Speech | Faster-Whisper Base INT8 transcribes speech. all-MiniLM-L6-v2 embeds each segment. Exact phrases must fit inside one segment. |
| Sound | LAION CLAP HTSAT unfused encodes 10-second windows and the final partial window. |
| On-screen Text | RapidOCR with PP-OCRv4 and ONNX Runtime reads frames every 500 ms for literal substring search. |

Each neural index has its own vector space. **All** uses reciprocal rank fusion (RRF) so a high score in one space never needs to be compared directly with a score in another.

For retrieval-augmented generation (RAG), Qwen2.5 3B Instruct selects textual evidence and checks answer support. Visual and sound matches help navigate the video. They cannot substantiate a factual answer. [Architecture and trade-offs](ARCHITECTURE.md)

## Measurements and limits

| Check | Result | Conditions |
| --- | --- | --- |
| Indexing | 95.55 s for 63.72 s of narrated video and 11.46 s for 5.76 s of park footage | Upload through all four indexes ready, polled once per second |
| Search | 53–1,770 ms | Nine Edge searches on those two videos, click to HTTP response, excluding playback |
| Grounded QA | 22.33–34.89 s | Three requests for the same free-footage offer on an editing video, all citing 15.85 s |
| Memory | 2,901 MiB peak sampled RSS | Backend and Ollama during fresh indexing and retrieval, excluding Edge, PostgreSQL and OS. Shared pages may count twice. |
| Historical ranking | RRF MRR@5 of 0.574 and Recall@5 of 0.889 | Nine answerable queries on three held-out videos. All six absent queries also returned hits. |

These are small, single-machine observations. In the [final acceptance run](docs/reports/FINAL_ACCEPTANCE.md), visual search found the park, while **All** ranked the wrong video first for `a green park in sunshine`. Sound correctness lacked independent listening verification. A citation confirms where text came from, but ASR errors and omissions can still affect the answer.

[Benchmark methods and historical results](docs/reports/EVALUATION.md) · [Report archive](docs/reports/README.md) · [Contributor guide](AGENTS.md)

## License

InFrame’s original code is licensed under the [Apache License, Version 2.0](LICENSE).

InFrame adapts parts of MomentSearch by Traversaal.ai. See the [upstream license](docs/MomentSearch-LICENSE.txt) and [notice](docs/MomentSearch-NOTICE.txt). Third-party software, models and media retain [their own terms and attribution](docs/attribution.md).
