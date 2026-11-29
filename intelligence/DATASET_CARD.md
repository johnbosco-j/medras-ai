# MEDRAS synthetic dataset card

Original fictional examples for SDK development and evaluation. Text examples, dates, model training labels, names such as “Medicine C,” facility examples and URLs are synthetic. Links use reserved `.invalid` hosts and never need to be opened. This release includes no patient data, scraped messages, speech recordings or source-project corpora.

## Composition and boundaries

| Task | Labels | Train | Validation | Test |
| --- | ---: | ---: | ---: | ---: |
| Intent | 12 | 96 | 48 | 48 |
| Document category | 6 | 48 | 24 | 24 |
| Care instruction category | 4 | 32 | 16 | 16 |
| Instruction ambiguity | 2 | 16 | 8 | 8 |
| Appointment-date candidate context | 2 | 16 | 8 | 8 |
| Healthcare message screening | 2 | 24 | 8 | 24 |
| **Total** | | **232** | **112** | **128** |

`families.tsv` contains one scenario family per line. Each family has English, Tamil, Hindi and Romanized Tamil-English variants. All four stay in the same split. `scripts/train.py` generates the three JSONL files with a family ID, split, language, task, label and text. Different date values/formats are used per split, and the learned model sees dates masked. The training script checks family membership, normalized duplicates and normalized character-sequence similarity ≥0.90 within each task across split pairs. Shared domain words are expected. The check is lexical, so similarity in meaning or translation can remain.

Models fit the train split. Validation drives hyperparameter selection and the test split is used for reporting. `gguf_probe.json` is a separate 12-item, four-language synthetic exact-quote selection probe. The test suite adds independently authored scenarios and unit assertions. `scripts/benchmark.py` contains separate synthetic workflow fixtures used to measure expected outputs.

## Interpretation

The small balance of classes, author-generated wording, literacy assumptions, no native-speaker review, and limited transliteration patterns constrain generalization. The corpus lacks real OCR and speech noise, local dialects beyond examples, most clinical conditions/units, diverse prescription formats, representative legitimate billing formats and emergent fraud behavior. Predictions are development diagnostics. Patient-facing conclusions, scheduling and clinical recommendations require their own review and evidence path.

License for the authored dataset is MIT under [LICENSE](LICENSE). Keep training isolated from production or patient data.

## Version 0.2 additions

The `query_focus` task adds 48 training, 16 validation and 16 test rows across the four study languages. Totals for this version are 280 train, 128 validation and 144 test rows across seven tasks. The earlier six task rows and model weights were retained.

`conversation_eval.json` is a separate deterministic regression corpus with 14 presentation, 11 retrieval and 11 teach-back cases plus 21 deliberately modified display or speech outputs. It covers conversational Tamil, Tamil-English code-mixing, Indian English and Hindi. Tamil wrappers use everyday phrases such as “உங்க ரிப்போர்ட்ல” and “நேரம் குறிப்பிடல”. Mixed-language examples retain English terms where patients commonly switch languages. Hindi fixtures check native-script dates as well as the surface wording. The authored phrases received a text-only linguistic review during development. Independent speaker review, voice quality, accent coverage and clinical validation remain unmeasured. The signed synthetic value is an adversarial text fidelity case.

The transcript and evidence strings are not inputs to supervised training. The evaluation checks exact text where specified, source IDs, structured outcomes and rejection of modified medical facts. It does not estimate population-level accuracy.
