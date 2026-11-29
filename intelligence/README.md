# MEDRAS Intelligence SDK

`medras_intelligence` is a local Python SDK for the MEDRAS document-to-care workflow. It routes English, Tamil, Tanglish and selected Hindi transcripts, retrieves patient-scoped evidence, checks critical fields, and compares teach-back with a confirmed source. Version 0.2 adds conversational display and speech text, evidence checks for both channels, and scoped follow-up retrieval. It also provides bill arithmetic, healthcare-message screening, image quality and appointment travel planning.

## Quick start

From `medras-app/intelligence/` with Python 3.9 or later:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
python scripts/demo_conversation.py
python -m unittest discover -s tests -v
```

Core installation uses pinned build tools and has zero runtime dependencies. The test suite exercises scan quality when Pillow is installed via `python -m pip install '.[image]'`. On Python 3.9 use normal imports and dataclass access. Use Python 3.10 or later for runtime evaluation of type annotations.

The demo uses a synthetic transcript and source span and shows separate display and speech text. In the application, the backend supplies authorized OCR spans, observations and transcription metadata. It handles audio, review, action confirmation and calendar persistence. The SDK returns an exact quote and citation, with a localized lead-in in English, Tamil or Hindi. OCR source text stays in its original language.

## Train and evaluate

```sh
python scripts/train.py
python scripts/benchmark.py
python scripts/benchmark_dialogue.py
```

Training uses only the standard library. It fits seven small supervised character/word models from original synthetic examples. Model outputs are advisory. The default intent router and date parser stay deterministic. Results and failed examples are in [benchmarks](benchmarks/RESULTS.md). After regenerating weights, reinstall `.` to update a non-editable installation.

## Optional components

| Extra | Purpose |
| --- | --- |
| `image` | Pillow PNG/JPEG thumbnail scan heuristics |
| `local` | Explicitly load a local GGUF via llama.cpp Python bindings |
| `training` | Optional scikit-learn experiments. The reference training script requires no extra. |
| `optimization` | Optional OR-Tools experiments. The shipped bounded route planner uses the standard library. |

The GGUF selector stays disabled for the default workflow. The small Qwen trial underperformed in the multilingual quote-selection probe. See [MODEL_CARD.md](MODEL_CARD.md) for setup and measured results. Core startup requires zero model downloads or credentials.

See [INTEGRATION.md](INTEGRATION.md) for backend types, thresholds and serialization. See [HANDOVER.md](HANDOVER.md) for release status. The package and original synthetic artifacts are MIT-licensed under [LICENSE](LICENSE).
