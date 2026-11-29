# MEDRAS intelligence model card

## Default runtime

The default pipeline uses Unicode-aware rules, exact entity spans, deterministic date/time parsing, BM25, patient and source validation, and conservative abstention. It produces localized wrapper text around verbatim source quotes. Supported transcript patterns cover English, Tamil, Tanglish and selected Hindi. The pipeline needs no external inference and no model weights for document Q&A or teach-back. NLP confidence is a routing heuristic. It does not establish medical certainty.

## Six independently fitted supervised models

The training script fits sparse multinomial Naive Bayes on normalized character n-gram and word presence features, with Laplace smoothing. It selects maximum n-gram size and smoothing on the validation set. URLs and numbers are masked, and date candidate context uses a placeholder. Per-class sufficient statistics are serialized as rounded log weights in JSON. Inference and training work in one Python process using the standard library. Softmax values are uncalibrated.

| Artifact | Bytes | Use |
| --- | ---: | --- |
| `intent.json` | 169,976 | Experimental alternative transcript label |
| `document.json` | 123,945 | Advisory document category |
| `care.json` | 49,233 | Advisory care instruction category |
| `ambiguity.json` | 13,121 | Experimental ambiguity label |
| `date_candidate.json` | 8,659 | Advisory rank of exact date spans |
| `shield.json` | 24,739 | Advisory healthcare-message score alongside deterministic indicators |

All six artifacts total 389,673 bytes. They were trained from scratch for specific tasks with MEDRAS synthetic examples. No model fine-tuning was performed. A total of 128 synthetic test rows were held out across tasks. The default rule router scored 37/48 on the held-out intent rows, compared to 26/48 for the learned baseline. The learned ambiguity and date-candidate classifiers performed near or below chance on their tiny test sets. Shield rules plus the advisory score flagged or expressed uncertainty for 12/12 suspicious test messages and flagged two of 12 no-indicator messages. See [benchmarks/RESULTS.md](benchmarks/RESULTS.md) and [benchmarks/results.json](benchmarks/results.json) for measured accuracy, precision, recall, F1, per-language errors, latency and RSS.

## Optional GGUF evaluation

| Candidate | License and rationale | Evaluation |
| --- | --- | --- |
| Qwen2.5-0.5B-Instruct Q4_K_M | Apache-2.0, official GGUF, 491,400,032 bytes. Publisher describes multilingual and structured response capabilities. Its listed language examples did not establish Tamil or Hindi quality. [Official model card](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF), [weight file and checksum](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/blob/main/qwen2.5-0.5b-instruct-q4_k_m.gguf) | Ran on available Apple M5 with 16 GiB RAM. Five of 12 cases returned a usable index and one selected the correct quote. Remains disabled in default workflow. |
| Gemma 3 1B IT QAT Q4_0 | Gemma terms apply. Publisher reports multilingual coverage across more than 140 languages across the family, and supplies an official quantized text model. [Official model card](https://huggingface.co/google/gemma-3-1b-it), [official quantized GGUF](https://huggingface.co/google/gemma-3-1b-it-qat-q4_0-gguf) | Reviewed as a follow-up candidate. Tamil and Hindi quote selection, memory and throughput have yet to be measured. |

The Qwen probe contained three cases per language (English, Tamil, Hindi and Tanglish). Both CPU and Metal chose one correct quote from 12. The result was 0/3 in English, Tamil and Hindi and 1/3 in Tanglish. The 2,048-token context and two threads yielded 312.1 ms median latency with no GPU layers and 166.6 ms with Metal offload. Peak process RSS was about 622 MiB and 630 MiB respectively. RSS is process-wide and does not isolate GPU allocations. The cold CPU load was 24.06 s and the later Metal run loaded in 0.32 s with file-cache effects, so the startup numbers do not measure comparable cold starts. Linux/macOS compatibility for the runtime is documented by upstream. The **SDK** was verified on Linux; the **GGUF trial** ran on macOS. [llama.cpp platform support](https://github.com/ggml-org/llama.cpp/releases), [llama.cpp Python bindings](https://github.com/abetlen/llama-cpp-python)

A grammar constrains the local selector to a candidate index or abstention. Only the prevalidated quote chosen by that index can be rendered. Invalid selection returns to deterministic ranking. Clinical, appointment and medication paths use their own handling and bypass the selector. The probe measures candidate selection quality and formatting acceptance. It does not validate open-ended responses, translation, or clinical performance.

## Reproduce the optional trial

Use the verified [config](models/gguf-candidates.json), or supply another locally licensed compatible GGUF. From the SDK directory:

```sh
# Use this extra on Linux CPU with the upstream C build toolchain.
python -m pip install '.[local]'

# Apple Silicon binary used for the benchmark. Install . as well if needed.
python -m pip install --only-binary=llama-cpp-python 'llama-cpp-python==0.3.16' \
  --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/metal

mkdir -p .venv/local-models
curl -fL --max-filesize 500000000 \
  -o .venv/local-models/qwen2.5-0.5b-instruct-q4_k_m.gguf \
  https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/6dd44a1/qwen2.5-0.5b-instruct-q4_k_m.gguf
shasum -a 256 .venv/local-models/qwen2.5-0.5b-instruct-q4_k_m.gguf
python scripts/evaluate_local.py .venv/local-models/qwen2.5-0.5b-instruct-q4_k_m.gguf
python scripts/evaluate_local.py .venv/local-models/qwen2.5-0.5b-instruct-q4_k_m.gguf \
  --gpu-layers -1 --output benchmarks/local_gguf_metal.json
```

Compare the checksum with the value in the config before loading. CPU is the default. The optional model uses a local file and receives only query text and eligible quotes. See [DATASET_CARD.md](DATASET_CARD.md) for coverage limits. Larger models, MLX, ONNX and additional languages remain research candidates.

## Conversational upgrade and query-focus model

Version 0.2 retains the six earlier artifacts and adds `query_focus.json` (31,352 bytes). The seven task-specific models total 421,025 bytes. `query_focus` was fitted from 48 synthetic rows, with 16 validation rows for selection and 16 held-out test rows. The test result was 7/16 correct, with 42.2% macro F1 and approximately 0.05 ms median in-process latency on the 16 GiB Apple M5. All scores are uncalibrated. The learned focus model is advisory and does not choose evidence or control follow-up actions. See [the model benchmark](benchmarks/RESULTS.md) for exact timings and [the conversational benchmark](benchmarks/CONVERSATION.md) for deterministic fidelity and retrieval results.

This upgrade uses the CPU-only rules and small trained artifacts by default. The earlier Qwen evaluation remains the latest optional GGUF measurement. No weights were downloaded or loaded during this upgrade.
