# Model and media attribution

Application setup fetches the following checkpoints from their publishers. The repository contains code, references, evaluation judgments and measurements. Model revisions are recorded in [backend/model_files.py](../backend/model_files.py).

| Component | Publisher and terms |
| --- | --- |
| CLIP ViT-B/32 | OpenAI CLIP, MIT upstream. [Project license](https://github.com/openai/CLIP/blob/main/LICENSE) · [Checkpoint](https://huggingface.co/openai/clip-vit-base-patch32) |
| Faster-Whisper Base | SYSTRAN conversion of OpenAI Whisper Base, MIT. [Model card](https://huggingface.co/Systran/faster-whisper-base) |
| all-MiniLM-L6-v2 | Sentence Transformers, Apache-2.0. [Model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) |
| CLAP HTSAT unfused | LAION, Apache-2.0. [Model card](https://huggingface.co/laion/clap-htsat-unfused) |
| Qwen2.5-3B-Instruct | Alibaba Cloud, Qwen Research License Agreement. The optional Ollama quantization used for QA and summaries has tested model ID 357c53fb659c. Review the research and commercial-use provisions before reuse. [License](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE) |
| SmolVLM-500M-Instruct | Hugging Face, Apache-2.0. Downloaded only for the separate visual QA pilot. [Model card](https://huggingface.co/HuggingFaceTB/SmolVLM-500M-Instruct) |

## Footage and evaluation references

- **Release screenshots.** Captured in the running application with footage from Voice of America's *Let's Learn English, Lesson 1*. Search uses the opening 43 seconds. Library includes three silent six-second extracts beginning at 4, 20 and 36 seconds. Chat and Library also feature W3C WAI’s [Video Captions](https://www.w3.org/WAI/perspective-videos/captions/). VOA identifies material produced exclusively by VOA as public domain. [Lesson and transcript](https://learningenglish.voanews.com/a/lets-learn-english-lesson-one/3111026.html) · [VOA terms](https://learningenglish.voanews.com/p/5374.html)
- **Accessibility demonstrations.** W3C Web Accessibility Initiative produced *Video Captions*, *Voice Recognition* and *Keyboard Compatibility*. Their transcripts and subtitle timings supply speech references. Media are fetched separately under W3C's use terms. [WAI films](https://www.w3.org/WAI/perspective-videos/) · [Permission and attribution](https://www.w3.org/WAI/about/using-wai-material/)
- **Indoor activity recordings.** Charades (Sigurdsson et al.) supplies video and Charades-STA (Gao et al.) supplies temporal annotations. The dataset has research/evaluation restrictions, including redistribution restrictions. Test preparation downloads selected recordings for local use. [Charades terms](https://huggingface.co/datasets/HuggingFaceM4/charades/blob/main/README.md) · [Pinned annotation archive](https://huggingface.co/datasets/jwnt4/charades-sta-test/tree/64f4545c5c6d15e0983ca50d7af0ec3282b79e33)
- **Field recordings.** Karol J. Piczak's ESC-50 supplies labels and excerpts. The ESC-10 subset used here is CC BY; the full collection uses CC BY-NC. Original sources used by the fixtures include nfrae's *rose_bark.wav* (CC0), cognito perceptu's rain recording (CC0), jimblodget's *crows.aiff* (CC BY) and HerbertBoland's *Branding_kort.wav* (CC BY). The controlled soundtracks are assembled locally. [Dataset and per-recording credits](https://github.com/karolpiczak/ESC-50/blob/master/LICENSE)
- **Natural birdsong.** *Sunbird singing 01* by Gannu03, CC BY-SA 4.0. The test preparation converts the recording to a lower-resolution H.264 MP4 and mono AAC. [Original and license](https://commons.wikimedia.org/wiki/File:Sunbird_singing_01.webm)
- **Historical visual QA pilot.** OpenCV's sample collection supplied vtest.avi and Megamind.avi. The pilot references those files by hash. Underlying video rights remain with their respective owners; the samples are excluded from this release. [Source collection](https://github.com/opencv/opencv/tree/4.12.0/samples/data)

The [evaluation log](reports/EVALUATION.md) identifies which labels came from publishers, controlled transformations and benchmark-author inspection. The open-source licenses of the tools used to process an asset do not establish rights to the asset itself.

The optional Phase 2 OCR sampler adapts the scene-selection filter from Traversaal.ai's MomentSearch at revision 875b55f. It uses PyAV to retain source timestamps and adds independent periodic OCR samples. [Upstream sampler](https://github.com/traversaal-ai/momentsearch/blob/875b55f/src/ingest/frames.py) · [Apache-2.0 license](MomentSearch-LICENSE.txt) · [Upstream NOTICE](MomentSearch-NOTICE.txt)

The optional OCR process uses PaddleOCR and two Apache-2.0 mobile checkpoints. [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) · [PP-OCRv5 mobile detection](https://huggingface.co/PaddlePaddle/PP-OCRv5_mobile_det) · [English mobile recognition](https://huggingface.co/PaddlePaddle/en_PP-OCRv5_mobile_rec)

Normal upload OCR uses the Apache-2.0 RapidOCR ONNX distribution, its bundled PP-OCRv4 detection and recognition models, and ONNX Runtime CPU. The project installs the upstream wheel with its own notices. [RapidOCR](https://github.com/RapidAI/RapidOCR) · [Tested distribution](https://pypi.org/project/rapidocr-onnxruntime/1.4.4/)

Grounded QA adapts MomentSearch’s transcript chunking and per-window evidence grouping from revision 875b55f. InFrame groups existing PostgreSQL cues, preserves each cue’s timestamp and keeps one candidate per modality and time bucket. [Transcript chunking](https://github.com/traversaal-ai/momentsearch/blob/875b55f/src/ingest/transcript.py) · [Evidence grouping](https://github.com/traversaal-ai/momentsearch/blob/875b55f/src/rag/search.py) · [License](MomentSearch-LICENSE.txt) · [Notice](MomentSearch-NOTICE.txt)
