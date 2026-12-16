# Reproduction

Run Windows PowerShell commands from the repository root. The main installation is described in the [README](../README.md). Keep the release servers stopped before running the browser suite; it needs the normal loopback ports and an installed Microsoft Edge. Fixture setup needs network access. Inference and tests use the local files afterward.

## Backend and production build

Prepare the publicly sourced real-media fixtures once. The broader benchmarks and browser suite also use the Phase 6A fixtures. Download these for local evaluation under the [source terms](attribution.md).

```powershell
New-Item -ItemType Directory -Force .cache | Out-Null
Invoke-WebRequest https://media.w3.org/wai/perspective-videos/video-captions.mp4 -OutFile .cache/wai-captions.mp4
Invoke-WebRequest https://raw.githubusercontent.com/karolpiczak/ESC-50/master/audio/1-100032-A-0.wav -OutFile .cache/dog.wav
Invoke-WebRequest https://raw.githubusercontent.com/karolpiczak/ESC-50/master/audio/1-17367-A-10.wav -OutFile .cache/rain.wav
.\.venv\Scripts\python -m evaluation.phase6_prepare .cache/phase6a
docker compose up -d --wait db
$env:HF_HUB_OFFLINE = '1'
$env:INFRAME_INTEGRATION = '1'
$env:INFRAME_GENAI = '1'
$env:INFRAME_EVAL_MEDIA = (Resolve-Path .cache).Path
.\.venv\Scripts\python -m pytest -q
Push-Location frontend
npm.cmd run build
Pop-Location
```

## Actual browser verification

Install the test-only driver once. The browser harness starts the release scripts with a fresh PostgreSQL schema and temporary media directory, uploads real fixture files through Edge, tests the workflows and removes the test schema. It keeps the shared database container running. The optional screenshot flag refreshes the Search Videos image with the supplied VOA fixture. For the Chat screenshot, select W3C’s Video Captions and ask “What do captions make accessible?” The Library screenshot uses that film and three silent [VOA excerpts](attribution.md).

```powershell
Push-Location tests/browser
npm.cmd ci
Pop-Location
.\.venv\Scripts\python tests/browser/run.py --screenshots
```

The harness exercises invalid uploads, successful transfers, all four indexing stages, no-audio status, a missing OCR detector and retry, library filtering and sorting, playback, five retrieval modes, evidence expansion, responsive navigation, timestamped playback, grounded citations, abstention and loss/recovery of API connectivity. The network interruption and missing OCR detector are controlled faults. All successful search results, transcripts and answers come from the local backend.

## Benchmarks and labeling

Run the source-disjoint benchmarks separately from the app worker. The evaluation commands create temporary schemas and index the named fixtures. Seven-file and 100-ID performance runs measure different workloads. Detailed commands, thresholds, reference intervals and limitations are in [EVALUATION.md](reports/EVALUATION.md#phase-6a-source-disjoint-retrieval-benchmark).

```powershell
.\.venv\Scripts\python -m evaluation.phase6 .cache/phase6a .cache/phase6-reproduction.json
.\.venv\Scripts\python -m evaluation.phase6 .cache/phase6a .cache/phase6-field.json --field-check
```

For the earlier ranking experiment, clear HF_HUB_OFFLINE during fixture preparation, then restore it for evaluation. Label custom queries with a source-grouped manifest following evaluation/phase3.json. Keep training and testing videos disjoint.

```powershell
Remove-Item Env:HF_HUB_OFFLINE -ErrorAction SilentlyContinue
.\.venv\Scripts\python evaluation/prepare.py .cache .cache/charades
.\.venv\Scripts\python evaluation/prepare_training.py .cache/charades .cache/training.json
$env:HF_HUB_OFFLINE = '1'
.\.venv\Scripts\python -m backend.ranking_eval evaluate evaluation/phase3.json --media .cache/charades --k 5
.\.venv\Scripts\python -m backend.ranking_eval train .cache/training.json --media .cache/charades --ranker .cache/reproduced-ranker.json
```

## Configuration and backups

- The release scripts use an offline Hugging Face runtime. The Next.js production build includes the chosen NEXT_PUBLIC_API_URL at build time. The setup script chooses loopback. Run one API worker so the model residency lock is shared.
- The default database account and password are the documented local Compose defaults. For a separately provisioned local database, set DATABASE_URL in the process environment. Store personal configuration outside Git.
- Copy originals, thumbnails and the PostgreSQL volume as a consistent backup with the services stopped. Copying only videos omits the index and job state. Stopping Compose preserves its named volume.
- To close the API and frontend while other development tools use PostgreSQL, run `.\scripts\stop.ps1 -KeepDatabase`. Ollama is managed independently.
