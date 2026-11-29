import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import {
  analyzeMedicalQueryOutcome,
  buildDynamicFollowUps,
  getDocumentHealthSummary,
} from "@/lib/medicalQa";
import { DocumentDetail, DocumentItem, ObservationItem, getFriendlyProfileLabel } from "@/lib/api";
import { sanitizeForSpeech } from "@/lib/speechFormatter";
import { DocumentSplitPanel } from "@/components/SourceViewerModal";
import { VaultSection } from "@/components/VaultAndTimeline";
import { AssuranceDashboard } from "@/components/AssuranceDashboard";

const sampleDoc: DocumentItem = {
  document_id: "doc-urea-1",
  patient_id: "demo-123",
  title: "Renal & Complete Blood Panel",
  original_filename: "patient_renal_panel.pdf",
  document_type: "lab_report",
  facility: "Chennai Diagnostics",
  document_date: "2026-11-28",
  page_count: 1,
  status: "ready",
  overall_confidence: 0.94,
  injection_detected: false,
  created_at: "2026-11-29T09:00:00+05:30",
};

const sampleDetail: DocumentDetail = {
  document_id: "doc-urea-1",
  patient_id: "demo-123",
  title: "Renal & Complete Blood Panel",
  original_filename: "patient_renal_panel.pdf",
  document_type: "lab_report",
  facility: "Chennai Diagnostics",
  document_date: "2026-11-28",
  status: "ready",
  page_count: 1,
  overall_confidence: 0.94,
  low_confidence_fields: [],
  injection_detected: false,
  injection_flags: [],
  pages: [
    {
      page_number: 1,
      raw_text: "Renal Function Panel\nBlood Urea: 34 mg/dL (Ref: 15 - 40)\nHemoglobin: 13.1 g/dL (Ref: 12.0 - 15.5)",
      ocr_engine: "pymupdf",
      confidence: 0.96,
      preview_url: "",
    },
  ],
  observations: [
    {
      id: "obs-hb-1",
      document_id: "doc-urea-1",
      page_number: 1,
      metric_name: "Hemoglobin",
      canonical_metric: "hemoglobin",
      value_numeric: 13.1,
      value_text: "13.1",
      unit: "g/dL",
      reference_range: "12.0 - 15.5",
      status_flag: "normal",
      observed_date: "2026-11-28",
      confidence: 0.96,
      needs_review: false,
      source_snippet: "Hemoglobin: 13.1 g/dL (Ref: 12.0 - 15.5)",
    },
  ],
  medications: [],
  tasks: [],
};

