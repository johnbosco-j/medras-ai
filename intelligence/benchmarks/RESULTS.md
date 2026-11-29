# MEDRAS intelligence benchmark

Synthetic text and fixtures on macOS-27.3-arm64-arm-64bit, Python 3.9.6. These experiments do not establish clinical or real-world performance.

| Classifier | Correct | Accuracy | Macro precision | Macro recall | Macro F1 | p50 ms | p95 ms | Model bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ambiguity | 3/8 | 37.5% | 21.4% | 37.5% | 27.3% | 0.043 | 0.219 | 13121 |
| care | 13/16 | 81.2% | 86.7% | 81.2% | 80.3% | 0.077 | 0.118 | 49233 |
| date_candidate | 4/8 | 50.0% | 50.0% | 50.0% | 46.7% | 0.072 | 1.963 | 8659 |
| document | 17/24 | 70.8% | 61.1% | 70.8% | 65.1% | 0.128 | 0.177 | 123945 |
| intent | 26/48 | 54.2% | 58.1% | 54.2% | 53.0% | 0.167 | 0.278 | 169976 |
| query_focus | 7/16 | 43.8% | 44.0% | 43.8% | 42.2% | 0.053 | 0.108 | 31352 |
| shield | 17/24 | 70.8% | 71.0% | 70.8% | 70.8% | 0.059 | 0.078 | 24739 |
| rule_intent | 37/48 | 77.1% | 82.6% | 77.1% | 76.3% | 0.044 | 0.062 | — |
| shield_review_or_uncertain | 22/24 | 91.7% | 92.9% | 91.7% | 91.6% | 0.084 | 0.630 | — |

| Workflow | Matches | p50 ms | p95 ms |
| --- | ---: | ---: | ---: |
| retrieval | 6/6 | 0.071 | 0.162 |
| appointment_date_time | 6/6 | 0.064 | 2.674 |
| exact_entity_spans | 4/4 | 0.024 | 0.135 |
| learned_date_candidate_top1 | 4/4 | 0.120 | 0.162 |
| citation_correctness | 3/3 | 0.235 | 1.149 |
| critical_numeric_consistency | 5/5 | 0.007 | 0.014 |
| teach_back | 9/9 | 0.147 | 2.357 |
| unsupported_question_abstention | 6/6 | 0.043 | 0.170 |
| injection_abstention | 4/4 | 0.107 | 0.133 |
| financial_arithmetic | 5/5 | 0.034 | 0.118 |

Peak RSS for this process was 23.5 MiB. Peak RSS before loading models was 18.8 MiB. Timings are one call per row, in process.
The JSON contains per-class metrics, per-language results and failed examples. Shield treats uncertainty as a positive operational signal for further verification, so review and uncertainty are counted together.
