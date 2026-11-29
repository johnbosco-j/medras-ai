# Backend integration

Install from app root with `python -m pip install ./intelligence`. Core imports work on Python 3.9+. Use Python 3.10+ to resolve annotations at runtime. All public interfaces return frozen dataclasses unless their return type is scalar. Use the app's FastAPI `jsonable_encoder` or explicitly encode dates/times as ISO, Decimals as precision-preserving strings, and tuples as JSON arrays. Publish only authorized response fields. Keep full SDK objects and raw spans out of logs.

The backend still owns authorization, OCR, transcription metadata, medical field confirmation, user action confirmation, scheduling, and persistence. Scope inputs in SQL first. Set `EvidenceFilters.patient_id` from the authorized profile. A returned appointment or a `calendar_confirmation` label is data. Only your explicit, idempotent confirmation endpoint may write an appointment.

## Document-to-follow-up example

```python
from medras_intelligence import Chunk, EvidenceFilters, SourceRef, generate_grounded_answer

patient = "SYNTHETIC-001"
source = SourceRef(
    document_id="doc-001", page=1, span_id="span-042", patient_id=patient,
    snippet="Follow-up: 15 Dec 2026 at 10:00 Asia/Kolkata",
    document_title="SYNTHETIC discharge sheet", confidence=0.99,
)
answer = generate_grounded_answer(
    "Ennoda next appointment eppo?",
    [Chunk(source, kind="appointment")],
    "ta",
    filters=EvidenceFilters(patient_id=patient),
)
assert answer.grounded and answer.appointment is not None
assert answer.citations[0].snippet == source.snippet
# Read back source date/time, validate scheduling context, and obtain confirmation.
```

A full runnable example is in [scripts/demo.py](scripts/demo.py). App adapters should map a citation explicitly.

```python
citations = [
    {"document_id": ref.document_id, "document_title": ref.document_title,
     "page": ref.page, "snippet": ref.snippet, "confidence": ref.confidence}
    for ref in answer.citations
]
```

## Intent mapping

`classify_intent(text: str, language: str | None = None, *, medication_names: tuple[str, ...] = ()) -> IntentResult`.

`IntentResult` has `intent: str`, `language: str`, `confidence: float`, `matched_rules: tuple[str, ...]`, `entities: tuple[Entity, ...]`, `needs_clarification: bool` and `target_language: str | None`. `Entity` stores `kind, text, start, end`; offsets are half-open Python character indexes into the exact original input. Supply known spelling(s) for exact medication-name matching. `extract_entities(text, medication_names=())` also works independently. It extracts supported dosage units and date/time shapes. Dates and time spans are candidates until validated.

| SDK intent | App handling |
| --- | --- |
| `document_explanation` | `record_qa` |
| `historical_comparison` | `historical_comparison`; scope by analyte, specimen, date and context |
| `medication_retrieval` | `medication_review`; retrieve confirmed instructions or ask for review |
| `appointment_retrieval`, `care_task_creation` | `appointment_schedule`; select date/time evidence, then propose only after field review |
| `bill_explanation` | `bill_review` |
| `unsupported_clinical` | `unsupported_clinical_why` or app-safe abstention |
| `emergency_assistance` | `emergency_escalation`; render the app's verified local emergency guidance |
| `safety_blocked` | Return safe abstention |
| `clarification` | Ask for one clear request |
| `calendar_confirmation` | Route to confirmation only if the correct pending action and session already exist |
| `language_switch` | Switch to `target_language` after checking speech provider support |
| `teach_back`, `healthcare_scam_screening` | Route to dedicated workflows |

`language` is a supported explicit base/locale hint or inferred from script/transliteration. Intent confidence is a heuristic rule signal (0 on no match, 0.35 on ambiguous match, 0.9 on ordinary route, 1 on a matched safety override). It does not measure recognition accuracy, clinical confidence or consent.

## Evidence and grounding

| Type | Fields |
| --- | --- |
| `SourceRef` | Required `document_id: str, page: int, span_id: str, snippet: str, patient_id: str`. Optional `document_title: str="", confidence: float\|None=None, start: int\|None=None, end: int\|None=None`. |
| `Chunk` | `source: SourceRef, kind: str="chunk", recorded_on: date\|None=None, needs_review: bool=False, injection_flagged: bool=False, embedding: Sequence[float]\|None=None, confirmed: bool=False`. |
| `EvidenceFilters` | Required `patient_id: str`. Optional `document_ids: frozenset[str], kinds: frozenset[str], from_date: date\|None, through_date: date\|None, minimum_coverage: float=0.5, minimum_source_confidence: float=0.75`. Empty sets permit all within patient scope. Date constraints are inclusive and exclude unknown dates. |
| `RankedEvidence` | `chunk, score: float, coverage: float, matched_terms: tuple[str, ...], sufficient: bool`. |
| `GroundedAnswer` | `answer: str, language: str, intent: str, grounded: bool, citations: tuple[SourceRef, ...], uncertainties: tuple[str, ...], appointment: Appointment\|None, source_language_preserved: bool`. |

