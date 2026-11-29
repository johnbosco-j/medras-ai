"use client";

import React, { useMemo, useState } from "react";
import {
  CheckCircle2,
  Mic,
  Play,
  RefreshCw,
  RotateCcw,
  SlidersHorizontal,
  Sparkles,
  Square,
  Star,
  Volume2,
  AlertTriangle,
  X,
} from "lucide-react";
import { ProviderStatusPayload, SupportedLanguage } from "@/lib/api";
import {
  DeliveryPreset,
  PRESET_RATES,
  VOICE_SAMPLE_PASSAGES,
  VoiceQualityFeedbackEntry,
  VoicePreferences,
  getBackendSupportedVoices,
  rankBrowserVoices,
} from "@/lib/voicePreferences";
import { PlaybackTelemetry } from "@/lib/voiceEngine";

interface VoiceStudioProps {
  open: boolean;
  onClose: () => void;
  language: SupportedLanguage;
  onLanguageChange: (lang: SupportedLanguage) => void;
  prefs: VoicePreferences;
  onUpdatePrefs: (next: VoicePreferences) => void;
  onResetPrefs: () => void;
  providers: ProviderStatusPayload | null;
  browserVoices: SpeechSynthesisVoice[];
  onRefreshVoices: () => void;
  telemetry: PlaybackTelemetry;
  onPreviewSpeech: (opts: {
    text: string;
    language: SupportedLanguage;
    pace?: number;
    voiceOverride?: string;
  }) => Promise<void>;
  onStopSpeech: () => void;
}

const LANG_TABS: Array<{ id: SupportedLanguage; label: string; native: string }> = [
  { id: "ta", label: "Tamil + English", native: "தமிழ்" },
  { id: "en", label: "Indian English", native: "EN-IN" },
  { id: "hi", label: "Hindi (Beta)", native: "हिन्दी" },
];

