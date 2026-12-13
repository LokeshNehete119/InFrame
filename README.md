# InFrame

**Find a moment in your own video library.** Search for a scene, a line of dialogue, a sound or words on screen, then play the original recording at the matching timestamp. InFrame runs on a Windows laptop using CPU inference. Uploads, indexes and queries stay on the machine after the initial dependency and model downloads.

![InFrame visual search results from a VOA street conversation](docs/screenshots/search.png)

## From query to playback

| Workspace | Try it | What you get |
| --- | --- | --- |
| Search moments | `two people talking on a city sidewalk` | Timestamped thumbnails. **All** combines the four ranked lists using reciprocal rank fusion (RRF). Open **Evidence** to inspect the contributing moments. |
| Speech | `introducing yourself`, or **Exact phrase** with `I am Pete` | A transcript excerpt and its start and end times. A phrase must occur inside one indexed segment. |
| On-screen Text / Sound | `more information` / `a bird singing` | Recognized text at a frame, or an audio interval to listen to. Sound similarity is a ranking signal. |
| Sequence | `phrase:"learn English" BEFORE phrase:"I am Pete"` | Same-video event paths with individual playback controls. Build a chain visually, write the expression, or interpret a description and edit it before running. |
| Ask a video | `What do captions make accessible?` on W3C's *Video Captions* | A verified quotation with a playable citation, or an explicit insufficient-evidence result. |

![Matched dialogue sequence with interactive event timeline](docs/screenshots/sequence.png)

Sequence search supports BEFORE, AFTER, AND (either order), OR, OVERLAPS and inclusive bounds such as `BEFORE WITHIN 2.5 SECONDS`. A layered graph solver checks the source timestamps. “All” and individual search modes remain useful when an event may occur only once.

## Run on Windows

Use 64-bit Windows, Python 3.13 with **uv**, Node.js 24 with npm, Docker Desktop running Linux containers, and Tesseract with English data. Install Ollama for local query interpretation and QA. Start Docker Desktop and Ollama before setup. A 16 GB machine is the tested target. CUDA and paid API keys are unnecessary.

From PowerShell at the repository root, run setup once with network access. It creates or checks the project environment, syncs the Python lock, downloads the pinned retrieval models, pulls the database image and language model, installs the npm lock and builds the web app.

```powershell
.\scripts\setup.ps1
.\scripts\start.ps1
```

Open **[127.0.0.1:3000](http://127.0.0.1:3000)**. Keep the start terminal open. Choose **Add video** and select an H.264 MP4 up to 512 MiB, one hour and 4K frame area. The library shows transfer progress, followed by independent indexing states. A missing soundtrack appears as **no audio**. For a failed stage, fix the reported problem and use its **Retry** button.

In a second terminal, stop the web app, worker and database using the following command. The library volume and original files are preserved.

```powershell
.\scripts\stop.ps1
```

- **Search without Ollama.** Use `.\scripts\setup.ps1 -SkipLanguageModel`. Search and the structured sequence builder work without a language model.
- **Local services.** The web app listens on 127.0.0.1:3000, FastAPI on 127.0.0.1:8000 and PostgreSQL on 127.0.0.1:55432. Keep Ollama on loopback port 11434. These are single-user services with no authentication. The startup script uses local model files and the installed Docker image.
- **Storage.** Back up the Compose PostgreSQL volume and `data/<video UUID>/` folders together. Keep the same Compose project when upgrading. `INFRAME_DATA` and `DATABASE_URL` can select an alternate private library. `TESSERACT_CMD` selects a nonstandard Tesseract installation. Set overrides before startup.
- **Troubleshooting.** If the API is unavailable, check Docker Desktop and the start terminal. For QA or interpretation errors, check `ollama list` for `qwen2.5:3b`. For unsupported browser playback, use 8-bit H.264 4:2:0 with AAC. [Local API reference](http://127.0.0.1:8000/docs)

## Architecture

```mermaid
flowchart TD
    UI["Next.js · TypeScript workspace"] --> API["FastAPI on loopback"]
    API -->|"upload"| Media["UUID folders · original MP4 and thumbnails"]
    API -->|"queue and progress"| DB["PostgreSQL + pgvector"]
    DB --> Worker["CPU worker · one inference model at a time"]
    Media --> Worker
    Worker -->|"PyAV frames → CLIP / Tesseract"| DB
    Worker -->|"audio windows → Faster-Whisper + MiniLM / CLAP"| DB
    API --> Retrieval["Modality search · RRF or optional fitted reranker"]
    DB --> Retrieval
    Retrieval -->|"candidates per event"| Graph["Typed parser + temporal graph solver"]
    API -->|"conversational sequence"| Compile["Local Ollama → validated, editable expression"]
    Compile -->|"after review"| Graph
    Retrieval --> QA["LangChain · quote selection + support check via Ollama"]
    Graph --> UI
    QA -->|"citation or abstention"| UI
    Retrieval --> UI
```

Each encoder has its own vector space. Fusion uses ranks to combine evidence across those spaces. Frame timestamps and speech or sound intervals remain distinct from indexing through playback. Visual and sound embeddings help locate moments; factual QA relies on indexed speech and OCR. [Architecture and trade-offs](ARCHITECTURE.md)

## What has been measured

| Experiment | Observation | Scope |
| --- | --- | --- |
| Unified ranking | MRR@5 **0.574** with default RRF and **0.837** with the existing learned reranker | Nine answerable queries on three held-out videos. Both methods returned hits for all six absent queries. |
| CPU indexing | **488 seconds of footage in 199 seconds**, peak sampled process-tree RSS **954 MiB** | Seven files, longest about five minutes. Memory excludes PostgreSQL and desktop services. |
| Search latency | Eight distinct queries had **2.07 s median / 2.68 s p95**. Repeating them gave **0.13 s / 0.15 s**. | Seven-video CPU benchmark. The small sample makes p95 sensitive to individual requests. |
| Grounded QA | Correct abstention **3/3** on unsupported questions; answer coverage **0/2** on answerable ones | Five held-out questions. OCR misses and overly strict support checks can hide real answers. ASR can mishear names even when playback time is correct. |

These are local research benchmarks with published, controlled and author-reviewed judgments. Two false repeated-event paths were removed on fresh footage; the primary set had no valid positive recall denominator. The optional SmolVLM trial remains evaluation-only. [Full measurements, provenance and limitations](EVALUATION.md)

## Reproduction and project terms

[Verification commands and browser fixtures](docs/reproduce.md) · [Model and media attribution](docs/attribution.md) · [Contributor conventions](AGENTS.md)

The project owner has left the license for InFrame's own source undecided. Third-party software, models and recordings retain their respective terms.
