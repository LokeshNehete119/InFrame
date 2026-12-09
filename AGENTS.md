# Project conventions

- Keep visual, speech, sound and OCR independently testable. Run heavy stages sequentially on CPU. Network access belongs in explicit dependency, fixture and weight setup.
- Run backend commands from the repository root with the project Python 3.13 environment. Run frontend commands in `frontend`.
- Keep HTTP handling in the API, decoding in media, inference in the encoder, job transitions in the worker and ranking in retrieval. Use parameterized SQL.
- Use UUIDs for storage paths and integer milliseconds for evidence timestamps. Convert to seconds at the playback boundary. Publish only completed modalities to retrieval, and preserve existing vector spaces across additive migrations.
- Keep dependency locks and Windows instructions aligned. Explain changes to sampling, model revision, embedding dimension or ranking in ARCHITECTURE.md and provide a migration or reindex path for existing data.
- Test changed behavior at its normal entry point. Run pytest, opt into real integration tests with `INFRAME_INTEGRATION=1`, and run the frontend build when UI code changes. Report passed, failed and skipped checks accurately.
- Keep originals, thumbnails, weights, caches, virtual environments and frontend build products out of version control.
