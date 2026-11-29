"use client";

import React, { useEffect, useRef } from "react";
import { Mic } from "lucide-react";
import { SupportedLanguage } from "@/lib/api";

interface VoiceConsentDialogProps {
  open: boolean;
  language: SupportedLanguage;
  providerDescription: string;
  saving: boolean;
  error?: string | null;
  onAllow: () => void;
  onCancel: () => void;
}

export function VoiceConsentDialog({
  open,
  language,
  providerDescription,
  saving,
  error,
  onAllow,
  onCancel,
}: VoiceConsentDialogProps) {
  const allowRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (open) allowRef.current?.focus();
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !saving) onCancel();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [open, onCancel, saving]);

  if (!open) return null;

  const languageLabel =
    language === "ta" ? "Tamil / Tanglish" : language === "hi" ? "Hindi" : "English";

  return (
    <section
      role="dialog"
      aria-modal="false"
      aria-labelledby="voice-consent-title"
      aria-describedby="voice-consent-description"
      className="mt-4 w-full rounded-2xl border-2 border-[#17191F] bg-[#FAFAE9] p-4 text-left shadow-offsetSm"
    >
      <div className="flex items-start gap-3">
        <Mic className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
        <div>
          <h3 id="voice-consent-title" className="text-sm font-extrabold">
            Microphone and transcription consent
          </h3>
          <div id="voice-consent-description" className="mt-2 space-y-2 text-xs leading-relaxed">
            <p>
              MEDRAS will request browser microphone permission and capture up to 6.5 seconds of
              {` ${languageLabel}`} speech. Recording starts only after you choose Allow and grant
              browser permission; Cancel closes this prompt without recording or saving consent.
            </p>
            <p>{providerDescription}</p>
            <p>
              MEDRAS does not save raw microphone recordings as files or patient records. Audio is
              held temporarily for transcription; external speech providers may process or retain
              it under their own privacy terms. You can stop recording at any time.
            </p>
          </div>
        </div>
      </div>
      {error && (
        <p role="alert" className="mt-3 rounded-lg bg-rose-100 px-3 py-2 text-xs font-semibold text-rose-950">
          {error}
        </p>
      )}
      <div className="mt-4 flex flex-wrap justify-end gap-2">
        <button
          type="button"
          disabled={saving}
          onClick={onCancel}
          className="medras-btn min-h-10 bg-surface px-4 py-2 text-xs font-bold disabled:opacity-60"
        >
          Cancel
        </button>
        <button
          ref={allowRef}
          type="button"
          disabled={saving}
          onClick={onAllow}
          className="medras-btn min-h-10 bg-[#17191F] px-4 py-2 text-xs font-bold text-[#FAFAE9] disabled:opacity-60"
        >
          {saving ? "Saving consent…" : "Allow Microphone"}
        </button>
      </div>
    </section>
  );
}
