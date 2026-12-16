# Evaluation reports

Start with [final acceptance](FINAL_ACCEPTANCE.md) for the three-workspace release at `23f30c8`. It records exact queries, playback checks, CPU timings, failed cases and retests. The [verification guide](../reproduce.md) covers the current setup. Run commands from the repository root unless specified otherwise.

## Earlier experiments

| Report | What it records |
| --- | --- |
| [Evaluation log](EVALUATION.md) | Retrieval metrics, held-out splits, CPU measurements and scaling experiments |
| [Single-video acceptance](ACCEPTANCE_TEST.md) | Editing footage, initial OCR misses and earlier query workflows |
| [OCR sampling](PHASE_2_REPORT.md) | Scene selection and the optional PaddleOCR trial |
| [RapidOCR](PHASE_2_1_REPORT.md) | Half-second sampling, measured trade-offs and the optional OCR-only rebuild |
| [Grounded QA](PHASE_3_REPORT.md) | Evidence selection, summary coverage and citation checks |
| [Follow-up QA](PHASE_3_1_REPORT.md) | Multi-source answers, playback and opt-in diagnostics |

Phase numbering spans several development cycles. Sequence search and the query compiler belong to the historical build at `backup-before-three-workspaces`. Earlier commands and measurements describe the revisions tested. [Evaluation code and recorded outputs](../../evaluation/) remain available for comparison.