describe("Medical Q&A Evidence Resolution & Lab Failure Prevention", () => {
  it("surfaces raw OCR Blood Urea match honestly when SQL extraction missed it without inventing values", () => {
    const out = analyzeMedicalQueryOutcome({
      question: "What is my blood urea level?",
      queryResponse: {
        answer: "I could not verify that in the uploaded records for this profile.",
        spoken_summary: "Not verified.",
        language: "en",
        intent: "record_qa",
        grounded: false,
        citations: [],
        comparisons: [],
        unresolved_uncertainties: ["unclear_query"],
        emergency_escalation: false,
        safety_notice: "Informational only.",
      },
      documents: [sampleDoc],
      observations: sampleDetail.observations || [],
      comparisons: [],
      medications: [],
      docDetailsById: { "doc-urea-1": sampleDetail },
      language: "en",
    });

    expect(out.outcomeKind).toBe("raw_ocr_measurement");
    expect(out.structuredMeasurement?.valueText).toBe("34");
    expect(out.structuredMeasurement?.unit).toBe("mg/dL");
    expect(out.structuredMeasurement?.referenceRange).toBe("15 - 40");
    expect(out.structuredMeasurement?.pageNumber).toBe(1);
    expect(out.structuredMeasurement?.verificationLabel).toMatch(/Unverified OCR Text Match/i);
  });

  it("resolves verified structured observation directly with full provenance", () => {
    const ureaObs: ObservationItem = {
      id: "obs-urea-1",
      document_id: "doc-urea-1",
      page_number: 1,
      metric_name: "Blood Urea",
      canonical_metric: "blood_urea",
      value_numeric: 34,
      value_text: "34",
      unit: "mg/dL",
      reference_range: "15 - 40",
      status_flag: "normal",
      observed_date: "2026-11-28",
      confidence: 0.95,
      needs_review: false,
      verified: true,
      source_snippet: "Blood Urea: 34 mg/dL (Ref: 15 - 40)",
    };

    const out = analyzeMedicalQueryOutcome({
      question: "What is my blood urea level?",
      queryResponse: {
        answer: "I could not verify that.",
        spoken_summary: "I could not verify that.",
        language: "en",
        intent: "record_qa",
        grounded: false,
        citations: [],
        comparisons: [],
        unresolved_uncertainties: [],
        emergency_escalation: false,
        safety_notice: "Informational only.",
      },
      documents: [sampleDoc],
      observations: [ureaObs],
      comparisons: [],
      medications: [],
      docDetailsById: {},
      language: "en",
    });

    expect(out.outcomeKind).toBe("verified_measurement");
    expect(out.structuredMeasurement?.valueText).toBe("34");
    expect(out.structuredMeasurement?.verified).toBe(true);
    expect(out.structuredMeasurement?.documentTitle).toBe("Renal & Complete Blood Panel");
  });

  it("differentiates genuinely absent lab metric from processing failure and lists actual metrics", () => {
    const detailNoUrea: DocumentDetail = {
      ...sampleDetail,
      pages: [
        {
          page_number: 1,
          raw_text: "Hemoglobin: 13.1 g/dL (Ref: 12.0 - 15.5)",
          ocr_engine: "pymupdf",
          confidence: 0.96,
          preview_url: "",
        },
      ],
    };

    const out = analyzeMedicalQueryOutcome({
      question: "What is my blood urea level?",
      queryResponse: {
        answer: "I could not verify that.",
        spoken_summary: "I could not verify that.",
        language: "en",
        intent: "record_qa",
        grounded: false,
        citations: [],
        comparisons: [],
        unresolved_uncertainties: [],
        emergency_escalation: false,
        safety_notice: "Informational only.",
      },
      documents: [sampleDoc],
      observations: detailNoUrea.observations || [],
      comparisons: [],
      medications: [],
      docDetailsById: { "doc-urea-1": detailNoUrea },
      language: "en",
    });

    expect(out.outcomeKind).toBe("absent_from_records");
    expect(out.statusExplanation).toMatch(/Hemoglobin/i);
    expect(out.followUpSuggestions[0].prompt).toContain("Hemoglobin");
  });

  it("flags incomplete document processing cleanly instead of unclear_query", () => {
    const failedDoc: DocumentItem = {
      ...sampleDoc,
      status: "failed",
      overall_confidence: 0.15,
      error_message: "OCR timed out",
    };

    const out = analyzeMedicalQueryOutcome({
      question: "What is my blood urea level?",
      queryResponse: {
        answer: "unclear_query",
        spoken_summary: "",
        language: "en",
        intent: "record_qa",
        grounded: false,
        citations: [],
        comparisons: [],
        unresolved_uncertainties: [],
        emergency_escalation: false,
        safety_notice: "Informational only.",
      },
      documents: [failedDoc],
      observations: [],
      comparisons: [],
      medications: [],
      docDetailsById: {},
      language: "en",
    });

    expect(out.outcomeKind).toBe("processing_incomplete");
  });

  it("strips machine timestamps, HTTP error codes, and uncovers friendly profile names", () => {
    const sanitized = sanitizeForSpeech(
      "Timestamp 2026-11-29T09:13:58.376786+00:00 HTTP 500 unclear_query HbA1c 6.9%",
      "en"
    );
    expect(sanitized).not.toContain("376786");
    expect(sanitized).not.toContain("HTTP 500");
    expect(sanitized).not.toContain("unclear_query");
    expect(sanitized).toContain("6.9 percent");

    expect(
      getFriendlyProfileLabel({
        id: "demo-9876543210fedcba",
        display_name: "Demo Patient · Synthetic",
        preferred_language: "ta",
        is_synthetic: true,
        voice_consent_granted: false,
        allergies: [],
        conditions: [],
      })
    ).toBe("Demo Patient (Synthetic Demo)");
  });

  it("classifies demo vs uploaded documents accurately and avoids pushing demo fixtures over user uploads", () => {
    const uploadHealth = getDocumentHealthSummary(sampleDoc, sampleDetail);
    expect(uploadHealth.origin).toBe("user_upload");
    expect(uploadHealth.searchReady).toBe(true);
    expect(uploadHealth.extractedCount).toBe(1);

    render(
      <VaultSection
        documents={[sampleDoc]}
        docDetailsById={{ "doc-urea-1": sampleDetail }}
        uploading={false}
        uploadProgress={0}
        onUploadFile={vi.fn().mockResolvedValue(undefined)}
        onLoadSyntheticDemo={vi.fn().mockResolvedValue(undefined)}
        onViewDocument={vi.fn()}
        onDeleteDocument={vi.fn().mockResolvedValue(undefined)}
      />
    );

    expect(screen.getByText("Uploaded Record")).toBeInTheDocument();
    expect(screen.getByText("Search Ready")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Load Synthetic Demo Pack/i })).not.toBeInTheDocument();

    const chips = buildDynamicFollowUps([sampleDoc], sampleDetail.observations || [], [], []);
    expect(chips.length).toBeGreaterThan(0);
  });
});

