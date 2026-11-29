"use client";

import React, { useState } from "react";
import {
  AlertCircle,
  CalendarCheck,
  CheckCircle2,
  Clock,
  CloudOff,
  Download,
  ExternalLink,
  Mic,
  Plus,
  RefreshCw,
  XCircle,
} from "lucide-react";
import { CareTask, TeachBackResult, apiFetchBlob, formatClinicalDate } from "@/lib/api";

interface CalendarSectionProps {
  tasks: CareTask[];
  profileId: string;
  googleConfigured: boolean;
  googleStatusText?: string;
  offlineQueuedIds?: string[];
  onConfirmTask: (
    taskId: string,
    confirmed: boolean,
    syncGoogle: boolean,
    scheduledAt?: string,
    allDay?: boolean
  ) => Promise<void>;
  onCreateTask: (title: string, scheduledAt: string, allDay: boolean) => Promise<void>;
  onViewDocument: (docId: string, page?: number, snippet?: string) => void;
}

function getTaskBadges(
  t: CareTask,
  isOfflineQueued: boolean
): Array<{ label: string; tone: string }> {
  const badges: Array<{ label: string; tone: string }> = [];

  if (isOfflineQueued) {
    badges.push({ label: "Pending synchronization (Offline Queue)", tone: "bg-powderBlue text-[#17191F]" });
    return badges;
  }

  if (t.status === "proposed") {
    badges.push({ label: "Draft", tone: "bg-sunYellow text-[#17191F]" });
  } else if (t.status === "confirmed") {
    badges.push({ label: "Confirmed", tone: "bg-mint text-[#087F78]" });
    badges.push({ label: "Scheduled locally", tone: "bg-mint text-[#087F78]" });
  } else if (t.status === "pending_sync") {
    badges.push({ label: "Confirmed", tone: "bg-mint text-[#087F78]" });
    badges.push({ label: "Pending synchronization", tone: "bg-powderBlue text-[#17191F]" });
  } else if (t.status === "synced") {
    badges.push({ label: "Confirmed", tone: "bg-mint text-[#087F78]" });
    badges.push({ label: "Successfully synchronized", tone: "bg-mint text-[#087F78]" });
  } else if (t.status === "failed") {
    badges.push({ label: "Synchronization failed", tone: "bg-red-100 text-red-900" });
  } else if (t.status === "cancelled") {
    badges.push({ label: "Cancelled", tone: "bg-ivory text-inkMuted" });
  } else {
    badges.push({ label: t.status, tone: "bg-ivory text-ink" });
  }

  if (
    t.status !== "proposed" &&
    t.status !== "cancelled" &&
    (t.google_sync_status === "unavailable" || t.google_sync_status === "failed")
  ) {
    badges.push({
      label:
        t.google_sync_status === "unavailable"
          ? "Google Sync Unavailable (Key Not Set)"
          : "Synchronization failed",
      tone: "bg-peach text-[#17191F]",
    });
  }

  return badges;
}

