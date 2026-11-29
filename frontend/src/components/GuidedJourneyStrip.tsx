"use client";

import React, { useState } from "react";
import { CheckCircle2, ChevronDown, ChevronUp, Circle, Sparkles } from "lucide-react";
import { JourneyMilestones } from "@/lib/journeyProgress";

interface GuidedJourneyStripProps {
  milestones: JourneyMilestones;
  defaultOpen?: boolean;
  onActionPrompt: (prompt: string) => void;
  onJumpTab: (tab: "vault" | "timeline" | "calendar" | "teachback") => void;
}

export function GuidedJourneyStrip({
  milestones,
  defaultOpen = false,
  onActionPrompt,
  onJumpTab,
}: GuidedJourneyStripProps) {
  const [open, setOpen] = useState(defaultOpen);

  const steps = [
    {
      done: milestones.tamilSelected,
      label: "1. Select Tamil via speech",
      cta: "Say 'Tamil-la pesunga'",
      action: () => onActionPrompt("Tamil-la pesunga"),
    },
    {
      done: milestones.docUploaded,
      label: "2–3. Upload & OCR-index synthetic reports",
      cta: "Open Vault",
      action: () => onJumpTab("vault"),
    },
    {
      done: milestones.bloodQueryAsked,
      label: "4–6. Ask Tanglish lab question & inspect citations",
      cta: "Ask Blood Report",
      action: () => onActionPrompt("Ennoda latest blood report-la enna change irukku?"),
    },
    {
      done: milestones.sourceOpened,
      label: "7. Open original source document page",
      cta: "Show Original",
      action: () => onActionPrompt("Show original report"),
    },
    {
      done: milestones.comparisonViewed,
      label: "8–9. Compare historical compatible lab values",
      cta: "View Labs",
      action: () => onJumpTab("timeline"),
    },
    {
      done: milestones.followupProposed,
      label: "10–11. Ask follow-up & verify read-back date",
      cta: "Ask Follow-Up",
      action: () => onActionPrompt("When is my next follow-up? Add it to my calendar"),
    },
    {
      done: milestones.followupConfirmed,
      label: "12–14. Verbally confirm & save local calendar / ICS",
      cta: "Open Calendar",
      action: () => onJumpTab("calendar"),
    },
    {
      done: milestones.teachbackMismatchSeen && milestones.teachbackCorrected,
      label: "15–18. Teach-back mismatch ('before') → correction ('after')",
      cta: "Open Teach-Back",
      action: () => onJumpTab("teachback"),
    },
  ];

  const completed = steps.filter((s) => s.done).length;
  const nextStep = steps.find((s) => !s.done);

  return (
    <div className="medras-card bg-surface p-3.5 sm:p-4">
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          className="flex flex-1 min-w-[200px] items-center justify-between gap-3 text-left"
        >
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 shrink-0 text-teal" aria-hidden="true" />
            <span className="text-xs font-extrabold uppercase tracking-wide">
              Care Journey ({completed}/{steps.length} verified)
            </span>
          </div>
          <span className="inline-flex items-center gap-1 font-mono text-xs font-bold text-teal">
            {open ? (
              <>
                Hide <ChevronUp className="h-4 w-4" />
              </>
            ) : (
              <>
                Steps <ChevronDown className="h-4 w-4" />
              </>
            )}
          </span>
        </button>

        {nextStep && (
          <button
            type="button"
            onClick={nextStep.action}
            className="medras-btn pastel-surface bg-mint px-3 py-1 text-[11px] font-bold text-[#17191F]"
          >
            Next: {nextStep.cta}
          </button>
        )}
      </div>

      {/* Slim visual progress track */}
      <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-ink/10">
        <div
          className="h-full rounded-full bg-[#087F78] transition-all duration-300"
          style={{ width: `${Math.round((completed / steps.length) * 100)}%` }}
        />
      </div>

      {open && (
        <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {steps.map((s, idx) => (
            <div
              key={idx}
              className={`medras-card-sm flex flex-col justify-between p-3 text-xs ${
                s.done ? "pastel-surface bg-mint" : "bg-ivory"
              }`}
            >
              <div className="flex items-start gap-2">
                {s.done ? (
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#087F78]" />
                ) : (
                  <Circle className="mt-0.5 h-4 w-4 shrink-0 opacity-40" />
                )}
                <span className="font-bold leading-snug">{s.label}</span>
              </div>
              <button
                type="button"
                onClick={s.action}
                className="medras-btn mt-2.5 self-start bg-[#FAFAE9] px-2.5 py-1 text-[11px] font-bold text-[#17191F]"
              >
                {s.cta}
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
