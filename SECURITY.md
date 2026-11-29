# Security, privacy, and medical safety

MEDRAS AI is an experimental hackathon prototype. It is not approved or validated for clinical use. No claim of compliance with Indian privacy, health-data, medical-device, or other regulatory requirements is made.

## Data handling

- Use synthetic demonstration data only. Do not upload real patient records, even after removing names.
- Local Compose storage persists the database, uploads, and indexes in a named volume. Encryption at rest and encrypted backups are not independently verified.
- Do not expose the development services publicly. A focused code review is not a penetration test or production security certification.
- Provider keys belong only in an untracked local `.env` or an authorized secret manager. Never place secrets in frontend variables, source control, logs, screenshots, issue reports, or test fixtures.
- Cloud speech/model/calendar providers may process information under their own terms. Do not send sensitive records to them without reviewing consent, region, retention, cost, and access controls.
- Do not log raw medical text, recordings, access tokens, or identifiable patient information.

## Recent security review

On 2026-11-29, a read-only review found that dynamically created synthetic demo sessions bypassed consent checks for sibling profiles. The bypass was removed from `backend/app/core/security.py`. Backend regression tests and the black-box Assurance check now verify that sibling-profile reads of documents, observations, graph, passport, tasks, and retrieval are denied without authorization.

The reported finding was MEDIUM severity with 9/10 confidence. The focused review reported no other actionable code findings in its examined scope. This does not substitute for penetration testing, a privacy impact assessment, clinical safety review, or deployment review. No complete Git-history scan is possible because there is no commit history yet.

## Medical safety

The app must not make independent diagnoses, prescribe medication, alter treatment, or claim to dispatch emergency help. Answers require verifiable citations to the source record. Missing or conflicting evidence must be stated plainly and referred to a qualified professional. Critical dates, medication details, and actions require user review and confirmation. A teach-back mismatch is a prompt for clarification, not a clinical judgment.

For urgent symptoms or emergencies, contact local emergency services or a qualified clinician directly; do not rely on this prototype.

## Release controls

- The complete live voice-first journey has not been verified by a human.
- Google Calendar OAuth is not configured; only local confirmed tasks and ICS export are verified.
- Public publication is held pending resolution of the PyMuPDF dual license and documented permission for adapted internal Riven code. See `docs/THIRD_PARTY_DEPENDENCIES.md`.
- Do not commit the owner's `.env`, private recordings, patient data, local databases, model weights, or the parent workspace/source projects.

If a credential is accidentally exposed, revoke and rotate it; deleting it from the working tree does not remove it from Git history.