- `rank_evidence(query, chunks: Sequence[Chunk], filters, *, limit: int | None = 8, query_embedding: Sequence[float] | None = None) -> tuple[RankedEvidence, ...]`. BM25 is transformed by `score / (1 + score)` and can receive a nonnegative cosine bonus up to 0.2. Coverage is the fraction of unique normalized query terms observed. Vector-only hits may rank but fail lexical sufficiency. Embeddings must be finite, nonzero and in the same space. This SDK accepts embeddings supplied by a caller and has no embedded encoder.
- Evidence must have a unique `(document_id, span_id)` within the selected scope. Page numbers are one-based. Pass both original offsets or omit both if your page spans were reconstructed. Mark the whole document's matching chunks as `injection_flagged` when ingestion flags it. Reject unsupported `sufficient=False` hits for answers. Low or unknown extraction confidence may place a candidate into review.
- `generate_grounded_answer(query, evidence: Sequence[Chunk], language=None, *, filters, selector=None)` accepts exact source excerpts. Supporting quote and citations come from one authorized span. Conflicting or unreadable appointment evidence causes review. Conflicting medication rows cause review and require `confirmed=True` for an exact quote. A latest-record request uses explicit record dates. Multiple matching numerical readings require a narrower source selection. `grounded=False` can include review citations. Localization applies to wrapper text. A quoted source may be in a different language.
- Supported evidence kinds are `chunk`, `observation`, `lab_report`, `discharge_summary`, `appointment`/`followup`/`follow_up`, `medication`/`prescription`/`medication_instruction`, and `bill`/`bill_item`/`bill_total`. Use a narrowed authorized document filter for a user's explicitly selected record. Bill arithmetic and historical deltas have dedicated functions. A generic meeting or document chunk is deliberately insufficient for automated appointment extraction.
- Optional `selector(question: str, accepted_quotes: tuple[str, ...]) -> int | None` receives at most eight prevalidated quotes from one document on document-explanation queries. It only changes which exact quote wins. Out-of-range indexes and anticipated runtime failures revert to lexical order. The SDK supplies no external tools or network client.

## Date, observations and Verify

- `normalize_date(text: str, order: Literal["DMY", "MDY"] | None = None) -> DateResult` provides original text, `resolved|ambiguous|invalid|missing`, optional `date` and zero or more alternative dates. Pass ordering only for a verified document format. No current-year/year-century inference.
- `extract_appointment(source: SourceRef, order=None) -> Appointment` returns `status: resolved|review|missing`, source, optional `date_entity`/`time_entity`, date `on`, clock `at`, textual `timezone` and optional `reason`. Accepted grammar is one explicitly labelled appointment field, one date, optional 24-hour time or AM/PM and optional printed zone; prose, date ranges, cancellations, multiple fields and relative times go to review. The app verifies upcoming status and timezone. Missing time stays absent; ask for clarification or offer an all-day event subject to explicit acceptance.
- `Observation(metric: str, value: Numeric | None, unit: str | None, source: SourceRef, observed_on: date | None = None, specimen: str | None = None, method: str | None = None, context: str | None = None, reference_range: str | None = None, needs_review: bool = False)`. `Numeric` accepts finite `Decimal`, `str`, `int` or `float` within a bounded range. Preserve source identity and original unit. Prefer strings or Decimal for precision. Use the exact analyte label from the source, including words like “fasting” when part of the label.
- `compare_observations(previous, current) -> ObservationComparison` returns both input observations, `comparable|review`, optional `delta: Decimal`, and `reason`. It compares chronological, same-patient, same-metric, same-unit values supported by a source line with equivalent specimen/method/context. Cross-patient pairs raise `ValueError`. Metadata that is absent in both records remains unknown. Pass complete metadata when comparison is clinically sensitive. `observation_chunk(observation)` adapts it to `Chunk` and flags unverified readings.
- `validate_medical_claims(answer: str, evidence: Sequence[Chunk], *, patient_id: str) -> ClaimCheck` accepts a single exact source line or whole exact span. Result fields are `supported: bool, sources: tuple[SourceRef, ...], unsupported: tuple[str, ...]`. Validate the unwrapped quotation before formatting. Unsupported paraphrases can be true, so prefer exact quote composition.
- `ExpectedInstruction(source, confirmed: bool, medication: str | None = None, dose: str | None = None, timing: str | None = None, frequency: str | None = None)` requires one clinician-approved source instruction. Give every recognized critical field printed in that source. Supported timings are `before_breakfast`, `after_breakfast`, `before_food`, `after_food`, `at_bedtime`. Frequencies are `once_daily`, `twice_daily`, `three_times_daily`. Supply dose as one amount and unit (e.g. synthetic `"5 mg"`), retaining strength and dose distinctions upstream. Narrow the original source to the exact confirmed instruction span rather than a whole OCR paragraph.
- `verify_teachback(instruction, response: str, language=None, *, transcript_confidence: float | None = None, transcript_confirmed: bool = False, related: Sequence[ExpectedInstruction] = ()) -> TeachbackResult`. A transcript with missing STT confidence requires explicit user confirmation of the transcript. Confidence below 0.85 remains ambiguous. Unrecognized qualifiers or competing instructions cause ambiguity even with high transport confidence. `TeachbackResult` contains `status, fields: tuple[FieldCheck, ...], sources: tuple[SourceRef, ...], reason`. Each check stores `field, status: matched|missing|mismatch|ambiguous, expected, source_text, observed: tuple[str, ...]`.

