# Agent 4 handover

Version 0.2 is installable with `python -m pip install ./intelligence` from the app root. The new exports are `render_conversation`, `validate_conversation_text`, `segment_speech`, `rank_conversation`, `normalize_conversation_query`, and `render_teachback`. See [the conversation contract](INTEGRATION.md#conversational-rendering) and [the runnable demo](scripts/demo_conversation.py).

## Backend adoption

- For one authorized, verified claim, pass its exact `SourceRef` and `Chunk` to `render_conversation`. Use its answer, speech, segments and pronunciation fields directly. Avoid running a second content-altering voice normalizer on this path. The resulting text is ready for an existing TTS provider.
- For relative questions, pass the last verified report focus and chronology from the authorized session as `QueryContext`. Respect a clarification or abstention before selecting evidence. Keep session state, authentication and action proposals in the backend.
- The current backend source calls `sdk_verify_teachback(req.spoken_transcript, sdk_exp)` with the arguments reversed and suppresses the exception. Use `render_teachback(sdk_exp, req.spoken_transcript, req.language, ...)` or the existing SDK verifier in that order. Map the assessment status explicitly, pass the exact source dose and time if known and relay genuine transcript confirmation or STT confidence. A current backend request can have only the transcript, so gather confirmation in the UI or existing session before treating it as verified.
- Keep unresolved dates and unknown timezones in the clarification flow. Pass DMY only for a verified source format. The SDK presentation does not create action proposals. The backend’s current fuzzy date fallback remains a separate integration decision.
- For unsupported intents and complicated, multi-claim responses, keep existing backend workflows with their own evidence checks. The new formatter accepts a finite source grammar. The verifier refuses arbitrary LLM rewrites.

## Verification

The SDK tests cover exact source citations, protected speech segmentation, scope, ambiguous names, chronology, and before/after and numeric fidelity. The multilingual synthetic text benchmark records 57/57 matching expectations, including 21/21 altered-output rejections. The seventh trained model (`query_focus`) scored 7/16 on held-out synthetic rows. Keep it advisory and leave the earlier Qwen trial disabled. See [TEST_RESULTS.md](TEST_RESULTS.md), [MODEL_CARD.md](MODEL_CARD.md) and [REUSE_AUDIT.md](REUSE_AUDIT.md).

Live TTS quality and route adoption belong to the assembled app. No external inference or backend changes are required to install the SDK.