describe("DocumentSplitPanel & AssuranceDashboard workflows", () => {
  it("highlights source region when observation clicked and submits verification PATCH cleanly", async () => {
    const onVerify = vi.fn().mockResolvedValue({
      persisted: true,
      message: "Observation verified and saved to backend records.",
    });

    render(
      <DocumentSplitPanel
        detail={sampleDetail}
        profileId="demo-123"
        onVerifyObservation={onVerify}
        onAskAboutDocument={vi.fn()}
      />
    );

    fireEvent.click(screen.getByText("Hemoglobin"));
    expect(screen.getByTestId("source-highlight-banner")).toHaveTextContent(
      "Hemoglobin: 13.1 g/dL"
    );

    fireEvent.click(screen.getByRole("button", { name: /Edit \/ Verify/i }));
    fireEvent.click(screen.getByRole("button", { name: /Save Verified Field/i }));

    await waitFor(() => {
      expect(onVerify).toHaveBeenCalledWith(
        "obs-hb-1",
        expect.objectContaining({ value_text: "13.1", verified: true })
      );
    });
  });

  it("renders verified assurance metrics and documented blockers without fake claims", () => {
    render(
      <AssuranceDashboard
        initialBundle={{
          report_source: "verified_bundled_snapshot",
          report: {
            schema_version: 1,
            timestamp: "2026-11-29T09:13:58.376786+00:00",
            target: "docker",
            origin: "localhost:13000",
            profile: "full",
            application_version: "0.2.0",
            reproduce: "python -m assurance run",
            counts: { PASS: 23, FAIL: 0, BLOCKED: 1, SKIPPED: 1, "NOT TESTED": 3 },
            performance: { "GET /health": { n: 1, median_ms: 49.4 } },
            results: [
              {
                id: "ocr_png",
                suite: "documents",
                status: "PASS",
                duration_ms: 518.9,
                detail: "OCR extracted 12.8 from page 1",
              },
              {
                id: "oversized",
                suite: "documents",
                status: "BLOCKED",
                duration_ms: 14.0,
                detail: "Connection closed while uploading",
              },
            ],
          },
          provider: {
            scope: "synthetic adapter audition; human listening remains separate",
            cases: [
              {
                language: "ta-IN",
                model: "bulbul:v4-flash",
                speaker: "gokul_ta_narration",
                total_ms: 1611.3,
                status: "PASS",
                duration_s: 4.78,
                bytes: 76486,
                sample: "audition-ta-IN.mp3",
              },
            ],
          },
        }}
      />
    );

    expect(screen.getByText("MEDRAS Release Assurance Dashboard")).toBeInTheDocument();
    expect(screen.getByText("ocr_png")).toBeInTheDocument();
    expect(screen.getAllByText("oversized").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/gokul_ta_narration/)).toBeInTheDocument();
    expect(screen.getByText("GET /health")).toBeInTheDocument();
  });
});
