# InFrame

**Find a moment in your own video library.** Search for a scene, a line of dialogue, a sound or words on screen, then play the original recording at the matching timestamp. InFrame runs on a Windows laptop using CPU inference. Uploads, indexes and queries stay on the machine after the initial dependency and model downloads.

![InFrame visual search results from a VOA street conversation](docs/screenshots/search.png)

## From query to playback

| Workspace | Try it | What you get |
| --- | --- | --- |
| Search Videos | `two people talking on a city sidewalk` | Timestamped thumbnails. **All** combines the four ranked lists using reciprocal rank fusion (RRF). Open **Evidence** to inspect the contributing moments. |
| Search Videos · Speech | `introducing yourself`, or **Exact phrase** with `I am Pete` | A transcript excerpt and its start and end times. A phrase must occur inside one indexed segment. |
| Search Videos · On-screen Text / Sound | `more information` / `a bird singing` | Recognized text at a frame, or an audio interval to listen to. Sound similarity is a ranking signal. |
| Chat with Video | `What do captions make accessible?` on W3C's *Video Captions* | A grounded answer with a quoted, playable citation. Summarize Video returns cited points across the timeline. Unsupported requests can abstain. |
| Video Library | Select an indexed video | Inspect indexing status and play the original. |

## Run on Windows

Use 64-bit Windows, Python 3.13 with **uv**, Node.js 24 with npm and Docker Desktop running Linux containers. Install Ollama for local QA. Start Docker Desktop and Ollama before setup. A 16 GB machine is the tested target. CUDA and paid API keys are unnecessary.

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

- **Search without Ollama.** Use `.\scripts\setup.ps1 -SkipLanguageModel`. Search Videos works without a language model.
- **Local services.** The web app listens on 127.0.0.1:3000, FastAPI on 127.0.0.1:8000 and PostgreSQL on 127.0.0.1:55432. Keep Ollama on loopback port 11434. These are single-user services with no authentication. The startup script uses local model files and the installed Docker image.
- **Storage.** Back up the Compose PostgreSQL volume and `data/<video UUID>/` folders together. Keep the same Compose project when upgrading. `INFRAME_DATA` and `DATABASE_URL` can select an alternate private library. Set overrides before startup.
- **Troubleshooting.** If the API is unavailable, check Docker Desktop and the start terminal. For QA errors, check `ollama list` for `qwen2.5:3b`. For unsupported browser playback, use 8-bit H.264 4:2:0 with AAC. [Local API reference](http://127.0.0.1:8000/docs)

## Architecture

```mermaid
flowchart TD
    UI["Next.js · TypeScript workspace"] --> API["FastAPI on loopback"]
    API -->|"upload"| Media["UUID folders · original MP4 and thumbnails"]
    API -->|"queue and progress"| DB["PostgreSQL + pgvector"]
    DB --> Worker["CPU worker · one inference model at a time"]
    Media --> Worker
    Worker -->|"PyAV frames → CLIP / RapidOCR"| DB
    Worker -->|"audio windows → Faster-Whisper + MiniLM / CLAP"| DB
    API --> Retrieval["Modality search · RRF"]
    DB --> Retrieval
    Retrieval --> QA["LangChain · quote selection + support check via Ollama"]
    QA -->|"citation or abstention"| UI
    Retrieval --> UI
```

Each encoder has its own vector space. Fusion uses ranks to combine evidence across those spaces. Frame timestamps and speech or sound intervals remain distinct from indexing through playback. Visual and sound embeddings help locate moments; factual QA relies on indexed speech and OCR. [Architecture and trade-offs](ARCHITECTURE.md)

## What has been measured

| Experiment | Observation | Scope |
| --- | --- | --- |
| Unified ranking | MRR@5 **0.574** with default RRF and **0.837** with the offline learned reranker | Nine answerable queries on three held-out videos. Both methods returned hits for all six absent queries. |
| CPU indexing | **488 seconds of footage in 199 seconds**, peak sampled process-tree RSS **954 MiB** | Seven files, longest about five minutes. Memory excludes PostgreSQL and desktop services. |
| Search latency | Eight distinct queries had **2.07 s median / 2.68 s p95**. Repeating them gave **0.13 s / 0.15 s**. | Seven-video CPU benchmark. The small sample makes p95 sensitive to individual requests. |
| Grounded QA | Correct abstention **3/3** on unsupported questions; answer coverage **0/2** on answerable ones | Five held-out questions. OCR misses and overly strict support checks can hide real answers. ASR can mishear names even when playback time is correct. |

These are local research benchmarks with published, controlled and author-reviewed judgments. Two false repeated-event paths were removed on fresh footage; the primary set had no valid positive recall denominator. The optional SmolVLM trial remains evaluation-only. [Full measurements, provenance and limitations](EVALUATION.md)

## Reproduction and project terms

[Verification commands and browser fixtures](docs/reproduce.md) · [Model and media attribution](docs/attribution.md) · [Contributor conventions](AGENTS.md)

The project owner has left the license for InFrame's own source undecided. Third-party software, models and recordings retain their respective terms.

New uploads use local RapidOCR at half-second intervals. Existing videos can receive an [OCR-only rebuild](PHASE_2_1_REPORT.md) without changing their visual, speech or sound indexes.

The [grounded QA and summarization report](PHASE_3_REPORT.md) includes the two-video acceptance results, citation checks and CPU timings.

The [Phase 3.1 acceptance report](PHASE_3_1_REPORT.md) covers multi-source answers, summary quality, citation playback and opt-in local diagnostics.