export function CalendarSection({
  tasks,
  profileId,
  googleConfigured,
  googleStatusText,
  offlineQueuedIds = [],
  onConfirmTask,
  onCreateTask,
  onViewDocument,
}: CalendarSectionProps) {
  const [syncGoogle, setSyncGoogle] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newDate, setNewDate] = useState("2026-12-08T10:30:00+05:30");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [overrideDates, setOverrideDates] = useState<Record<string, string>>({});
  const [overrideAllDay, setOverrideAllDay] = useState<Record<string, boolean>>({});
  const [downloadingId, setDownloadingId] = useState<string | null>(null);

  const handleConfirm = async (t: CareTask, confirmed: boolean) => {
    setStatusMsg(null);
    setErrorMsg(null);
    try {
      await onConfirmTask(
        t.id,
        confirmed,
        syncGoogle,
        overrideDates[t.id] || undefined,
        overrideAllDay[t.id]
      );
      setStatusMsg(
        confirmed
          ? `Confirmed "${t.title}" in your local MEDRAS calendar.`
          : `Cancelled "${t.title}" — no calendar reminder added.`
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Calendar action failed");
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    setErrorMsg(null);
    try {
      await onCreateTask(newTitle.trim(), newDate, false);
      setNewTitle("");
      setStatusMsg("Added draft follow-up task. Review and confirm below before saving.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not propose task");
    }
  };

  const handleDownloadIcs = async (taskId: string) => {
    setDownloadingId(taskId);
    setErrorMsg(null);
    try {
      const blob = await apiFetchBlob(`/care-tasks/${taskId}/ics`, profileId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `medras-${taskId}.ics`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not download .ics file");
    } finally {
      setDownloadingId(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="medras-card bg-surface p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="inline-flex rounded-full bg-powderBlue px-3 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-[#17191F]">
              Confirmed Schedule
            </span>
            <h2 className="mt-2 text-2xl font-bold tracking-tight">Care Calendar</h2>
            <p className="mt-1 text-xs text-inkMuted">
              Every appointment waits for your confirmation before saving locally or exporting an .ics
              invite. Repeated confirmations never duplicate events.
            </p>
          </div>
          <label className="inline-flex items-center gap-2 rounded-full border border-ink/15 bg-ivory px-3.5 py-2 text-xs font-semibold">
            <input
              type="checkbox"
              checked={syncGoogle}
              onChange={(e) => setSyncGoogle(e.target.checked)}
              className="accent-electric"
            />
            Attempt Google Calendar Sync
            <span
              className={`pastel-surface rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                googleConfigured ? "bg-mint text-[#087F78]" : "bg-sunYellow text-[#17191F]"
              }`}
            >
              {googleConfigured ? "OAuth Configured" : "Key Not Set"}
            </span>
          </label>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-control bg-ivory/80 px-4 py-3 text-xs text-inkMuted">
          <div className="flex items-center gap-2">
            {googleConfigured ? (
              <ExternalLink className="h-4 w-4 text-teal" />
            ) : (
              <CloudOff className="h-4 w-4 text-amber-700" />
            )}
            <span>
              <strong className="text-ink">Calendar Delivery:</strong>{" "}
              {googleConfigured
                ? `Google Calendar ready (${googleStatusText || "OAuth active"}) — privacy generic titles enabled.`
                : "Local browser/server calendar & RFC 5545 .ics export active (Google OAuth keys not set)."}
            </span>
          </div>
        </div>

        {statusMsg && (
          <div className="mt-3 rounded-control bg-mint/70 px-4 py-2.5 text-xs font-semibold text-[#17191F]">
            {statusMsg}
          </div>
        )}
        {errorMsg && (
          <div className="mt-3 rounded-control bg-red-50 px-4 py-2.5 text-xs font-semibold text-red-900">
            {errorMsg}
          </div>
        )}
      </div>

      {/* Propose Manual Task */}
      <form onSubmit={(e) => void handleCreate(e)} className="medras-card flex flex-wrap items-end gap-3 bg-surface p-5">
        <div className="min-w-[200px] flex-1">
          <label htmlFor="new-task-title" className="block text-xs font-semibold text-inkMuted">
            Propose Follow-up Reminder
          </label>
          <input
            id="new-task-title"
            type="text"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder="e.g., Cardiology Follow-up Visit"
            className="mt-1.5 w-full rounded-control border border-ink/15 bg-ivory px-3.5 py-2 text-sm text-ink"
          />
        </div>
        <div>
          <label htmlFor="new-task-date" className="block text-xs font-semibold text-inkMuted">
            Date / Time (IST)
          </label>
          <input
            id="new-task-date"
            type="text"
            value={newDate}
            onChange={(e) => setNewDate(e.target.value)}
            className="mt-1.5 w-56 rounded-control border border-ink/15 bg-ivory px-3.5 py-2 font-mono text-xs text-ink"
          />
        </div>
        <button
          type="submit"
          className="medras-btn-primary inline-flex items-center gap-1.5 px-5 py-2.5 text-xs font-semibold"
        >
          <Plus className="h-4 w-4" /> Propose Draft
        </button>
      </form>

      {tasks.length === 0 ? (
        <div className="medras-card bg-surface p-8 text-center text-sm text-inkMuted">
          No upcoming care tasks yet. Upload a clinic letter or ask MEDRAS about your next appointment.
        </div>
      ) : (
        <div className="space-y-3">
          {tasks.map((t) => {
            const isQueued = offlineQueuedIds.includes(t.id);
            const badges = getTaskBadges(t, isQueued);
            return (
              <div key={t.id} className="medras-card bg-surface p-5">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="min-w-[240px] flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      {badges.map((b, i) => (
                        <span
                          key={i}
                          className={`pastel-surface rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${b.tone}`}
                        >
                          {b.label}
                        </span>
                      ))}
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-ink">
                        <Clock className="h-3.5 w-3.5 text-electric" />
                        {formatClinicalDate(t.scheduled_at)}
                      </span>
                      {t.all_day && (
                        <span className="pastel-surface rounded-full bg-lilac px-2 py-0.5 text-[10px] font-semibold">
                          All-Day
                        </span>
                      )}
                    </div>
                    <h3 className="mt-2 text-base font-bold">{t.title}</h3>
                    {t.ambiguity_prompt && t.status === "proposed" && (
                      <p className="mt-1 text-xs font-medium text-amber-800">
                        <AlertCircle className="mr-1 inline h-3.5 w-3.5" />
                        {t.ambiguity_prompt}
                      </p>
                    )}
                    <p className="mt-1 text-xs text-inkMuted">
                      Calendar Privacy Label: &ldquo;{t.generic_title}&rdquo;
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {t.document_id && (
                      <button
                        type="button"
                        onClick={() => onViewDocument(t.document_id!, t.page_number, t.source_snippet)}
                        className="medras-btn bg-ivory px-3 py-1.5 text-xs font-semibold text-electric"
                      >
                        Source p.{t.page_number}
                      </button>
                    )}

                    {t.status === "proposed" && !isQueued && (
                      <div className="flex flex-wrap items-center gap-2">
                        {t.date_ambiguous && (
                          <div className="flex flex-wrap items-center gap-1.5">
                            <input
                              type="text"
                              aria-label={`Specify date or time for ${t.title}`}
                              value={overrideDates[t.id] ?? t.scheduled_at ?? ""}
                              onChange={(e) => {
                                const val = e.target.value;
                                setOverrideDates((prev) => ({ ...prev, [t.id]: val }));
                                setOverrideAllDay((prev) => ({
                                  ...prev,
                                  [t.id]: !val.includes("T"),
                                }));
                              }}
                              placeholder="YYYY-MM-DDTHH:MM:00+05:30"
                              className="rounded-control border border-ink/15 bg-ivory px-2.5 py-1.5 font-mono text-xs"
                            />
                            {t.scheduled_at && !t.scheduled_at.includes("T") && (
                              <button
                                type="button"
                                onClick={() => {
                                  const withTime = `${t.scheduled_at}T10:00:00+05:30`;
                                  setOverrideDates((prev) => ({ ...prev, [t.id]: withTime }));
                                  setOverrideAllDay((prev) => ({ ...prev, [t.id]: false }));
                                }}
                                className="medras-btn pastel-surface bg-lilac px-3 py-1.5 text-[11px] font-bold"
                              >
                                Set 10:00 AM IST
                              </button>
                            )}
                          </div>
                        )}
                        <button
                          type="button"
                          onClick={() => void handleConfirm(t, true)}
                          className="medras-btn-primary inline-flex items-center gap-1.5 px-4 py-1.5 text-xs font-semibold"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" /> Confirm Local Save
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleConfirm(t, false)}
                          className="medras-btn bg-ivory px-3 py-1.5 text-xs font-semibold text-inkMuted"
                        >
                          <XCircle className="mr-1 inline h-3.5 w-3.5" /> Cancel
                        </button>
                      </div>
                    )}

                    {(t.status === "confirmed" || t.status === "synced") && (
                      <>
                        <button
                          type="button"
                          disabled={downloadingId === t.id}
                          onClick={() => void handleDownloadIcs(t.id)}
                          className="medras-btn pastel-surface inline-flex items-center gap-1.5 bg-lilac px-4 py-1.5 text-xs font-semibold"
                        >
                          <Download className="h-3.5 w-3.5 text-electric" />
                          {downloadingId === t.id ? "Exporting…" : "Download .ICS"}
                        </button>
                        {syncGoogle && t.google_sync_status !== "synced" && (
                          <button
                            type="button"
                            onClick={() => void handleConfirm(t, true)}
                            className="medras-btn inline-flex items-center gap-1 bg-ivory px-3 py-1.5 text-xs font-semibold text-ink"
                          >
                            <RefreshCw className="h-3 w-3" /> Retry Sync
                          </button>
                        )}
                      </>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

interface TeachBackSectionProps {
  medications: Array<{
    id: string;
    medication_name: string;
    strength?: string | null;
    dosage_instruction: string;
    conflict_with_id?: string | null;
  }>;
  language: string;
  onRunTeachBack: (
    transcript: string,
    medName: string,
    instructionId: string | undefined,
    instructionConfirmed: boolean,
    transcriptConfirmed: boolean
  ) => Promise<TeachBackResult>;
  onStartVoiceCapture: (onResult: (text: string) => void) => void;
  onSpeakText: (text: string, lang: string, preformatted?: boolean) => void;
  onViewDocument: (docId: string, page?: number, snippet?: string) => void;
}

export function TeachBackSection({
  medications,
  language,
  onRunTeachBack,
  onStartVoiceCapture,
  onSpeakText,
  onViewDocument,
}: TeachBackSectionProps) {
  const [selectedInstructionId, setSelectedInstructionId] = useState<string>(
    medications[0]?.id || ""
  );
  const [medName, setMedName] = useState(medications[0]?.medication_name || "Medicine A");
  const [transcript, setTranscript] = useState("");
  const [result, setResult] = useState<TeachBackResult | null>(null);
  const [history, setHistory] = useState<TeachBackResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [instructionAndTranscriptConfirmed, setInstructionAndTranscriptConfirmed] =
    useState(false);

  const matchedMed = medications.find((m) => m.id === selectedInstructionId) || medications[0];
  const effectiveInstructionId = matchedMed?.id || "";
  const effectiveMedName = matchedMed?.medication_name || medName;

  const submitTeachBack = async (textToVerify: string) => {
    if (!textToVerify.trim()) return;
    if (!instructionAndTranscriptConfirmed) {
      setErrorMsg("Confirm that the displayed source instruction and transcript are accurate first.");
      return;
    }
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await onRunTeachBack(
        textToVerify.trim(),
        effectiveMedName,
        effectiveInstructionId || undefined,
        true,
        true
      );
      setResult(res);
      setHistory((prev) => [res, ...prev].slice(0, 6));
      onSpeakText(res.speakable_explanation || res.explanation, language, true);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Teach-back check failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="medras-card bg-surface p-6">
        <span className="inline-flex rounded-full bg-mint px-3 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-[#087F78]">
          Medicine Safety Companion
        </span>
        <h2 className="mt-2 text-2xl font-bold tracking-tight">Spoken Teach-Back Verification</h2>
        <p className="mt-1 text-xs text-inkMuted">
          Repeat in Tamil, Tanglish, or English how a documented medicine should be taken. MEDRAS
          checks timing or dose mismatches against your prescription and highlights items for clinician review.
        </p>

        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="teachback-med-select" className="block text-xs font-semibold text-inkMuted">
              Documented Medication
            </label>
            <select
              id="teachback-med-select"
              value={effectiveInstructionId || effectiveMedName}
              onChange={(e) => {
                setInstructionAndTranscriptConfirmed(false);
                const chosen = medications.find((m) => m.id === e.target.value);
                if (chosen) {
                  setSelectedInstructionId(chosen.id);
                  setMedName(chosen.medication_name);
                } else {
                  setSelectedInstructionId("");
                  setMedName(e.target.value);
                }
              }}
              className="mt-1.5 w-full rounded-control border border-ink/15 bg-ivory px-3.5 py-2.5 text-sm font-medium text-ink"
            >
              {medications.length > 0 ? (
                medications.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.medication_name} {m.strength || ""} — {m.dosage_instruction.slice(0, 44)}
                  </option>
                ))
              ) : (
                <option value="Medicine A">Medicine A (Upload prescription first)</option>
              )}
            </select>
          </div>

          <div>
            <label htmlFor="teachback-transcript" className="block text-xs font-semibold text-inkMuted">
              Your Spoken Restatement
            </label>
            <div className="mt-1.5 flex gap-2">
              <input
                id="teachback-transcript"
                type="text"
                value={transcript}
                onChange={(e) => {
                  setTranscript(e.target.value);
                  setInstructionAndTranscriptConfirmed(false);
                }}
                placeholder='Speak or type e.g. "I will take one tablet after breakfast once daily"'
                className="flex-1 rounded-control border border-ink/15 bg-ivory px-3.5 py-2 text-sm text-ink"
              />
              <button
                type="button"
                onClick={() =>
                  onStartVoiceCapture((spoken) => {
                    setTranscript(spoken);
                    setInstructionAndTranscriptConfirmed(false);
                  })
                }
                aria-label="Speak teach-back restatement"
                className="medras-btn-primary flex h-10 w-10 shrink-0 items-center justify-center"
              >
                <Mic className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>

        <label className="mt-4 flex items-start gap-2.5 rounded-control border border-ink/10 bg-ivory/80 p-3.5 text-xs">
          <input
            type="checkbox"
            checked={instructionAndTranscriptConfirmed}
            onChange={(event) => setInstructionAndTranscriptConfirmed(event.target.checked)}
            className="mt-0.5 accent-electric"
          />
          <span>
            I checked the displayed source instruction and reviewed the transcript above. I understand
            this is a comprehension check, not proof of adherence or a change to medical advice.
          </span>
        </label>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={loading || !transcript.trim() || !instructionAndTranscriptConfirmed}
            onClick={() => void submitTeachBack(transcript)}
            className="medras-btn-primary inline-flex items-center gap-1.5 px-5 py-2 text-xs font-semibold disabled:opacity-45"
          >
            <CalendarCheck className="h-4 w-4" /> Verify Restatement
          </button>
          <button
            type="button"
            onClick={() => {
              const phrase = "I will take one tablet of Medicine A before breakfast once daily";
              setTranscript(phrase);
              setInstructionAndTranscriptConfirmed(false);
            }}
            className="medras-btn bg-ivory px-3.5 py-1.5 text-[11px] font-semibold"
          >
            Test Mismatch: &ldquo;before breakfast&rdquo;
          </button>
          <button
            type="button"
            onClick={() => {
              const phrase = "I will take one tablet of Medicine A after breakfast once daily";
              setTranscript(phrase);
              setInstructionAndTranscriptConfirmed(false);
            }}
            className="medras-btn bg-ivory px-3.5 py-1.5 text-[11px] font-semibold"
          >
            Test Match: &ldquo;after breakfast&rdquo;
          </button>
        </div>

        {errorMsg && (
          <div className="mt-3 rounded-control bg-red-50 px-3.5 py-2 text-xs font-semibold text-red-900">
            {errorMsg}
          </div>
        )}
      </div>

      {result && (
        <div
          className={`medras-card pastel-surface p-5 ${
            result.status === "matched"
              ? "bg-mint/85"
              : result.status === "mismatch"
                ? "bg-sunYellow/65"
                : "bg-powderBlue/80"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="rounded-full bg-white px-3.5 py-1 text-xs font-bold uppercase text-[#17191F]">
              Teach-Back Status: {result.status}
            </span>
            {result.requires_professional_review && (
              <span className="rounded-full bg-red-100 px-3 py-1 text-xs font-bold text-red-900">
                Clinician / Pharmacist Review Flagged
              </span>
            )}
          </div>
          <p className="mt-3 text-sm font-bold">{result.explanation}</p>
          <div className="mt-3 grid gap-3 sm:grid-cols-2 text-xs">
            <div className="rounded-control bg-white/90 p-3">
              <strong className="uppercase text-inkMuted">Documented Source</strong>
              <p className="mt-1 font-semibold">{result.expected_instruction}</p>
            </div>
            <div className="rounded-control bg-white/90 p-3">
              <strong className="uppercase text-inkMuted">Your Restatement</strong>
              <p className="mt-1 font-semibold">&ldquo;{result.patient_restatement}&rdquo;</p>
            </div>
          </div>
          {result.mismatches.length > 0 && (
            <ul className="mt-3 list-disc pl-5 text-xs font-semibold text-red-950">
              {result.mismatches.map((m, i) => (
                <li key={i}>{m}</li>
              ))}
            </ul>
          )}
          <div className="mt-3 flex flex-wrap gap-2">
            {result.citations.map((c, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => onViewDocument(c.document_id, c.page, c.snippet)}
                className="medras-btn bg-white px-3.5 py-1 text-xs font-semibold text-electric"
              >
                Source: {c.document_title} (p.{c.page})
              </button>
            ))}
          </div>
        </div>
      )}

      {history.length > 1 && (
        <div className="medras-card bg-surface p-5 text-xs">
          <h3 className="font-bold uppercase tracking-wider text-inkMuted">
            Recent Verification Attempts
          </h3>
          <ul className="mt-2.5 space-y-1.5">
            {history.map((h, i) => (
              <li
                key={i}
                className="flex flex-wrap items-center justify-between gap-2 rounded-control bg-ivory/80 px-3.5 py-2"
              >
                <span>
                  <strong className="uppercase">[{h.status}]</strong> &ldquo;{h.patient_restatement}&rdquo;
                </span>
                <span className="font-mono text-[11px] text-inkMuted">
                  {h.requires_professional_review ? "Review Flagged" : "Matched"}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