export default function VoiceStudio({
  open,
  onClose,
  language,
  onLanguageChange,
  prefs,
  onUpdatePrefs,
  onResetPrefs,
  providers,
  browserVoices,
  onRefreshVoices,
  telemetry,
  onPreviewSpeech,
  onStopSpeech,
}: VoiceStudioProps) {
  const [auditionLang, setAuditionLang] = useState<SupportedLanguage>(language);
  const [sampleDrafts, setSampleDrafts] = useState<Record<SupportedLanguage, string>>({
    ta: VOICE_SAMPLE_PASSAGES.ta.text,
    en: VOICE_SAMPLE_PASSAGES.en.text,
    hi: VOICE_SAMPLE_PASSAGES.hi.text,
  });
  const [rating, setRating] = useState<number>(4);
  const [feedbackComment, setFeedbackComment] = useState<string>("");
  const [feedbackEntries, setFeedbackEntries] = useState<VoiceQualityFeedbackEntry[]>([]);
  const [filterGenderOrModel, setFilterGenderOrModel] = useState<string>("all");
  const [comparingLabel, setComparingLabel] = useState<string | null>(null);
  const compareAbortRef = React.useRef(false);

  const handleStop = () => {
    compareAbortRef.current = true;
    setComparingLabel(null);
    onStopSpeech();
  };

  const handleCompareVoices = async (
    candidates: Array<{ id: string; label: string }>
  ) => {
    if (candidates.length === 0) return;
    compareAbortRef.current = false;
    for (let i = 0; i < candidates.length; i++) {
      if (compareAbortRef.current) break;
      const item = candidates[i];
      setComparingLabel(`Comparing ${i + 1}/${candidates.length}: ${item.label}`);
      await onPreviewSpeech({
        text: currentSampleText,
        language: auditionLang,
        pace: prefs.pace,
        voiceOverride: item.id,
      });
    }
    setComparingLabel(null);
  };

  const backendTts = providers?.speech?.backend_tts;
  const backendStt = providers?.speech?.backend_stt;
  const backendConfigured = Boolean(backendTts?.configured);

  const backendVoices = useMemo(
    () => getBackendSupportedVoices(providers, auditionLang),
    [providers, auditionLang]
  );

  const filteredBackendVoices = useMemo(() => {
    if (filterGenderOrModel === "all") return backendVoices;
    return backendVoices.filter(
      (v) =>
        v.model === filterGenderOrModel ||
        (v.gender || "").toLowerCase() === filterGenderOrModel
    );
  }, [backendVoices, filterGenderOrModel]);

  const rankedBrowser = useMemo(
    () => rankBrowserVoices(browserVoices, auditionLang),
    [browserVoices, auditionLang]
  );

  if (!open) return null;

  const selectedBackendId =
    prefs.preferredBackendVoices[auditionLang] || backendVoices[0]?.id || "";
  const selectedBrowserUri =
    prefs.preferredBrowserVoices[auditionLang] || rankedBrowser[0]?.voice.voiceURI || "";

  const currentSampleText = sampleDrafts[auditionLang] || VOICE_SAMPLE_PASSAGES[auditionLang].text;

  const applyPreset = (preset: DeliveryPreset) => {
    onUpdatePrefs({
      ...prefs,
      deliveryPreset: preset,
      pace: PRESET_RATES[preset].pace,
    });
  };

  const selectLang = (nextLang: SupportedLanguage) => {
    setAuditionLang(nextLang);
    onLanguageChange(nextLang);
  };

  const submitFeedback = (e: React.FormEvent) => {
    e.preventDefault();
    const activeProvider = backendConfigured
      ? `${backendTts?.provider || "sarvam"} (${backendTts?.preferred_model || "neural"})`
      : "Browser Web Speech Fallback";
    const activeVoice = backendConfigured
      ? selectedBackendId || "default"
      : rankedBrowser.find((b) => b.voice.voiceURI === selectedBrowserUri)?.voice.name ||
        "OS Default";

    const entry = {
      id: `vf-${Date.now().toString(36)}`,
      provider: activeProvider,
      voiceLabel: activeVoice,
      language: auditionLang,
      rating,
      comment: feedbackComment.trim() || "Audition feedback logged",
      createdAt: new Date().toISOString(),
    };
    setFeedbackEntries((previous) => [entry, ...previous].slice(0, 12));
    setFeedbackComment("");
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#17191F]/55 p-3 sm:p-5 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="voice-studio-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="medras-card w-full max-w-4xl max-h-[92dvh] overflow-y-auto rounded-[28px] bg-surface text-ink shadow-2xl">
        {/* Header */}
        <div className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b-2 border-ink/20 bg-surface px-5 py-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl border border-[#17191F] bg-lilac text-[#17191F]">
              <SlidersHorizontal className="h-5 w-5" />
            </div>
            <div>
              <h2 id="voice-studio-title" className="text-lg font-extrabold sm:text-xl">
                MEDRAS Voice Studio
              </h2>
              <p className="text-xs opacity-75">
                Audition natural voices, adjust pace, and inspect live TTS provider diagnostics
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onResetPrefs}
              className="medras-btn inline-flex min-h-[38px] items-center gap-1.5 bg-ivory px-3 py-1.5 text-xs font-semibold text-ink"
              title="Reset Voice Studio preferences"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Reset</span>
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close Voice Studio"
              className="medras-btn flex h-9 w-9 items-center justify-center bg-ivory text-ink"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="space-y-5 p-5 sm:p-6">
          {/* Active Provider & Playback Telemetry Banner */}
          <div className="grid gap-3 md:grid-cols-2">
            <div
              className={`rounded-2xl border p-4 ${
                backendConfigured
                  ? "border-emerald-500/35 bg-[#D4EDDF]/55 text-[#17191F]"
                  : "border-amber-500/35 bg-[#FBE3C5]/65 text-[#17191F]"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[11px] font-semibold uppercase tracking-wider">
                  Speech Synthesis Engine
                </span>
                <span className="rounded-full bg-[#17191F] px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#FAFAE9]">
                  {backendConfigured
                    ? `${backendTts?.provider} neural`
                    : providers
                      ? "Browser fallback"
                      : "Checking provider"}
                </span>
              </div>
              <p className="mt-1.5 text-sm font-bold">
                {backendConfigured
                  ? `Active Backend: ${backendTts?.provider} (${backendTts?.preferred_model || "neural"})`
                  : providers
                    ? "Backend TTS Key Not Set — Using Browser Web Speech Fallback"
                    : "Checking speech provider availability…"}
              </p>
              <p className="mt-1 text-xs leading-relaxed opacity-90">
                {backendConfigured
                  ? `Sample rate ${backendTts?.sample_rate || 24000} Hz · ${backendTts?.streaming_supported ? "Sentence-buffered neural streaming enabled." : "REST synthesis active."}`
                  : providers
                    ? `Backend /providers/status reports speech.backend_tts.status = "${backendTts?.status || "key_not_set"}". Provide SARVAM_API_KEY in backend env to unlock neural Sarvam Bulbul voices.`
                    : "Neural speech will be used if the backend reports an available provider."}
              </p>
              <p className="mt-1 font-mono text-[11px] opacity-80">
                STT: {backendStt?.configured
                  ? `${backendStt.provider} (${backendStt.model || "saaras"})`
                  : providers
                    ? "Browser Web SpeechRecognition"
                    : "Checking provider status"}
              </p>
            </div>

            <div className="rounded-2xl border border-ink/20 bg-ivory p-4 text-ink">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[11px] font-semibold uppercase tracking-wider opacity-75">
                  Live Audio Monitor
                </span>
                {telemetry.isPlaying ? (
                  <button
                    type="button"
                    onClick={handleStop}
                    className="inline-flex items-center gap-1 rounded-full bg-rose-600 px-2.5 py-1 text-[11px] font-bold text-white"
                  >
                    <Square className="h-3 w-3" /> Stop ({telemetry.chunkIndex}/{telemetry.totalChunks})
                  </button>
                ) : (
                  <span className="text-xs font-semibold text-teal">Ready</span>
                )}
              </div>
              <p className="mt-1.5 text-sm font-bold truncate">
                {telemetry.providerLabel || (backendConfigured ? "Backend Neural" : "Browser Web Speech")}
              </p>
              <p className="mt-0.5 text-xs opacity-75 truncate">
                Voice: {telemetry.voiceLabel || "Waiting for audition"}
              </p>
              <div className="mt-2.5 h-2 w-full overflow-hidden rounded-full bg-ink/15">
                <div
                  className="h-full rounded-full bg-[#087F78] transition-all duration-200"
                  style={{ width: `${Math.round((telemetry.progress || 0) * 100)}%` }}
                />
              </div>
              {telemetry.errorMessage && (
                <p className="mt-2 flex items-start gap-1.5 text-xs font-medium text-amber-800 dark:text-amber-300">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <span>{telemetry.errorMessage}</span>
                </p>
              )}
            </div>
          </div>

          {/* Missing OS Tamil voice warning */}
          {providers && auditionLang === "ta" && rankedBrowser.length === 0 && !backendConfigured && (
            <div className="flex items-start gap-3 rounded-2xl border border-amber-500/40 bg-amber-50 p-3.5 text-xs text-amber-950 dark:bg-amber-950/30 dark:text-amber-100">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
              <div>
                <strong>No Tamil (ta-IN) voice detected in your current browser/OS.</strong>{" "}
                Browser fallback cannot guarantee authentic Tamil Nadu pronunciation on systems without Tamil system voices installed. Configure <code className="font-mono">SARVAM_API_KEY</code> on the backend or install a Tamil system voice in OS Accessibility/Speech settings.
              </div>
            </div>
          )}

          {/* Language Switcher */}
          <div>
            <label className="mb-2 block text-xs font-bold uppercase tracking-wider opacity-75">
              1. Audition &amp; Speaking Language
            </label>
            <div className="grid grid-cols-3 gap-2">
              {LANG_TABS.map((t) => {
                const active = auditionLang === t.id;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => selectLang(t.id)}
                    className={`flex min-h-[46px] flex-col items-start justify-center rounded-2xl border px-3.5 py-2 text-left transition ${
                      active
                        ? "border-[#17191F] bg-[#17191F] text-[#FAFAE9]"
                        : "border-ink/25 bg-ivory text-ink hover:bg-lilac/30"
                    }`}
                  >
                    <span className="text-xs font-bold">{t.label}</span>
                    <span className="font-mono text-[11px] opacity-80">{t.native}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Delivery Presets & Pacing */}
          <div className="rounded-2xl border border-ink/20 bg-ivory p-4 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label className="text-xs font-bold uppercase tracking-wider opacity-75">
                2. Pacing, Style &amp; Conversation Flow
              </label>
              <span className="rounded-full border border-ink/30 bg-surface px-2.5 py-0.5 font-mono text-xs font-bold">
                Pace: {prefs.pace.toFixed(2)}×
              </span>
            </div>

            <div className="grid gap-2.5 sm:grid-cols-3">
              {(Object.keys(PRESET_RATES) as DeliveryPreset[]).map((key) => {
                const p = PRESET_RATES[key];
                const active = prefs.deliveryPreset === key;
                return (
                  <button
                    key={key}
                    type="button"
                    onClick={() => applyPreset(key)}
                    className={`rounded-2xl border p-3 text-left transition ${
                      active
                        ? "border-[#087F78] bg-[#D4EDDF] text-[#17191F]"
                        : "border-ink/20 bg-surface text-ink hover:bg-surface/80"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-extrabold">{p.label}</span>
                      <span className="font-mono text-[11px] opacity-75">{p.pace}×</span>
                    </div>
                    <p className="mt-1 text-[11px] leading-snug opacity-85">{p.desc}</p>
                  </button>
                );
              })}
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <div className="mb-1 flex items-center justify-between text-xs font-semibold">
                  <span>Fine-Tune Speaking Rate</span>
                  <span className="font-mono opacity-75">0.70× — 1.25×</span>
                </div>
                <input
                  type="range"
                  aria-label="Speaking pace"
                  min={0.7}
                  max={1.25}
                  step={0.02}
                  value={prefs.pace}
                  onChange={(e) =>
                    onUpdatePrefs({ ...prefs, pace: parseFloat(e.target.value) })
                  }
                  className="w-full accent-[#087F78]"
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => onUpdatePrefs({ ...prefs, verbosity: "concise" })}
                  className={`rounded-xl border px-3 py-2 text-left text-xs ${
                    prefs.verbosity === "concise"
                      ? "border-[#17191F] bg-[#17191F] text-[#FAFAE9] font-bold"
                      : "border-ink/25 bg-surface text-ink"
                  }`}
                >
                  <div>Concise Spoken</div>
                  <div className="text-[10px] opacity-80">2–3 calm sentences</div>
                </button>
                <button
                  type="button"
                  onClick={() => onUpdatePrefs({ ...prefs, verbosity: "detailed" })}
                  className={`rounded-xl border px-3 py-2 text-left text-xs ${
                    prefs.verbosity === "detailed"
                      ? "border-[#17191F] bg-[#17191F] text-[#FAFAE9] font-bold"
                      : "border-ink/25 bg-surface text-ink"
                  }`}
                >
                  <div>Detailed Spoken</div>
                  <div className="text-[10px] opacity-80">Reads full comparison</div>
                </button>
              </div>
            </div>

            <label className="flex items-start gap-3 rounded-xl border border-ink/20 bg-surface p-3 cursor-pointer">
              <input
                type="checkbox"
                checked={prefs.autoResumeMic}
                onChange={(e) =>
                  onUpdatePrefs({ ...prefs, autoResumeMic: e.target.checked })
                }
                className="mt-0.5 h-4 w-4 accent-[#087F78]"
              />
              <div className="text-xs">
                <div className="flex items-center gap-1.5 font-bold">
                  <Mic className="h-3.5 w-3.5 text-teal" />
                  <span>Automatically resume listening after MEDRAS finishes speaking</span>
                </div>
                <p className="mt-0.5 opacity-75">
                  Microphone always suspends automatically while MEDRAS is speaking so it never hears its own audio. Pauses automatically on urgent escalation or confirmation prompts.
                </p>
              </div>
            </label>
          </div>

          {/* Sample Audition Box */}
          <div className="rounded-2xl border border-ink/20 bg-surface p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <span className="text-xs font-bold uppercase tracking-wider opacity-75">
                  3. Sample Audition Passage
                </span>
                <p className="text-xs opacity-75">
                  {VOICE_SAMPLE_PASSAGES[auditionLang].title}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {comparingLabel && (
                  <span className="rounded-full bg-lilac px-3 py-1 text-[11px] font-bold text-[#17191F]">
                    {comparingLabel}
                  </span>
                )}
                {telemetry.isPlaying || comparingLabel ? (
                  <button
                    type="button"
                    onClick={handleStop}
                    className="medras-btn inline-flex min-h-[38px] items-center gap-1.5 bg-rose-600 px-4 py-1.5 text-xs font-bold text-white"
                  >
                    <Square className="h-3.5 w-3.5" /> Stop Playback
                  </button>
                ) : (
                  <>
                    <button
                      type="button"
                      onClick={() =>
                        void onPreviewSpeech({
                          text: currentSampleText,
                          language: auditionLang,
                          pace: prefs.pace,
                        })
                      }
                      className="medras-btn inline-flex min-h-[38px] items-center gap-1.5 bg-[#087F78] px-4 py-1.5 text-xs font-bold text-white"
                    >
                      <Play className="h-3.5 w-3.5" /> Play Sample
                    </button>
                    {backendConfigured && filteredBackendVoices.length > 1 && (
                      <button
                        type="button"
                        onClick={() =>
                          void handleCompareVoices(
                            filteredBackendVoices.slice(0, 4).map((v) => ({
                              id: v.id,
                              label: v.label || v.id,
                            }))
                          )
                        }
                        className="medras-btn inline-flex min-h-[38px] items-center gap-1.5 bg-ivory px-3.5 py-1.5 text-xs font-bold text-ink"
                      >
                        <Sparkles className="h-3.5 w-3.5 text-teal" /> Compare Backend Voices
                      </button>
                    )}
                    {!backendConfigured && rankedBrowser.length > 1 && (
                      <button
                        type="button"
                        onClick={() =>
                          void handleCompareVoices(
                            rankedBrowser.slice(0, 3).map((r) => ({
                              id: r.voice.voiceURI,
                              label: r.voice.name,
                            }))
                          )
                        }
                        className="medras-btn inline-flex min-h-[38px] items-center gap-1.5 bg-ivory px-3.5 py-1.5 text-xs font-bold text-ink"
                      >
                        <Volume2 className="h-3.5 w-3.5 text-teal" /> Compare Top {Math.min(3, rankedBrowser.length)} Browser Voices
                      </button>
                    )}
                  </>
                )}
              </div>
            </div>
            <textarea
              rows={2}
              aria-label="Sample passage to audition"
              value={currentSampleText}
              onChange={(e) =>
                setSampleDrafts((prev) => ({ ...prev, [auditionLang]: e.target.value }))
              }
              className="w-full rounded-xl border border-ink/25 bg-ivory px-3 py-2 text-sm leading-relaxed text-ink"
            />
          </div>

          {/* Backend Neural Voices Catalog (Truthfully from /providers/status) */}
          <div className="space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="flex items-center gap-1.5 text-sm font-extrabold">
                  <Sparkles className="h-4 w-4 text-teal" />
                  Backend Neural Voice Catalog (Reported by /providers/status)
                </h3>
                <p className="text-xs opacity-75">
                  Actual voices advertised by the configured backend speech service — no invented IDs.
                </p>
              </div>
              {backendVoices.length > 0 && (
                <div className="flex items-center gap-1.5 text-xs">
                  {(["all", "bulbul:v4-flash", "bulbul:v3"] as const).map((f) => (
                    <button
                      key={f}
                      type="button"
                      onClick={() => setFilterGenderOrModel(f)}
                      className={`rounded-full px-2.5 py-1 font-mono text-[11px] ${
                        filterGenderOrModel === f
                          ? "bg-[#17191F] text-[#FAFAE9]"
                          : "border border-ink/25 bg-ivory text-ink"
                      }`}
                    >
                      {f}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {filteredBackendVoices.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-ink/25 p-4 text-xs opacity-75">
                No backend neural persona list was returned by <code className="font-mono">/providers/status</code> for {auditionLang.toUpperCase()}.
              </div>
            ) : (
              <div className="grid gap-2 sm:grid-cols-2">
                {filteredBackendVoices.slice(0, 8).map((v) => {
                  const isSelected = selectedBackendId === v.id;
                  return (
                    <div
                      key={`${v.model || "be"}-${v.id}`}
                      className={`flex items-center justify-between gap-2 rounded-2xl border p-3 ${
                        isSelected
                          ? "border-[#087F78] bg-[#D4EDDF] text-[#17191F]"
                          : "border-ink/20 bg-ivory text-ink"
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5 text-xs font-bold truncate">
                          {isSelected && <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[#087F78]" />}
                          <span className="truncate">{v.label || v.id}</span>
                        </div>
                        <div className="mt-0.5 font-mono text-[11px] opacity-75 truncate">
                          ID: {v.id} · {v.language || auditionLang}
                        </div>
                      </div>
                      <div className="flex shrink-0 items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() =>
                            onUpdatePrefs({
                              ...prefs,
                              preferredBackendVoices: {
                                ...prefs.preferredBackendVoices,
                                [auditionLang]: v.id,
                              },
                            })
                          }
                          className="rounded-full border border-ink/30 bg-surface px-2.5 py-1 text-[11px] font-semibold text-ink"
                        >
                          {isSelected ? "Preferred" : "Select"}
                        </button>
                        <button
                          type="button"
                          disabled={!backendConfigured}
                          title={
                            backendConfigured
                              ? `Audition ${v.id}`
                              : "Backend TTS key is not configured"
                          }
                          onClick={() => {
                            onUpdatePrefs({
                              ...prefs,
                              preferredBackendVoices: {
                                ...prefs.preferredBackendVoices,
                                [auditionLang]: v.id,
                              },
                            });
                            void onPreviewSpeech({
                              text: currentSampleText,
                              language: auditionLang,
                              pace: prefs.pace,
                              voiceOverride: v.id,
                            });
                          }}
                          className="inline-flex items-center gap-1 rounded-full bg-[#17191F] px-2.5 py-1 text-[11px] font-semibold text-[#FAFAE9] disabled:opacity-40"
                        >
                          <Volume2 className="h-3 w-3" /> Try
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Browser / OS Voices (Active Fallback or Local Speech) */}
          <div className="space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-extrabold">
                  4. Client Browser / OS Voices ({rankedBrowser.length} matching {auditionLang.toUpperCase()})
                </h3>
                <p className="text-xs opacity-75">
                  Ranked by regional Indian locale match &amp; voice quality. Active immediately in keyless mode.
                </p>
              </div>
              <button
                type="button"
                onClick={onRefreshVoices}
                className="medras-btn inline-flex items-center gap-1.5 bg-ivory px-3 py-1.5 text-xs font-semibold text-ink"
              >
                <RefreshCw className="h-3.5 w-3.5" /> Refresh Voices
              </button>
            </div>

            {rankedBrowser.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-ink/25 p-4 text-xs opacity-75">
                No {auditionLang.toUpperCase()} system voices exposed by this browser. Play Sample will still attempt OS default language fallback.
              </div>
            ) : (
              <div className="grid gap-2 sm:grid-cols-2">
                {rankedBrowser.slice(0, 8).map((item) => {
                  const uri = item.voice.voiceURI;
                  const isSelected = selectedBrowserUri === uri;
                  return (
                    <div
                      key={uri}
                      className={`flex items-center justify-between gap-2 rounded-2xl border p-3 ${
                        isSelected
                          ? "border-[#087F78] bg-[#D4EDDF] text-[#17191F]"
                          : "border-ink/20 bg-ivory text-ink"
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5 text-xs font-bold truncate">
                          {isSelected && <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[#087F78]" />}
                          <span className="truncate">{item.voice.name}</span>
                        </div>
                        <div className="mt-0.5 font-mono text-[11px] opacity-75 truncate">
                          {item.voice.lang} · {item.qualityHint}
                        </div>
                      </div>
                      <div className="flex shrink-0 items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() =>
                            onUpdatePrefs({
                              ...prefs,
                              preferredBrowserVoices: {
                                ...prefs.preferredBrowserVoices,
                                [auditionLang]: uri,
                              },
                            })
                          }
                          className="rounded-full border border-ink/30 bg-surface px-2.5 py-1 text-[11px] font-semibold text-ink"
                        >
                          {isSelected ? "Active" : "Use"}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            onUpdatePrefs({
                              ...prefs,
                              preferredBrowserVoices: {
                                ...prefs.preferredBrowserVoices,
                                [auditionLang]: uri,
                              },
                            });
                            void onPreviewSpeech({
                              text: currentSampleText,
                              language: auditionLang,
                              pace: prefs.pace,
                              voiceOverride: uri,
                            });
                          }}
                          className="inline-flex items-center gap-1 rounded-full bg-[#17191F] px-2.5 py-1 text-[11px] font-semibold text-[#FAFAE9]"
                        >
                          <Play className="h-3 w-3" /> Hear
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Voice Quality Rating & Audit Log */}
          <form
            onSubmit={submitFeedback}
            className="rounded-2xl border border-ink/20 bg-ivory p-4 space-y-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-bold uppercase tracking-wider opacity-75">
                5. Rate Pronunciation &amp; Voice Naturalness
              </span>
              <div className="flex items-center gap-1">
                {[1, 2, 3, 4, 5].map((n) => (
                  <button
                    key={n}
                    type="button"
                    aria-label={`Rate ${n} out of 5`}
                    onClick={() => setRating(n)}
                    className={`rounded-lg p-1 ${
                      rating >= n ? "text-amber-500" : "opacity-35"
                    }`}
                  >
                    <Star className="h-4 w-4 fill-current" />
                  </button>
                ))}
              </div>
            </div>
            <div className="flex flex-col gap-2 sm:flex-row">
              <input
                type="text"
                value={feedbackComment}
                onChange={(e) => setFeedbackComment(e.target.value)}
                placeholder="Note clarity, Tamil-English pronunciation, or pacing..."
                className="flex-1 rounded-xl border border-ink/25 bg-surface px-3 py-2 text-xs text-ink"
              />
              <button
                type="submit"
                className="medras-btn bg-[#17191F] px-4 py-2 text-xs font-bold text-[#FAFAE9]"
              >
                Save Rating
              </button>
            </div>
            {feedbackEntries.length > 0 && (
              <div className="space-y-1.5 pt-1">
                {feedbackEntries.slice(0, 3).map((item) => (
                  <div
                    key={item.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-ink/20 bg-surface px-3 py-2 text-xs"
                  >
                    <span>
                      <strong>{item.rating}/5</strong> · {item.voiceLabel} ({item.language.toUpperCase()}) — {item.comment}
                    </span>
                    <span className="font-mono text-[10px] opacity-75">
                      {item.provider}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </form>
        </div>
      </div>
    </div>
  );
}
