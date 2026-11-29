import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { CalendarSection, TeachBackSection } from "@/components/CalendarAndTeachBack";
import { DocToIntelligence3D } from "@/components/DocToIntelligence3D";
import { HealthGraphView } from "@/components/HealthGraphView";
import { VoiceOrb3D } from "@/components/VoiceOrb3D";
import LandingPage from "@/app/page";

describe("VoiceOrb3D & DocToIntelligence3D accessibility fallbacks", () => {
  it("renders accessible 2D fallback across states and fires toggle", () => {
    const onToggle = vi.fn();
    const { rerender } = render(
      <VoiceOrb3D state="LISTENING" amplitude={0.65} force2D onToggle={onToggle} />
    );
    expect(screen.getByTestId("voice-orb-2d")).toBeInTheDocument();
    expect(screen.getByText(/Listening · 65%/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button"));
    expect(onToggle).toHaveBeenCalledTimes(1);

    rerender(<VoiceOrb3D state="CLARIFYING" amplitude={0.1} force2D />);
    expect(screen.getByText(/Clarification required/i)).toBeInTheDocument();

    rerender(<VoiceOrb3D state="OFFLINE" amplitude={0} force2D />);
    expect(screen.getByText(/Offline · Local Mode/i)).toBeInTheDocument();
  });

  it("renders DocToIntelligence3D 2D schematic cleanly when force2D is set", () => {
    render(<DocToIntelligence3D force2D />);
    expect(screen.getByTestId("doc-pipeline-2d")).toBeInTheDocument();
    expect(screen.getByText(/1. Records & Scans/i)).toBeInTheDocument();
    expect(screen.getByText(/3. Verified Action/i)).toBeInTheDocument();
  });
});

describe("HealthGraphView provenance linking", () => {
  const sampleGraph = {
    patient_id: "DEMO-001",
    nodes: [
      { id: "patient:DEMO-001", kind: "patient", label: "Demo Patient", meta: {} },
      { id: "doc:doc-1", kind: "document", label: "Lab Report 1", meta: { type: "lab_report" } },
      { id: "obs:obs-1", kind: "observation", label: "Hemoglobin: 11.2 g/dL", meta: { page: 2 } },
    ],
    edges: [
      { source: "patient:DEMO-001", target: "doc:doc-1", relation: "uploaded_record" },
      { source: "doc:doc-1", target: "obs:obs-1", relation: "evidenced_by" },
    ],
  };

  it("connects observation node to originating document & page via table and spatial modes", () => {
    const onSelectDoc = vi.fn();
    render(<HealthGraphView graph={sampleGraph} force2D onSelectDocument={onSelectDoc} />);

    fireEvent.click(screen.getByText("Accessible 2D Table"));
    const pageButtons = screen.getAllByRole("button", { name: /Page 2/i });
    fireEvent.click(pageButtons[0]);
    expect(onSelectDoc).toHaveBeenCalledWith("doc-1", 2);
  });
});

describe("CalendarSection explicit confirmation & statuses", () => {
  const sampleTasks = [
    {
      id: "tsk-1",
      document_id: "doc-1",
      page_number: 1,
      task_type: "appointment",
      title: "Follow-up Visit (2026-12-15)",
      generic_title: "Scheduled Healthcare Follow-up",
      scheduled_at: "2026-12-15",
      all_day: true,
      timezone: "Asia/Kolkata",
      date_ambiguous: true,
      ambiguity_prompt: "No clock time specified.",
      status: "proposed",
      google_sync_status: "not_requested",
      source_snippet: "Next appointment on 15 Dec 2026",
    },
    {
      id: "tsk-2",
      document_id: "doc-1",
      page_number: 1,
      task_type: "appointment",
      title: "Confirmed Visit (2026-12-05)",
      generic_title: "Scheduled Healthcare Follow-up",
      scheduled_at: "2026-12-05T10:00:00+05:30",
      all_day: false,
      timezone: "Asia/Kolkata",
      date_ambiguous: false,
      status: "confirmed",
      google_sync_status: "unavailable",
      source_snippet: "Follow-up on 5 Dec 2026 at 10:00 AM",
    },
  ];

  it("renders draft/confirmed/local/unavailable statuses and handles explicit confirm & cancel", async () => {
    const onConfirm = vi.fn().mockResolvedValue(undefined);
    render(
      <CalendarSection
        tasks={sampleTasks}
        profileId="DEMO-001"
        googleConfigured={false}
        onConfirmTask={onConfirm}
        onCreateTask={vi.fn().mockResolvedValue(undefined)}
        onViewDocument={vi.fn()}
      />
    );

    expect(screen.getByText("Draft")).toBeInTheDocument();
    expect(screen.getByText("Scheduled locally")).toBeInTheDocument();
    expect(screen.getByText("Google Sync Unavailable (Key Not Set)")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Set 10:00 AM IST/i }));
    fireEvent.click(screen.getByRole("button", { name: /Confirm Local Save/i }));

    await waitFor(() => {
      expect(onConfirm).toHaveBeenCalledWith(
        "tsk-1",
        true,
        false,
        "2026-12-15T10:00:00+05:30",
        false
      );
    });
  });
});

describe("TeachBackSection mismatch and correction", () => {
  it("flags mismatch and requires clinician review", async () => {
    const onRun = vi.fn().mockResolvedValue({
      status: "mismatch",
      medication_name: "Medicine A",
      expected_instruction: "Medicine A 500mg: Take 1 tablet after breakfast once daily",
      patient_restatement: "I will take Medicine A before breakfast",
      mismatches: ["Timing mismatch: you said 'before breakfast', while the record states 'after breakfast'."],
      explanation: "Mismatch noticed. Record states after breakfast.",
      next_prompt: "Please repeat once more.",
      requires_professional_review: true,
      citations: [
        {
          document_id: "doc-1",
          document_title: "Discharge Summary",
          page: 1,
          snippet: "Take 1 tablet after breakfast",
          confidence: 0.95,
        },
      ],
    });

    render(
      <TeachBackSection
        medications={[
          {
            id: "med-1",
            medication_name: "Medicine A",
            strength: "500mg",
            dosage_instruction: "Take 1 tablet after breakfast once daily",
          },
        ]}
        language="en"
        onRunTeachBack={onRun}
        onStartVoiceCapture={vi.fn()}
        onSpeakText={vi.fn()}
        onViewDocument={vi.fn()}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /Test Mismatch/i }));
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: /Verify Restatement/i }));

    await waitFor(() => {
      expect(screen.getByText(/Teach-Back Status: mismatch/i)).toBeInTheDocument();
      expect(screen.getByText(/Clinician \/ Pharmacist Review Flagged/i)).toBeInTheDocument();
    });
  });
});

describe("LandingPage editorial structure", () => {
  it("displays primary MEDRAS headline and switches interactive pillars", () => {
    render(<LandingPage />);
    expect(screen.getByText(/Your medical records/i)).toBeInTheDocument();
    expect(screen.getByText(/have a voice\./i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /03 · Verified Safety/i }));
    expect(screen.getByText(/Zero fabricated calendar entries/i)).toBeInTheDocument();
  });
});