| Verify SDK | HTTP contract |
| --- | --- |
| `correct` | `matched` |
| `partially_correct` | `partial` |
| `incorrect` | `mismatch` |
| `ambiguous` | `unclear` |
| `professional_clarification_required` | `professional_review` |

- `compare_medication_instructions(previous, current, *, explicitly_supersedes=False)` returns `InstructionComparison(status, differences, sources)`. `documented_change` requires two verifiable confirmed instructions and an explicit backend-verified supersession link. Newer date alone has no special meaning.

## Extensions

| Callable | Output and rules |
| --- | --- |
| `screen_healthcare_message(message: str, language=None) -> ShieldResult` | `status: review\|uncertain\|no_indicators, indicators, model_suspicion: float, guidance`. Scans English, Tamil, Hindi and code-mixed text locally. The advisory score is uncalibrated. An unverified link is just an indicator. |
| `predict_specialized(text: str, task: str) -> ModelPrediction` | Tasks `intent, document, care, ambiguity, date_candidate, shield`. Returns `label, confidence, scores: dict[str,float], known_features: int`. These softmax scores are uncalibrated. `rank_appointment_date_candidates(text)` returns exact `DateCandidate(text, start, end, appointment_score)` rows for assisted review. |
| `analyze_bill(items: Sequence[BillItem], declared_total: Numeric \| None = None, *, total_source=None, currency="INR", bill_discount=0, bill_tax=0) -> BillAnalysis` | Inputs `BillItem(description, source, quantity, unit_price, stated_total, discount=0, tax_amount=None, tax_percent=None, service_id=None)`. Returns `calculated_total, stated_line_sum, declared_total, issues, currency`. The declared total requires its own source. Issues link exact source refs, expected and recorded Decimals. Two-decimal, half-up rounding per line. Give known distinct service IDs for legitimate repeats. Credits and unsupported input arithmetic need review. `compare_bill_totals(estimate, final, estimate_source, final_source, *, estimate_currency="INR", final_currency="INR")` returns a linked `BillIssue`. |
| `assess_document_quality(image: bytes \| PIL.Image.Image) -> DocumentQuality` | Requires `image` extra. Bytes must be JPEG/PNG ≤20 MiB, all images ≤25 megapixels. Returns width, height, luminance, contrast, edge strength, orientation flag, quality flags and suggested rescanning actions. EXIF rotation is checked. Landscape and border clipping are heuristic prompts for human review. |
| `rank_healthcare_facilities(location: Location, facilities: Sequence[Facility], *, require_services=frozenset(), require_wheelchair=False, limit=5)` | `Location(latitude, longitude)`; `Facility(id, name, location, verified_source, services, wheelchair_access)`. Requires an upstream verified source. Returns `NearbyFacility(facility, straight_line_km)`. |
| `plan_appointments(visits: Sequence[Visit], available_from: datetime, travel_minutes: Sequence[Sequence[int]]) -> RoutePlan` | `Visit(id, earliest, latest, duration_minutes)` uses timezone-aware start windows. Matrix is directed, ordered as origin then inputs, with total size `(n+1)²`. Exact earliest finish for up to 10 visits, no return trip. Outputs status, arrival/start/departure and duration for each stop, finish or reason. Timing uses the caller's matrix. All return times are presented in the origin timezone. |
| `prepare_emergency_information(patient_id, fields: Sequence[PassportField])` | Filters `PassportField(label, value, source, confirmed_at, share_approved)` by caller-authorized patient ID, share approval, content and timezone-aware confirmation time. Preparation only. |

