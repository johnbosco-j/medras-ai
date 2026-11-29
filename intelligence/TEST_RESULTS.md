# Intelligence SDK verification

## Version 0.2 conversational upgrade

| Check | Executed result |
| --- | --- |
| `.venv/bin/python -m unittest discover -s tests -q` | 47/47 passed in 0.243 s on arm64 macOS, Apple M5 with 16 GiB memory, Python 3.9.6. |
| Install wheel and run demo plus `unittest` | 47/47 passed in 0.170 s under Linux arm64 Python 3.11.18. Used a single ephemeral container from the existing backend image, with `--pull never --network none`, read-only fixture mounts and `pip install --no-index --no-deps`. |
| Dependency-free macOS wheel smoke | The installed wheel produced separate Tamil-English display and speech text, picked the earlier result with its source ID, rejected a changed decimal and detected the teach-back timing mismatch. `pip check` passed. |
| `python scripts/benchmark_dialogue.py` | 57/57 synthetic expectations matched. This includes 14 presentation, 11 retrieval, 11 teach-back and 21 changed-output rejections. [Text benchmark](benchmarks/CONVERSATION.md) |
| `python scripts/train.py` and `python scripts/benchmark.py` | All seven models and three split files reproduced byte-for-byte. New query-focus model 7/16 correct, 42.2% macro F1 and about 0.05 ms median. All 52 prior workflow expectations still passed. [Model benchmark](benchmarks/RESULTS.md) |
| Evaluation overlap review | Compared normalized conversation utterances and source snippets with supervised train and validation rows. No exact overlaps found. |
| Wheel | `medras_intelligence-0.2.0-py3-none-any.whl`, 124,394 bytes. |

Wheel SHA-256

```text
653905d7857efd21c910758a24938c8014e1ee09c77e651983d92be471799b06
```

The first new fixture run identified a Hindi appointment prefix that the parser declined and an English teach-back paraphrase it missed. Both were corrected. The model measurements reflect synthetic text, and the new classifier remains advisory. Live speech synthesis, native-speaker review, backend route adoption and clinical performance remain outside this test run.

## Version 0.1 baseline

### Executed checks

| Check | Environment and outcome |
| --- | --- |
| `.venv/bin/python -m unittest discover -s tests -q` | 40/40 passed in 0.230 s on Apple M5, 16 GiB, arm64 macOS, Python 3.9.6. Pillow extra enabled. |
| Wheel install, demo and `python -m unittest discover -s /sdk-tests -v` | 40/40 passed in 0.167 s on Linux arm64 Python 3.11.18, in one ephemeral `medras-app-backend:latest` container with `--network none --pull never`. Installed wheel via `--no-index --no-deps`. Host test and script mounts were read-only. |
| Core-only fresh virtual environment | Installed wheel with `--no-index --no-deps`. The demo ran with only the SDK, pip and setuptools installed. `pip check` passed. |
| Wheel contents | Universal wheel, 107,749 bytes. Contains 6 original compact model weights. No GGUF, raw dataset, or environment files. All runtime dependencies are optional extras. |
| `python scripts/train.py` repeated | 6 model JSON and 3 split JSONL artifacts were byte-identical after retraining. 232 train rows, 112 validation rows, 128 test rows. |
| `python scripts/benchmark.py` | 52/52 synthetic workflow expectations matched. Classifier mistakes and timing are reported separately in [benchmarks/RESULTS.md](benchmarks/RESULTS.md). |
| `python scripts/evaluate_local.py <gguf>` with CPU and Metal | Both runs completed on Apple M5. One correct quote out of 12 and five valid indexes in each run. Disabled by default. [CPU report](benchmarks/local_gguf.json), [Metal report](benchmarks/local_gguf_metal.json) |
| Shared `docker compose config --quiet` | Parsed successfully. `docker compose ps` showed the existing backend and frontend containers healthy. A new full stack was outside the SDK verification. |

Wheel SHA-256

```text
698751a341f9010cf6a96536008eda87e26ec28baa2490ac1da21bdfe0d17ba9
```

The synthetic demo starts with a transcript and an exact discharge-sheet snippet. It returns a cited follow-up with a date/time and detects a Tanglish teach-back mismatch. It stops at the point where the backend needs confirmation.

### Failures and scope

- The first Python 3.9 import exposed an evaluated union type alias. The alias was corrected and both Python versions passed the suite.
- The first download capped the Qwen file at 410 MB. Publisher metadata identified a 491,400,032-byte file. The retry was capped at 500 MB and matched the publisher's SHA-256.
- The rule intent router missed 11/48 held-out synthetic rows. The learned intent model missed 22/48. The Shield default marked all 12 suspicious messages for review or as uncertain and also flagged 2/12 no-indicator messages. Benchmark JSON contains the failed examples and per-language metrics.
- The optional GGUF quality probe showed poor relevance and frequent abstention. Keep lexical selection as the default. The GGUF run was on Apple M5. Linux CPU inference for GGUF and M1-specific performance remain unmeasured.
- The current backend adapter requires the corrections documented in [HANDOVER.md](HANDOVER.md). Live microphone, speech synthesis, real document OCR, end-to-end calendar execution and clinical performance are outside this SDK test report.
