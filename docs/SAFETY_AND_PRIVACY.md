# MEDRAS AI — Safety, Privacy, and Clinical Boundaries

## Clinical & Medical Safety Guardrails
- **No Diagnosis or Prescribing:** MEDRAS explains uploaded documents and organizes confirmed follow-ups. It never diagnoses diseases, prescribes drugs, or alters treatment.
- **Evidence Grounding:** Answers about uploaded records include document ID, title, page number, and snippet citations. When evidence is missing, MEDRAS explicitly abstains (`grounded: false`).
- **Conflicting Instructions:** Differing medication instructions across documents (e.g., `before breakfast` vs `after breakfast`) are cross-linked (`conflict_with_id`) and flagged for professional review rather than silently choosing one.
- **Teach-Back Boundaries:** Spoken teach-back detects timing or numeric restatement mismatches and flags clinician/pharmacist review. It is a comprehension check, not proof of adherence.
- **Emergency Escalation:** Urgent symptom phrases trigger immediate advice to call 108 / 112 or visit emergency care.

## Privacy, Access Isolation & Security
- **Strict Patient Isolation:** Every document, span, observation, medication, care task, and bill line item is scoped to `patient_id` and checked server-side via `authorize_patient_access()` against `X-Profile-ID` and `ConsentGrant`. Cross-profile access without active consent returns `403 Forbidden`.
- **Prompt-Injection Quarantine:** `detect_prompt_injection()` screens uploaded documents and queries for override patterns; flagged documents are quarantined and cannot trigger actions or bypass profile checks.
- **Zero-PHI Audit Logs:** `record_audit_event()` applies `redact_phi_for_log()` (stripping phone numbers, emails, Aadhaar, PAN, UPI, OTP codes) before persisting `AuditEvent`.
- **Upload Validation:** `validate_upload_bytes()` checks file extension, MIME type, magic bytes (`%PDF-`, JPEG, PNG), filename sanitization, and `MAX_UPLOAD_SIZE_MB` (50 MB default).
- **Synthetic Data Only:** All bundled fixtures and demo profiles (`DEMO-001`, `DEMO-002`, `CAREGIVER-001`) are strictly synthetic.