Invalid input shape, bounds or inconsistent scope usually raises `ValueError`. Missing clinical evidence and document ambiguity use typed result statuses. Handle missing Pillow explicitly. Local model bindings unavailable raise `RuntimeError` when constructing the optional selector. Keep this selector disabled for default MEDRAS release. 

## Conversational rendering

`render_conversation(intent, evidence, *, filters, language="en-IN", medication_names=()) -> ConversationResponse` is ready to import. Call it after selection of one authorized exact span with its actual review, confidence and confirmation state. Recognized intents include the SDK and backend spellings for document Q&A, appointments and medication lookup. `ta-IN`, `ta-mixed`, `en-IN`, and `hi-IN` select explicit language styles.

Populate `answer` from `display_answer`, `spoken_summary` and `speakable_answer` from `speakable_answer`, and `speech_segments` and `pronunciation_terms` directly. Deliver these speech fields without a second numeric, timezone or medication normalizer. Emit citations with the original snippet and one-based page. `answered` means the presentation is supported, `clarification` means ask for review, and `abstained` means the request is outside the supported route or evidence scope. Absence of the appointment time stays explicit and requires action review.

`validate_conversation_text(display_answer, speakable_answer, evidence, *, intent, filters, language, medication_names=(), speech_segments=None) -> ConversationCheck` recomputes the permitted presentation from the evidence. On a mismatch, use the deterministic render or request clarification. `accepted` verifies the supplied presentation against the renderer, so an accepted abstention still cannot answer a question. This API checks a finite presentation grammar and does not infer semantic equivalence for arbitrary model paraphrases.

Install 0.2 from `intelligence/` with `python -m pip install .` and run `python scripts/demo_conversation.py`. A supported observation row contains a single known analyte and an exact numeric token plus a recognized unit. The engine renders its value and unit differently in speech, with explicit decimal digits and an exact allowlisted unit pronunciation. For other supported record snippets it adds a short wrapper around the verbatim quotation. It preserves the original source case, negation, date and time. It does not derive clinical conclusions or normalize eligibility for scheduling.

Appointment text requires one explicit date and a printed `Asia/Kolkata` zone if a clock is present. Missing time is presented explicitly; missing or ambiguous zone returns clarification. A medicinal instruction requires an actual confirmed chunk plus one exact known medication mention supplied via `medication_names`. For comparison work or answers with multiple independent claims, keep the existing verified backend path or render each independently after upstream claim selection.

`segment_speech(text, protected_phrases=()) -> tuple[str, ...]` splits sentence boundaries without cutting protected medication names, abbreviations, dates, times or decimal values. Providers must receive the checked `speech_segments` directly. For unknown TTS locales, map the code-mixed display style to the provider’s supported Tamil locale separately.

## Follow-up retrieval and teach-back presentation

`rank_conversation(question, chunks, filters, *, language=None, context=None, limit=5, known_medications=()) -> DialogueRetrieval` returns `status` (`matched|clarification|abstained`), `plan`, `hits` (`RankedEvidence`) and `reason`. `normalize_conversation_query(question, *, patient_id, language=None, context=None, known_medications=()) -> QueryPlan` can be used without ranking. A plan carries a supported locale (`ta-mixed` is retained), lexical focus, time direction and contextual document/date bounds. `QueryContext(patient_id, focus, document_id, recorded_on=None)` is a backend-created report antecedent from the last verified result. Store it only in the active authorized session. A relative follow-up cannot expand document or patient scope. Supply trustworthy `recorded_on` metadata as Python `date` values. BM25 score, lexical coverage and source confidence values remain separate. Similar but different tests such as HbA1c and blood glucose stay distinct.

`render_teachback(instruction, response, language="en-IN", *, transcript_confidence=None, transcript_confirmed=False, related=()) -> TeachbackConversation` returns the existing structured `assessment` and a localized `presentation`. Match, partial and mismatch responses quote the exact verified instruction. Uncertain or conflicting instructions return a clarification prompt. The optional `ExpectedInstruction.clock` accepts a literal 24-hour clock with minutes or a marked AM/PM time. Verified unqualified AM/PM and matching 24-hour notation are considered equivalent for teach-back. A negated restatement retains field checks and requests clarification with reason `negated_restatement`. Use the existing Verify-to-HTTP status table above.

`predict_specialized(text, "query_focus")` loads the seventh small CPU model from the package. Labels are `laboratory`, `appointment`, `medication` and `other`. Its held-out quality supports experimental inspection only. Keep evidence and action routing on deterministic checks.
