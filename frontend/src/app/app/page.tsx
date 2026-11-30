"use client";

import React, { Suspense, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  CalendarCheck,
  CheckCircle2,
  Eye,
  FileText,
  Home,
  Mic,
  MicOff,
  Play,
  RotateCcw,
  Send,
  Shield,
  Sliders,
  Sparkles,
  Volume2,
  VolumeX,
  WifiOff,
  X,
} from "lucide-react";
import {
  ActionConfirmResponse,
  ApiError,
  AuditEventItem,
  CareTask,
  ComparisonItem,
  ConsentGrantItem,
  DocumentDetail,
  DocumentItem,
  GraphData,
  HealthPayload,
  MedicationItem,
  ObservationItem,
  ObservationsPayload,
  Profile,
  ProviderStatusPayload,
  QueryResponse,
  SupportedLanguage,
  TeachBackResult,
  VoiceState,
  apiFetch,
  apiUploadDocument,
  ensureBrowserSession,
  formatClinicalDate,
  getFriendlyProfileLabel,
} from "@/lib/api";
import {
  PinnedPassportSnapshot,
  QueuedActionItem,
  clearAllOfflineData,
  enqueueOfflineAction,
  loadOfflineQueue,
  loadPinnedPassport,
  removeOfflineAction,
  savePinnedPassport,
} from "@/lib/offlineVault";
import { getBcp47ForLanguage, parseVoiceDirective } from "@/lib/voiceCommands";
import {
  createRecordedAudioFile,
  requestMicrophoneStream,
  transcribeRecordedAudio,
} from "@/lib/voiceCapture";
import { useOnlineStatus } from "@/lib/useMediaPreferences";
import { PlaybackTelemetry, VoicePlaybackController } from "@/lib/voiceEngine";
import {
  DEFAULT_VOICE_PREFS,
  DeliveryPreset,
  PRESET_RATES,
  VoicePreferences,
  loadVoicePreferences,
  resetVoicePreferences,
  saveVoicePreferences,
} from "@/lib/voicePreferences";
import {
  buildConversationalSpeech,
  normalizeMedrasBrandReference,
  sanitizeForSpeech,
} from "@/lib/speechFormatter";
import { CalendarSection, TeachBackSection } from "@/components/CalendarAndTeachBack";
import {
  BillAuditData,
  CareCircleAndSafetySection,
  FacilityData,
  PassportData,
  ProviderStatusSection,
  ShieldResult,
} from "@/components/CareCircleAndSafety";
import { GuidedJourneyStrip } from "@/components/GuidedJourneyStrip";
import {
  JourneyMilestones,
  emptyJourneyMilestones,
  loadJourneyProgress,
  saveJourneyProgress,
} from "@/lib/journeyProgress";
import { MedrasLogo } from "@/components/MedrasLogo";
import {
  ObservationVerificationPatch,
  SourceViewerModal,
  VerifyActionOutcome,
} from "@/components/SourceViewerModal";
import { AssuranceDashboard } from "@/components/AssuranceDashboard";
import { ThemeToggle } from "@/components/ThemeProvider";
import { TimelineEvent, TimelineSection, VaultSection } from "@/components/VaultAndTimeline";
import { VoiceOrb3D } from "@/components/VoiceOrb3D";
import { VoiceConsentDialog } from "@/components/VoiceConsentDialog";
import VoiceStudio from "@/components/VoiceStudio";
import {
  MedicalQaAnalysis,
  analyzeMedicalQueryOutcome,
  buildDynamicFollowUps,
  getDocumentHealthSummary,
} from "@/lib/medicalQa";

type TabId =
  | "home"
  | "voice"
  | "vault"
  | "health"
  | "care"
  | "assurance"
  | "providers";

type CareSubSection = "schedule" | "teachback" | "safety";

function resolveInitialTab(rawTab: string | null): { tab: TabId; careSub: CareSubSection } {
  switch (rawTab) {
    case "home":
      return { tab: "home", careSub: "schedule" };
    case "vault":
      return { tab: "vault", careSub: "schedule" };
    case "health":
    case "timeline":
    case "graph":
      return { tab: "health", careSub: "schedule" };
    case "care":
    case "calendar":
      return { tab: "care", careSub: "schedule" };
    case "teachback":
      return { tab: "care", careSub: "teachback" };
    case "carecircle":
      return { tab: "care", careSub: "safety" };
    case "assurance":
      return { tab: "assurance", careSub: "schedule" };
    case "providers":
      return { tab: "providers", careSub: "schedule" };
    case "voice":
    default:
      return { tab: "voice", careSub: "schedule" };
  }
}

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}
interface SpeechRecognitionResultLike {
  isFinal: boolean;
  0: SpeechRecognitionAlternativeLike;
}
interface SpeechRecognitionEventLike {
  results: ArrayLike<SpeechRecognitionResultLike>;
}
interface SpeechRecognitionErrorEventLike {
  error: string;
}
interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  maxAlternatives: number;
  onresult: ((e: SpeechRecognitionEventLike) => void) | null;
  onerror: ((e: SpeechRecognitionErrorEventLike) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}
type SpeechRecognitionCtor = new () => SpeechRecognitionLike;

function getSpeechRecognitionCtor(): SpeechRecognitionCtor | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor;
    webkitSpeechRecognition?: SpeechRecognitionCtor;
  };
  return w.SpeechRecognition || w.webkitSpeechRecognition || null;
}

interface ConversationTurn {
  id: string;
  role: "user" | "medras";
  text: string;
  language: string;
  timestamp: string;
  grounded?: boolean;
  intent?: string;
}

function WorkspaceInner() {
  const searchParams = useSearchParams();
  const initialResolved = resolveInitialTab(searchParams.get("tab"));
  const journeyOpenParam =
    searchParams.get("journey") === "1" || searchParams.get("demo") === "1";

  const [activeTab, setActiveTab] = useState<TabId>(initialResolved.tab);
  const [careSubSection, setCareSubSection] = useState<CareSubSection>(initialResolved.careSub);
  const [showGuidedDemo, setShowGuidedDemo] = useState(journeyOpenParam);

  // Core profile & preferences
  const [sessionRootId, setSessionRootId] = useState("");
  const [profileId, setProfileId] = useState("");
  const [profileSessionError, setProfileSessionError] = useState<string | null>(null);
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [language, setLanguage] = useState<SupportedLanguage>("ta");
  const [voiceConsent, setVoiceConsent] = useState(false);
  const [showVoiceConsentDialog, setShowVoiceConsentDialog] = useState(false);
  const [consentSaving, setConsentSaving] = useState(false);
  const [consentError, setConsentError] = useState<string | null>(null);
  const [force2DOrb, setForce2DOrb] = useState(false);
  const [showPassportModal, setShowPassportModal] = useState(false);

  // Voice State Machine & Studio Preferences
  const [voiceState, setVoiceState] = useState<VoiceState>("IDLE");
  const [amplitude, setAmplitude] = useState(0);
  const [transcriptInput, setTranscriptInput] = useState("");
  const [voiceNotice, setVoiceNotice] = useState<string | null>(null);
  const [voicePrefs, setVoicePrefs] = useState<VoicePreferences>(DEFAULT_VOICE_PREFS);
  const [browserVoices, setBrowserVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [showVoiceStudio, setShowVoiceStudio] = useState(false);
  const [replyViewMode, setReplyViewMode] = useState<"clinical" | "spoken">("clinical");
  const [playbackTelemetry, setPlaybackTelemetry] = useState<PlaybackTelemetry>({
    isPlaying: false,
    engine: "none",
    providerLabel: "Ready",
    voiceLabel: "Default",
    chunkIndex: 0,
    totalChunks: 0,
    progress: 0,
    autoplayBlocked: false,
    errorMessage: null,
    lastSpokenText: "",
    lastLanguage: "ta",
  });
  const [lastQueryResult, setLastQueryResult] = useState<QueryResponse | null>(null);
  const [qaAnalysis, setQaAnalysis] = useState<MedicalQaAnalysis | null>(null);
  const [focusedDocumentId, setFocusedDocumentId] = useState<string | null>(null);
  const [conversation, setConversation] = useState<ConversationTurn[]>([]);
  const [pendingAction, setPendingAction] = useState<CareTask | null>(null);
  const [clarifiedTimeInput, setClarifiedTimeInput] = useState("");
  const online = useOnlineStatus();
  const [swRegistered, setSwRegistered] = useState(false);

  // Domain Data
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [docDetailsById, setDocDetailsById] = useState<Record<string, DocumentDetail>>({});
  const [observations, setObservations] = useState<ObservationItem[]>([]);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [timeline, setTimeline] = useState<TimelineEvent[]>([]);
  const [comparisons, setComparisons] = useState<ComparisonItem[]>([]);
  const [medications, setMedications] = useState<MedicationItem[]>([]);
  const [graph, setGraph] = useState<GraphData | null>(null);
  const [tasks, setTasks] = useState<CareTask[]>([]);
  const [billAudit, setBillAudit] = useState<BillAuditData | null>(null);
  const [passport, setPassport] = useState<PassportData | null>(null);
  const [facilities, setFacilities] = useState<FacilityData | null>(null);
  const [consentGrants, setConsentGrants] = useState<ConsentGrantItem[]>([]);
  const [auditLog, setAuditLog] = useState<AuditEventItem[]>([]);
  const [health, setHealth] = useState<HealthPayload | null>(null);
  const [providers, setProviders] = useState<ProviderStatusPayload | null>(null);
  const [sourceDetail, setSourceDetail] = useState<{
    detail: DocumentDetail;
    page: number;
    snippet?: string;
  } | null>(null);

  // Offline PWA Snapshots & Queue
  const [pinnedSnapshot, setPinnedSnapshot] = useState<PinnedPassportSnapshot | null>(null);
  const [offlineQueue, setOfflineQueue] = useState<QueuedActionItem[]>([]);

  // Journey milestone tracking
  const [milestones, setMilestones] = useState<JourneyMilestones>(emptyJourneyMilestones);

  // Refs for cleanup, cancellation & audio meters
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioStreamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const ampRafRef = useRef<number>(0);
  const playbackRef = useRef<VoicePlaybackController | null>(null);
  const queryAbortRef = useRef<AbortController | null>(null);
  const pendingIdemKeyRef = useRef<string | null>(null);
  const autoResumeLockRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const recordingStopTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const microphoneRequestRef = useRef(false);
  const profileIdRef = useRef(profileId);
  const journeyLoadedProfileRef = useRef("");

  // Synced state refs for async audio callbacks (never read during render)
  const voicePrefsRef = useRef<VoicePreferences>(voicePrefs);
  const voiceConsentRef = useRef(voiceConsent);
  const activeTabRef = useRef(activeTab);
  const pendingActionRef = useRef(pendingAction);
  const emergencyRef = useRef(false);
  const startLiveMicRef = useRef<((cb?: (text: string) => void) => Promise<void>) | null>(null);

  useEffect(() => {
    voicePrefsRef.current = voicePrefs;
  }, [voicePrefs]);
  useEffect(() => {
    voiceConsentRef.current = voiceConsent;
  }, [voiceConsent]);
  useEffect(() => {
    profileIdRef.current = profileId;
  }, [profileId]);
  useEffect(() => {
    if (profileId && journeyLoadedProfileRef.current === profileId) {
      saveJourneyProgress(profileId, milestones);
    }
  }, [profileId, milestones]);
  useEffect(() => {
    activeTabRef.current = activeTab;
  }, [activeTab]);
  useEffect(() => {
    pendingActionRef.current = pendingAction;
  }, [pendingAction]);
  useEffect(() => {
    emergencyRef.current = Boolean(lastQueryResult?.emergency_escalation);
  }, [lastQueryResult]);

  const speechRecSupported = typeof window !== "undefined" && getSpeechRecognitionCtor() !== null;
  const speechSynthSupported = typeof window !== "undefined" && "speechSynthesis" in window;

  useEffect(() => {
    let active = true;
    ensureBrowserSession()
      .then(async (sessionProfileId) => {
        if (!active) return;
        setSessionRootId(sessionProfileId);
        let restoredPid = sessionProfileId;
        let restoredFocusDoc: string | null = null;
        try {
          const savedSub = window.sessionStorage.getItem(
            `medras_active_subprofile_v1:${sessionProfileId}`
          );
          if (savedSub) {
            const profs = await apiFetch<Profile[]>("/profiles", sessionProfileId);
            if (profs.some((p) => p.id === savedSub)) {
              restoredPid = savedSub;
            }
          }
          restoredFocusDoc = window.sessionStorage.getItem(
            `medras_focus_doc_v1:${restoredPid}`
          );
        } catch {
          // ignore storage access issues
        }
        if (!active) return;
        profileIdRef.current = restoredPid;
        journeyLoadedProfileRef.current = restoredPid;
        setMilestones(loadJourneyProgress(restoredPid));
        setFocusedDocumentId(restoredFocusDoc || null);
        setProfileId(restoredPid);
        setProfileSessionError(null);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setProfileSessionError(
          err instanceof Error ? err.message : "Could not open an isolated synthetic session."
        );
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (!active) return;
      setVoicePrefs(loadVoicePreferences());
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        setBrowserVoices(window.speechSynthesis.getVoices());
      }
    });
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      const handleVoicesChanged = () => {
        if (active) setBrowserVoices(window.speechSynthesis.getVoices());
      };
      window.speechSynthesis.addEventListener("voiceschanged", handleVoicesChanged);
      return () => {
        active = false;
        window.speechSynthesis.removeEventListener("voiceschanged", handleVoicesChanged);
      };
    }
    return () => {
      active = false;
    };
  }, []);

  const handleRefreshVoices = useCallback(() => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      setBrowserVoices(window.speechSynthesis.getVoices());
    }
  }, []);

  const handleUpdateVoicePrefs = useCallback((next: VoicePreferences) => {
    setVoicePrefs(next);
    saveVoicePreferences(next);
  }, []);

  const cycleSpeechPace = useCallback(() => {
    const presets: DeliveryPreset[] = ["natural", "measured", "elder"];
    const nextPreset = presets[(presets.indexOf(voicePrefs.deliveryPreset) + 1) % presets.length];
    handleUpdateVoicePrefs({
      ...voicePrefs,
      deliveryPreset: nextPreset,
      pace: PRESET_RATES[nextPreset].pace,
    });
  }, [handleUpdateVoicePrefs, voicePrefs]);

  const handleResetVoicePrefs = useCallback(() => {
    const fresh = resetVoicePreferences();
    setVoicePrefs(fresh);
    setVoiceNotice("Voice Studio preferences reset to natural conversational defaults.");
  }, []);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (!active) return;
      setPinnedSnapshot(loadPinnedPassport(profileId));
      setOfflineQueue(loadOfflineQueue(profileId));
    });
    return () => {
      active = false;
    };
  }, [profileId]);

  useEffect(() => {
    if (typeof window === "undefined" || !("serviceWorker" in navigator)) return;
    navigator.serviceWorker
      .getRegistrations()
      .then((regs) => setSwRegistered(regs.length > 0))
      .catch(() => undefined);
  }, []);

  const refreshProfileData = useCallback(async (pid: string) => {
    if (!pid) return false;
    const pq = `?profile=${encodeURIComponent(pid)}`;
    try {
      const [profs, docs, obs, tl, gr, tsks, bills, pass, facs, grants, aud, hlth, prov] =
        await Promise.all([
          apiFetch<Profile[]>("/profiles", pid),
          apiFetch<DocumentItem[]>(`/documents${pq}`, pid),
          apiFetch<ObservationsPayload>(`/observations${pq}`, pid),
          apiFetch<TimelineEvent[]>(`/timeline${pq}`, pid),
          apiFetch<GraphData>(`/graph${pq}`, pid),
          apiFetch<CareTask[]>(`/care-tasks${pq}`, pid),
          apiFetch<BillAuditData>(`/bills/audit${pq}`, pid),
          apiFetch<PassportData>(`/passport${pq}`, pid),
          apiFetch<FacilityData>("/reach/facilities?lat=13.04&lon=80.25", pid),
          apiFetch<ConsentGrantItem[]>(`/profiles/${pid}/consent`, pid).catch(() => []),
          apiFetch<AuditEventItem[]>("/audit-log", pid).catch(() => []),
          apiFetch<HealthPayload>("/health", pid),
          apiFetch<ProviderStatusPayload>("/providers/status", pid),
        ]);

      setProfiles(profs);
      const currentProf = profs.find((p) => p.id === pid);
      if (currentProf) {
        setVoiceConsent(currentProf.voice_consent_granted);
        voiceConsentRef.current = currentProf.voice_consent_granted;
        if (currentProf.preferred_language === "ta" ||
            currentProf.preferred_language === "en" ||
            currentProf.preferred_language === "hi") {
          setLanguage(currentProf.preferred_language);
        }
      }
      setDocuments(docs);
      setObservations(obs.observations || []);
      setMedications(obs.medications || []);
      setComparisons(obs.comparisons || []);
      setTimeline(tl);
      setGraph(gr);
      setTasks(tsks);
      setBillAudit(bills);
      setPassport(pass);
      setFacilities(facs);
      setConsentGrants(grants);
      setAuditLog(aud);
      setHealth(hlth);
      setProviders(prov);

      // Hydrate per-document extraction counts, OCR text, and low-confidence fields for Health Vault & Q&A
      const detailEntries = await Promise.all(
        docs.slice(0, 12).map(async (d) => {
          try {
            const det = await apiFetch<DocumentDetail>(`/documents/${d.document_id}/status`, pid);
            return [d.document_id, det] as const;
          } catch {
            return null;
          }
        })
      );
      const nextDetails: Record<string, DocumentDetail> = {};
      for (const entry of detailEntries) {
        if (entry) nextDetails[entry[0]] = entry[1];
      }
      setDocDetailsById(nextDetails);

      setFocusedDocumentId((prevFocus) => {
        if (prevFocus && docs.some((d) => d.document_id === prevFocus)) return prevFocus;
        return docs.length === 1 ? docs[0].document_id : null;
      });

      setMilestones((prev) => ({
        ...prev,
        docUploaded: docs.length > 0 || prev.docUploaded,
        followupConfirmed:
          tsks.some((t) => t.status === "confirmed" || t.status === "synced") ||
          prev.followupConfirmed,
      }));
      return true;
    } catch (err) {
      const snap = loadPinnedPassport(pid);
      if (snap && !navigator.onLine) {
        setPassport({
          patient_id: snap.profileId,
          display_name: snap.display_name,
          blood_group: snap.blood_group,
          allergies: snap.allergies,
          recorded_conditions: snap.recorded_conditions,
          active_medications: snap.active_medications,
          emergency_contact: snap.emergency_contact,
          emergency_notice: snap.emergency_notice,
        });
        setTasks(snap.confirmed_tasks);
      } else {
        setVoiceNotice(
          err instanceof ApiError && err.status === 403
            ? "Isolated profile access blocked without explicit caregiver consent. Switch back to your primary profile or manage consent in Care & Safety."
            : err instanceof Error
              ? err.message
              : "Could not load this isolated profile."
        );
      }
      return false;
    }
  }, []);

  const replayOfflineQueue = useCallback(async () => {
    const items = loadOfflineQueue(profileId);
    if (items.length === 0) return;
    let syncedCount = 0;
    for (const item of items) {
      try {
        await apiFetch<ActionConfirmResponse>(`/actions/${item.taskId}/confirm`, item.profileId, {
          method: "POST",
          body: JSON.stringify({
            confirmed: item.confirmed,
            idempotency_key: item.idempotencyKey,
            sync_google: item.syncGoogle,
            scheduled_at: item.scheduledAt,
          }),
        });
        removeOfflineAction(item.queueId);
        syncedCount += 1;
      } catch {
        // leave in queue for next retry
      }
    }
    setOfflineQueue(loadOfflineQueue(profileId));
    if (syncedCount > 0) {
      setVoiceNotice(
        `Reconnected: synced ${syncedCount} offline-confirmed care task(s) idempotently.`
      );
      await refreshProfileData(profileId);
    }
  }, [profileId, refreshProfileData]);

  useEffect(() => {
    const onOnline = () => {
      setVoiceState((prev) => (prev === "OFFLINE" ? "IDLE" : prev));
      void replayOfflineQueue();
    };
    const onOffline = () => {
      setVoiceState("OFFLINE");
    };
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, [replayOfflineQueue]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active && profileId) void refreshProfileData(profileId);
    });
    return () => {
      active = false;
    };
  }, [profileId, refreshProfileData]);

  const stopAudioMeter = useCallback(() => {
    if (ampRafRef.current) {
      cancelAnimationFrame(ampRafRef.current);
      ampRafRef.current = 0;
    }
    if (audioStreamRef.current) {
      audioStreamRef.current.getTracks().forEach((t) => t.stop());
      audioStreamRef.current = null;
    }
    if (audioCtxRef.current) {
      void audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    setAmplitude(0);
  }, []);

  const suspendMicCapture = useCallback(() => {
    if (autoResumeLockRef.current) {
      clearTimeout(autoResumeLockRef.current);
      autoResumeLockRef.current = null;
    }
    if (recordingStopTimerRef.current) {
      clearTimeout(recordingStopTimerRef.current);
      recordingStopTimerRef.current = null;
    }
    if (recognitionRef.current) {
      try {
        recognitionRef.current.onresult = null;
        recognitionRef.current.onerror = null;
        recognitionRef.current.onend = null;
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    }
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      try {
        mediaRecorderRef.current.onstop = null;
        mediaRecorderRef.current.stop();
      } catch {
        // ignore
      }
      mediaRecorderRef.current = null;
    }
    stopAudioMeter();
  }, [stopAudioMeter]);

  const stopAllSpeech = useCallback(() => {
    if (queryAbortRef.current) {
      queryAbortRef.current.abort();
      queryAbortRef.current = null;
    }
    suspendMicCapture();
    playbackRef.current?.stop(setAmplitude);
    setPlaybackTelemetry((prev) => ({
      ...prev,
      isPlaying: false,
      progress: 0,
      chunkIndex: 0,
    }));
    setVoiceState(
      microphoneRequestRef.current
        ? "REQUESTING_MICROPHONE"
        : online
          ? "IDLE"
          : "OFFLINE"
    );
  }, [online, suspendMicCapture]);

  const stopCurrentMicCapture = useCallback(() => {
    if (recordingStopTimerRef.current) {
      clearTimeout(recordingStopTimerRef.current);
      recordingStopTimerRef.current = null;
    }
    if (mediaRecorderRef.current?.state === "recording") {
      mediaRecorderRef.current.stop();
      return;
    }
    if (recognitionRef.current) {
      recognitionRef.current.stop();
      return;
    }
    stopAllSpeech();
  }, [stopAllSpeech]);

  useEffect(() => {
    return () => stopAllSpeech();
  }, [stopAllSpeech]);

  const speakText = useCallback(
    async (
      rawText: string,
      langCode: string,
      opts?: { rateOverride?: number; voiceOverride?: string; preformatted?: boolean }
    ) => {
      if (!rawText) return;
      const targetLang: SupportedLanguage = langCode.startsWith("ta")
        ? "ta"
        : langCode.startsWith("hi")
          ? "hi"
          : "en";

      let speechProviders = providers;
      if (!speechProviders) {
        try {
          speechProviders = await apiFetch<ProviderStatusPayload>("/providers/status", profileId);
          setProviders(speechProviders);
        } catch (err) {
          setVoiceNotice(
            err instanceof Error
              ? `Could not check speech provider status: ${err.message}`
              : "Could not check speech provider status."
          );
          setVoiceState("ERROR");
          return;
        }
      }

      // Protect against assistant hearing its own speech (echo prevention)
      suspendMicCapture();

      if (!playbackRef.current) {
        playbackRef.current = new VoicePlaybackController();
      }

      const cleanText = opts?.preformatted
        ? rawText
        : sanitizeForSpeech(rawText, targetLang);

      await playbackRef.current.speak({
        text: cleanText,
        language: targetLang,
        profileId,
        providers: speechProviders,
        prefs: voicePrefsRef.current,
        paceOverride: opts?.rateOverride,
        voiceOverride: opts?.voiceOverride,
        onStart: () => {
          setVoiceState((prev) =>
            prev === "CONFIRMING" || prev === "CLARIFYING" ? prev : "SPEAKING"
          );
        },
        onAmplitude: (amp) => setAmplitude(amp),
        onTelemetry: (t) => setPlaybackTelemetry(t),
        onComplete: () => {
          setAmplitude(0);
          setVoiceState((prev) =>
            prev === "CONFIRMING" || prev === "CLARIFYING" ? prev : "COMPLETE"
          );
          if (
            voicePrefsRef.current.autoResumeMic &&
            voiceConsentRef.current &&
            activeTabRef.current === "voice" &&
            !pendingActionRef.current &&
            !emergencyRef.current
          ) {
            autoResumeLockRef.current = setTimeout(() => {
              void startLiveMicRef.current?.();
            }, 380);
          }
        },
        onError: (msg) => {
          setVoiceNotice(msg);
        },
      });
    },
    [profileId, providers, suspendMicCapture]
  );

  const updateFocusedDocument = useCallback(
    (docId: string | null) => {
      setFocusedDocumentId(docId);
      try {
        if (profileId) {
          if (docId) {
            window.sessionStorage.setItem(`medras_focus_doc_v1:${profileId}`, docId);
          } else {
            window.sessionStorage.removeItem(`medras_focus_doc_v1:${profileId}`);
          }
        }
      } catch {
        // ignore storage errors
      }
    },
    [profileId]
  );

  const handleAskAboutDocument = useCallback(
    (docId: string) => {
      updateFocusedDocument(docId);
      setActiveTab("voice");
      const doc = documents.find((d) => d.document_id === docId);
      if (doc) {
        setVoiceNotice(
          `Conversation anchored to "${doc.title}". Ask follow-up questions without re-selecting the document.`
        );
      }
    },
    [documents, updateFocusedDocument]
  );

  const openSourceDocument = useCallback(
    async (docId: string, page = 1, snippet?: string) => {
      try {
        const detail = await apiFetch<DocumentDetail>(`/documents/${docId}/status`, profileId);
        setDocDetailsById((prev) => ({ ...prev, [docId]: detail }));
        setSourceDetail({ detail, page, snippet });
        updateFocusedDocument(docId);
        setMilestones((prev) => ({ ...prev, sourceOpened: true }));
      } catch (err) {
        setVoiceNotice(err instanceof Error ? err.message : "Could not load document source.");
      }
    },
    [profileId, updateFocusedDocument]
  );

  const handleReprocessDocument = useCallback(
    async (docId: string) => {
      try {
        await apiFetch(`/documents/${docId}/reprocess`, profileId, { method: "POST" });
      } catch (err) {
        if (!(err instanceof ApiError && (err.status === 404 || err.status === 405))) {
          throw err;
        }
      }
      await refreshProfileData(profileId);
    },
    [profileId, refreshProfileData]
  );

  const handleVerifyObservation = useCallback(
    async (
      obsId: string,
      patch: ObservationVerificationPatch
    ): Promise<VerifyActionOutcome> => {
      try {
        const changed =
          patch.original_value_text !== undefined &&
          patch.value_text !== patch.original_value_text;
        await apiFetch(`/observations/${obsId}/verify`, profileId, {
          method: "POST",
          body: JSON.stringify({
            verified_value_text: patch.value_text,
            verified_unit: patch.unit || undefined,
            verified_reference_range: patch.reference_range || undefined,
            action: changed ? "corrected" : "verified",
            note: patch.observed_date ? `Verified date ${patch.observed_date}` : undefined,
          }),
        });
        await refreshProfileData(profileId);
        return {
          persisted: true,
          message: changed
            ? "Observation corrected, verified, and audit-logged on backend while preserving original source evidence."
            : "Observation verified and saved cleanly to backend records.",
        };
      } catch (err) {
        if (err instanceof ApiError && (err.status === 404 || err.status === 405)) {
          return {
            persisted: false,
            message:
              "Observation verification endpoint is unavailable; original source value remains unchanged on server.",
          };
        }
        throw err;
      }
    },
    [profileId, refreshProfileData]
  );

  const confirmPendingAction = useCallback(
    async (
      taskId: string,
      confirmed: boolean,
      syncGoogle = false,
      scheduledAt?: string,
      allDay?: boolean
    ) => {
      const idemKey =
        pendingIdemKeyRef.current ||
        `ui-${taskId}-${confirmed ? "confirm" : "cancel"}-${scheduledAt || "orig"}`;

      if (!online) {
        if (!confirmed) {
          setPendingAction(null);
          setVoiceNotice("Cancelled action locally while offline.");
          setVoiceState("OFFLINE");
          return;
        }
        const updated = enqueueOfflineAction({
          profileId,
          taskId,
          confirmed,
          idempotencyKey: idemKey,
          syncGoogle,
          scheduledAt,
          title: pendingAction?.title || "Care Follow-up",
        });
        setOfflineQueue(updated);
        setPendingAction(null);
        setVoiceNotice(
          "Offline mode: queued your confirmed calendar event locally. Reconnect in this tab to sync it."
        );
        setVoiceState("OFFLINE");
        return;
      }

      setVoiceState("EXECUTING");
      try {
        const res = await apiFetch<ActionConfirmResponse>(
          `/actions/${taskId}/confirm`,
          profileId,
          {
            method: "POST",
            body: JSON.stringify({
              confirmed,
              idempotency_key: idemKey,
              sync_google: syncGoogle,
              scheduled_at: scheduledAt,
              all_day: allDay,
            }),
          }
        );
        pendingIdemKeyRef.current = null;
        setPendingAction(null);
        setClarifiedTimeInput("");
        setVoiceNotice(res.message);
        await refreshProfileData(profileId);
        if (confirmed && res.executed) {
          setMilestones((prev) => ({ ...prev, followupConfirmed: true }));
        }
        setVoiceState("COMPLETE");
        void speakText(res.message, language);
      } catch (err) {
        setVoiceState("ERROR");
        setVoiceNotice(err instanceof Error ? err.message : "Confirmation failed.");
      }
    },
    [language, online, pendingAction?.title, profileId, refreshProfileData, speakText]
  );

  const appendTurn = (turn: Omit<ConversationTurn, "id" | "timestamp">) => {
    setConversation((prev) =>
      [
        ...prev,
        {
          ...turn,
          id: `t-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ].slice(-12)
    );
  };

  const submitVoiceOrTextQuery = useCallback(
    async (rawInput: string) => {
      const q = rawInput.trim();
      if (!q) return;

      const directive = parseVoiceDirective(q, Boolean(pendingAction));
      appendTurn({ role: "user", text: q, language });

      if (directive.type === "cancel_action") {
        if (pendingAction) {
          await confirmPendingAction(pendingAction.id, false);
        } else {
          stopAllSpeech();
          setVoiceNotice("Cancelled current speech and pending tasks.");
        }
        return;
      }

      if (directive.type === "switch_language") {
        setLanguage(directive.language);
        const ack =
          directive.language === "ta"
            ? "சரி, இனி தமிழில் பேசுகிறேன். உங்கள் மருத்துவ அறிக்கை பற்றி கேளுங்கள்."
            : directive.language === "hi"
              ? "ठीक है, अब हिन्दी में बात करेंगे। अपनी रिपोर्ट के बारे में पूछें।"
              : "Switched to English. Ask me about your uploaded health records.";
        if (directive.language === "ta") {
          setMilestones((prev) => ({ ...prev, tamilSelected: true }));
        }
        setVoiceNotice(ack);
        appendTurn({ role: "medras", text: ack, language: directive.language, grounded: true });
        void speakText(ack, directive.language);
        return;
      }

      if (directive.type === "open_vault_upload") {
        setActiveTab("vault");
        const msg =
          language === "ta"
            ? "Health Vault திறக்கப்பட்டது. உங்கள் PDF அல்லது புகைப்படத்தைத் தேர்ந்தெடுக்கவும்."
            : "Opened Health Vault. Select a PDF or camera photo to upload.";
        setVoiceNotice(msg);
        appendTurn({ role: "medras", text: msg, language });
        void speakText(msg, language);
        return;
      }

      if (directive.type === "open_original_report") {
        const docToOpen = lastQueryResult?.citations?.[0] || documents[0];
        if (docToOpen) {
          const docId = "document_id" in docToOpen ? docToOpen.document_id : "";
          const page = "page" in docToOpen ? docToOpen.page : 1;
          const snip = "snippet" in docToOpen ? docToOpen.snippet : undefined;
          if (docId) {
            await openSourceDocument(docId, page, snip);
            return;
          }
        }
        setVoiceNotice("No uploaded document available yet to inspect.");
        return;
      }

      if (directive.type === "repeat_slowly") {
        if (lastQueryResult) {
          const spoken = buildConversationalSpeech(
            lastQueryResult,
            (lastQueryResult.language as SupportedLanguage) || language,
            voicePrefsRef.current.verbosity
          );
          void speakText(spoken, lastQueryResult.language || language, {
            rateOverride: 0.78,
            preformatted: true,
          });
        } else {
          setVoiceNotice("Ask a question first to repeat the spoken answer.");
        }
        return;
      }

      if (directive.type === "explain_detailed") {
        if (lastQueryResult) {
          const detailed = buildConversationalSpeech(
            lastQueryResult,
            (lastQueryResult.language as SupportedLanguage) || language,
            "detailed"
          );
          void speakText(detailed, lastQueryResult.language || language, {
            preformatted: true,
          });
        } else {
          setVoiceNotice("Ask a question first to hear the detailed clinical breakdown.");
        }
        return;
      }

      if (directive.type === "open_calendar") {
        setActiveTab("care");
        setCareSubSection("schedule");
        const count = tasks.filter((t) => t.status === "proposed").length;
        const msg = `Opened Care Plan Schedule. You have ${count} pending draft task(s) awaiting confirmation.`;
        setVoiceNotice(msg);
        void speakText(msg, language);
        return;
      }

      if (directive.type === "open_passport") {
        setShowPassportModal(true);
        return;
      }

      if (directive.type === "open_teachback") {
        setActiveTab("care");
        setCareSubSection("teachback");
        return;
      }

      if (directive.type === "open_graph") {
        setActiveTab("health");
        return;
      }

      if (directive.type === "open_timeline") {
        setActiveTab("health");
        setMilestones((prev) => ({ ...prev, comparisonViewed: true }));
        return;
      }

      if (directive.type === "confirm_pending" && pendingAction) {
        await confirmPendingAction(
          pendingAction.id,
          true,
          false,
          clarifiedTimeInput || undefined,
          clarifiedTimeInput ? !clarifiedTimeInput.includes("T") : undefined
        );
        return;
      }

      if (!online) {
        setVoiceState("OFFLINE");
        setVoiceNotice(
          "You are offline. Live document Q&A requires reaching the local MEDRAS backend; Emergency Passport remains available if pinned."
        );
        return;
      }

      if (queryAbortRef.current) queryAbortRef.current.abort();
      const ac = new AbortController();
      queryAbortRef.current = ac;

      setVoiceState("THINKING");
      setVoiceNotice(null);

      try {
        setTimeout(() => {
          setVoiceState((cur) => (cur === "THINKING" ? "RETRIEVING" : cur));
        }, 120);

        const res = await apiFetch<QueryResponse>("/query", profileId, {
          method: "POST",
          signal: ac.signal,
          body: JSON.stringify({
            question: q,
            language,
            profile_id: profileId,
            session_id: `sess-${profileId}`,
            ...(focusedDocumentId ? { document_id: focusedDocumentId } : {}),
          }),
        });

        const analysis = analyzeMedicalQueryOutcome({
          question: q,
          queryResponse: res,
          documents,
          observations,
          comparisons,
          medications,
          docDetailsById,
          focusedDocumentId,
          language: (res.language === "ta" || res.language === "en" || res.language === "hi"
            ? res.language
            : language) as SupportedLanguage,
        });

        setLastQueryResult(res);
        setQaAnalysis(analysis);

        const resolvedLang = (
          res.language === "ta" || res.language === "en" || res.language === "hi"
            ? res.language
            : language
        ) as SupportedLanguage;

        if (res.language === "ta" || res.language === "en" || res.language === "hi") {
          setLanguage(res.language);
        }

        // Preserve active document focus seamlessly across follow-up turns
        if (analysis.structuredMeasurement?.documentId) {
          updateFocusedDocument(analysis.structuredMeasurement.documentId);
        } else if (res.citations?.[0]?.document_id) {
          updateFocusedDocument(res.citations[0].document_id);
        }

        const displayTurnText =
          analysis.outcomeKind === "verified_measurement" ||
          analysis.outcomeKind === "raw_ocr_measurement" ||
          analysis.outcomeKind === "absent_from_records" ||
          analysis.outcomeKind === "processing_incomplete" ||
          analysis.outcomeKind === "ambiguous_terminology"
            ? analysis.statusExplanation
            : res.answer;

        appendTurn({
          role: "medras",
          text: displayTurnText,
          language: resolvedLang,
          grounded: res.grounded || analysis.outcomeKind === "verified_measurement",
          intent: res.intent,
        });

        if (
          (res.intent === "historical_comparison" && res.grounded) ||
          analysis.outcomeKind === "verified_measurement"
        ) {
          setMilestones((prev) => ({ ...prev, bloodQueryAsked: true, comparisonViewed: true }));
        }

        if (res.action_proposal) {
          pendingIdemKeyRef.current = `ui-${res.action_proposal.id}-${Date.now()}`;
          setPendingAction(res.action_proposal);
          setClarifiedTimeInput(res.action_proposal.scheduled_at || "");
          setMilestones((prev) => ({ ...prev, followupProposed: true }));
          setVoiceState(res.action_proposal.date_ambiguous ? "CLARIFYING" : "CONFIRMING");
        } else {
          setPendingAction(null);
        }

        const spokenReply =
          analysis.outcomeKind === "verified_measurement" ||
          analysis.outcomeKind === "raw_ocr_measurement" ||
          analysis.outcomeKind === "absent_from_records" ||
          analysis.outcomeKind === "processing_incomplete" ||
          analysis.outcomeKind === "ambiguous_terminology"
            ? sanitizeForSpeech(analysis.spokenExplanation, resolvedLang)
            : buildConversationalSpeech(res, resolvedLang, voicePrefsRef.current.verbosity);

        void speakText(spokenReply, resolvedLang, { preformatted: true });
      } catch (err) {
        if ((err as Error)?.name === "AbortError") return;
        const status = err instanceof ApiError ? err.status : 500;
        const detail = err instanceof Error ? err.message : "Query failed.";
        const errAnalysis = analyzeMedicalQueryOutcome({
          question: q,
          queryResponse: null,
          errorStatus: status,
          errorDetail: detail,
          documents,
          observations,
          comparisons,
          medications,
          docDetailsById,
          focusedDocumentId,
          language,
        });
        setQaAnalysis(errAnalysis);
        setVoiceState("ERROR");
        setVoiceNotice(errAnalysis.statusExplanation);
      }
    },
    [
      clarifiedTimeInput,
      comparisons,
      confirmPendingAction,
      docDetailsById,
      documents,
      focusedDocumentId,
      language,
      lastQueryResult,
      medications,
      observations,
      online,
      openSourceDocument,
      pendingAction,
      profileId,
      speakText,
      stopAllSpeech,
      tasks,
      updateFocusedDocument,
    ]
  );

  const startLiveMicrophone = useCallback(
    async (onCustomTranscript?: (text: string) => void) => {
      if (!voiceConsentRef.current) {
        setConsentError(null);
        setShowVoiceConsentDialog(true);
        return;
      }

      if (microphoneRequestRef.current) return;

      if (!providers) {
        setVoiceState("ERROR");
        setVoiceNotice("Speech provider status is not ready yet. Please retry in a moment.");
        return;
      }

      const useBackendStt = Boolean(providers?.speech.backend_stt.configured);
      const RecCtor = getSpeechRecognitionCtor();

      if (useBackendStt && typeof MediaRecorder === "undefined") {
        setVoiceState("ERROR");
        setVoiceNotice("Sarvam transcription needs browser MediaRecorder support; no fallback was used.");
        return;
      }

      if (!useBackendStt && !RecCtor) {
        setVoiceState("ERROR");
        setVoiceNotice(
          "Browser Web SpeechRecognition is unsupported here (e.g. Safari/headless). Edit the transcript input below or configure SARVAM_API_KEY."
        );
        return;
      }

      stopAllSpeech();
      microphoneRequestRef.current = true;
      setVoiceState("REQUESTING_MICROPHONE");
      setVoiceNotice("Waiting for browser microphone permission. Allow access in the browser prompt to start recording.");

      let stream: MediaStream;
      try {
        stream = await requestMicrophoneStream();
      } catch (err) {
        setVoiceState("ERROR");
        setVoiceNotice(
          err instanceof Error && err.name === "NotAllowedError"
            ? "Microphone permission was denied. Allow it in browser settings, then retry."
            : err instanceof Error
              ? err.message
              : "Could not access the microphone. Check the device and browser permission."
        );
        return;
      } finally {
        microphoneRequestRef.current = false;
      }

      if (profileIdRef.current !== profileId || !voiceConsentRef.current) {
        stream.getTracks().forEach((track) => track.stop());
        setVoiceNotice(null);
        setVoiceState(online ? "IDLE" : "OFFLINE");
        return;
      }

      setVoiceNotice(null);
      audioStreamRef.current = stream;
      if (typeof AudioContext !== "undefined") {
        const ctx = new AudioContext();
        audioCtxRef.current = ctx;
        const src = ctx.createMediaStreamSource(stream);
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 256;
        src.connect(analyser);
        const buf = new Uint8Array(analyser.frequencyBinCount);
        const tick = () => {
          analyser.getByteFrequencyData(buf);
          let sum = 0;
          for (let i = 0; i < buf.length; i++) sum += buf[i];
          const avg = sum / (buf.length * 255);
          setAmplitude(Math.min(1, avg * 2.5));
          ampRafRef.current = requestAnimationFrame(tick);
        };
        tick();
      }
      setVoiceState("LISTENING");

      // Path A: Backend STT (Sarvam) when explicitly configured
      if (useBackendStt) {
        const chunks: BlobPart[] = [];
        let recordedMimeType = "";
        const recorderMimeTypes = [
          "audio/webm;codecs=opus",
          "audio/mp4",
          "audio/webm",
          "audio/ogg;codecs=opus",
        ];
        let recorder: MediaRecorder;
        try {
          const selectedMimeType =
            typeof MediaRecorder.isTypeSupported === "function"
              ? recorderMimeTypes.find((mime) => MediaRecorder.isTypeSupported(mime))
              : undefined;
          recorder = selectedMimeType
            ? new MediaRecorder(stream, { mimeType: selectedMimeType })
            : new MediaRecorder(stream);
        } catch {
          stopAudioMeter();
          setVoiceState("ERROR");
          setVoiceNotice("This browser could not initialize audio recording for Sarvam STT.");
          return;
        }
        mediaRecorderRef.current = recorder;
        recorder.ondataavailable = (ev) => {
          if (ev.data.size > 0) {
            chunks.push(ev.data);
            recordedMimeType = ev.data.type || recordedMimeType;
          }
        };
        recorder.onstop = async () => {
          mediaRecorderRef.current = null;
          if (recordingStopTimerRef.current) {
            clearTimeout(recordingStopTimerRef.current);
            recordingStopTimerRef.current = null;
          }
          stopAudioMeter();
          setVoiceState("TRANSCRIBING");
          try {
            const mimeType = recorder.mimeType || recordedMimeType;
            const audioFile = createRecordedAudioFile(chunks, mimeType);
            const rawTranscript = await transcribeRecordedAudio(audioFile, profileId, language);
            const transcript = normalizeMedrasBrandReference(rawTranscript);
            setTranscriptInput(transcript);
            if (onCustomTranscript) onCustomTranscript(transcript);
            else await submitVoiceOrTextQuery(transcript);
          } catch (err) {
            setVoiceState("ERROR");
            setVoiceNotice(err instanceof Error ? err.message : "Backend transcription failed.");
          }
        };
        recorder.onerror = () => {
          mediaRecorderRef.current = null;
          if (recordingStopTimerRef.current) {
            clearTimeout(recordingStopTimerRef.current);
            recordingStopTimerRef.current = null;
          }
          stopAudioMeter();
          setVoiceState("ERROR");
          setVoiceNotice("Microphone recording failed before transcription.");
        };
        try {
          recorder.start();
          recordingStopTimerRef.current = setTimeout(() => {
            if (recorder.state === "recording") recorder.stop();
          }, 6500);
        } catch {
          mediaRecorderRef.current = null;
          stopAudioMeter();
          setVoiceState("ERROR");
          setVoiceNotice("Could not start microphone recording.");
        }
        return;
      }

      // Path B: Keyless Browser Web SpeechRecognition
      if (!RecCtor) return;
      const rec = new RecCtor();
      recognitionRef.current = rec;
      rec.lang = getBcp47ForLanguage(language);
      rec.interimResults = true;
      rec.continuous = false;
      rec.maxAlternatives = 1;

      let latestText = "";
      rec.onresult = (event) => {
        setVoiceState("TRANSCRIBING");
        let combined = "";
        for (let i = 0; i < event.results.length; i++) {
          combined += event.results[i][0]?.transcript || "";
        }
        latestText = normalizeMedrasBrandReference(combined.trim());
        setTranscriptInput(latestText);
      };

      rec.onerror = (event) => {
        stopAudioMeter();
        setVoiceState("ERROR");
        setVoiceNotice(
          event.error === "not-allowed"
            ? "Microphone access was blocked by the browser."
            : event.error === "no-speech"
              ? "No speech detected — tap the orb to retry or type below."
              : `Speech recognition error (${event.error}).`
        );
      };

      rec.onend = () => {
        stopAudioMeter();
        recognitionRef.current = null;
        if (latestText) {
          if (onCustomTranscript) {
            onCustomTranscript(latestText);
          } else {
            void submitVoiceOrTextQuery(latestText);
          }
        } else {
          setVoiceState((prev) => (prev === "ERROR" ? "ERROR" : "IDLE"));
        }
      };

      try {
        rec.start();
      } catch {
        stopAudioMeter();
        setVoiceState("ERROR");
        setVoiceNotice("Could not start microphone capture.");
      }
    },
    [
      language,
      online,
      profileId,
      providers,
      stopAllSpeech,
      stopAudioMeter,
      submitVoiceOrTextQuery,
    ]
  );

  const handleAllowMicrophone = async () => {
    const consentProfileId = profileId;
    setConsentSaving(true);
    setConsentError(null);
    try {
      const savedProfile = await apiFetch<Profile>(
        `/profiles/${consentProfileId}/voice-consent`,
        consentProfileId,
        {
          method: "POST",
          body: JSON.stringify({ preferred_language: language, voice_consent_granted: true }),
        }
      );
      if (!savedProfile.voice_consent_granted) {
        throw new Error("The server did not save microphone consent. Recording was not started.");
      }
      if (profileIdRef.current !== consentProfileId) {
        setShowVoiceConsentDialog(false);
        return;
      }
      setVoiceConsent(true);
      voiceConsentRef.current = true;
      setShowVoiceConsentDialog(false);
      if (language === "ta") {
        setMilestones((prev) => ({ ...prev, tamilSelected: true }));
      }
      void refreshProfileData(consentProfileId);
      await startLiveMicrophone();
    } catch (err) {
      setConsentError(
        err instanceof Error
          ? err.message
          : "Could not save microphone consent. No recording was started."
      );
    } finally {
      setConsentSaving(false);
    }
  };

  const handleCancelVoiceConsent = () => {
    setShowVoiceConsentDialog(false);
    setConsentError(null);
  };

  const handleLoadSyntheticDemo = async () => {
    setUploading(true);
    setUploadProgress(40);
    try {
      const result = await apiFetch<{
        loaded_count: number;
        document_ids: string[];
        patient_id: string;
      }>("/demo/load-fixtures", profileId, { method: "POST" });
      if (result.patient_id !== profileId || result.loaded_count < 1) {
        throw new Error("Synthetic demo reports were not loaded into the active isolated profile.");
      }
      setUploadProgress(100);
      if (!(await refreshProfileData(profileId))) {
        throw new Error("Demo reports were created but this profile could not be refreshed.");
      }
      setMilestones((prev) => ({ ...prev, docUploaded: true }));
      setVoiceNotice("Loaded synthetic medical reports through the real PDF/OCR ingestion pipeline.");
    } catch (err) {
      setVoiceNotice(err instanceof Error ? err.message : "Could not load the synthetic demo pack.");
    } finally {
      setUploading(false);
      setUploadProgress(0);
    }
  };

  const handleUploadFile = async (file: File) => {
    setUploading(true);
    setUploadProgress(5);
    try {
      const uploaded = await apiUploadDocument(file, profileId, setUploadProgress);
      if (!(await refreshProfileData(profileId))) {
        throw new Error("The document was processed, but the active profile could not be refreshed.");
      }
      if (uploaded?.document_id) {
        updateFocusedDocument(uploaded.document_id);
      }
      setMilestones((prev) => ({ ...prev, docUploaded: true }));
    } finally {
      setUploading(false);
      setUploadProgress(0);
    }
  };

  const handleDeleteDoc = async (docId: string) => {
    await apiFetch(`/documents/${docId}`, profileId, { method: "DELETE" });
    if (focusedDocumentId === docId) updateFocusedDocument(null);
    await refreshProfileData(profileId);
  };

  const handleSwitchProfile = (newId: string) => {
    stopAllSpeech();
    profileIdRef.current = newId;
    voiceConsentRef.current = false;
    setVoiceConsent(false);
    setShowVoiceConsentDialog(false);
    setConsentError(null);
    journeyLoadedProfileRef.current = newId;
    setMilestones(loadJourneyProgress(newId));
    setDocuments([]);
    setDocDetailsById({});
    setObservations([]);
    setMedications([]);
    setComparisons([]);
    setTimeline([]);
    setGraph(null);
    setTasks([]);
    setBillAudit(null);
    setPassport(null);
    setConsentGrants([]);
    setAuditLog([]);
    setPendingAction(null);
    pendingIdemKeyRef.current = null;
    setLastQueryResult(null);
    setQaAnalysis(null);
    setFocusedDocumentId(null);
    setConversation([]);
    setLanguage("ta");
    try {
      const rootKey = sessionRootId || newId;
      window.sessionStorage.setItem(`medras_active_subprofile_v1:${rootKey}`, newId);
      const savedDoc = window.sessionStorage.getItem(`medras_focus_doc_v1:${newId}`);
      if (savedDoc) setFocusedDocumentId(savedDoc);
    } catch {
      // ignore storage errors
    }
    const targetProf = profiles.find((p) => p.id === newId);
    const label = getFriendlyProfileLabel(targetProf);
    setVoiceNotice(`Switched active isolated profile to ${label}.`);
    setProfileId(newId);
  };

  const handlePinPassport = () => {
    if (!passport) return;
    const snap: PinnedPassportSnapshot = {
      profileId,
      pinnedAt: new Date().toISOString(),
      display_name: passport.display_name,
      blood_group: passport.blood_group,
      allergies: passport.allergies,
      recorded_conditions: passport.recorded_conditions,
      active_medications: passport.active_medications,
      emergency_contact: passport.emergency_contact,
      emergency_notice: passport.emergency_notice,
      confirmed_tasks: tasks.filter((t) => t.status === "confirmed" || t.status === "synced"),
    };
    savePinnedPassport(snap);
    setPinnedSnapshot(snap);
  };

  const navItems: Array<{ id: TabId; label: string; shortLabel: string; icon: React.ReactNode }> = [
    { id: "home", label: "Home", shortLabel: "Home", icon: <Home className="h-4 w-4" /> },
    { id: "voice", label: "Ask MEDRAS", shortLabel: "Ask", icon: <Mic className="h-4 w-4" /> },
    { id: "vault", label: "Health Vault", shortLabel: "Vault", icon: <FileText className="h-4 w-4" /> },
    { id: "health", label: "My Health", shortLabel: "Health", icon: <Activity className="h-4 w-4" /> },
    { id: "care", label: "Care Plan", shortLabel: "Care", icon: <CalendarCheck className="h-4 w-4" /> },
  ];

  const activeProfileObj = profiles.find((p) => p.id === profileId);
  const activeProfileLabel = getFriendlyProfileLabel(activeProfileObj);
  const focusedDocObj = focusedDocumentId
    ? documents.find((d) => d.document_id === focusedDocumentId) || null
    : null;
  const userUploadedCount = documents.filter(
    (d) => getDocumentHealthSummary(d, docDetailsById[d.document_id]).origin === "user_upload"
  ).length;
  const demoDocCount = documents.length - userUploadedCount;
  const dynamicChips = buildDynamicFollowUps(
    documents,
    observations,
    comparisons,
    medications,
    focusedDocumentId
  );
  const backendTtsConfigured = Boolean(providers?.speech.backend_tts.configured);
  const activeVoiceBadge = backendTtsConfigured
    ? `${providers?.speech.backend_tts.provider || "Sarvam"} · ${voicePrefs.preferredBackendVoices[language] || "gokul_ta_narration"} · ${voicePrefs.pace.toFixed(2)}×`
    : `Browser Speech · ${voicePrefs.pace.toFixed(2)}×`;

  const googleCfg = Boolean(providers?.calendar.google_calendar.configured);
  const conflictCount = medications.filter((m) => Boolean(m.conflict_with_id)).length;
  const pendingTaskCount = tasks.filter((t) => t.status === "proposed").length;
  const voiceProviderDescription = providers?.speech.backend_stt.configured
    ? `Active provider: Sarvam ${providers.speech.backend_stt.model || "Saaras"}. After recording stops, the clip is sent through the MEDRAS backend to Sarvam for transcription.`
    : providers
      ? "Sarvam STT is not configured in this run. The browser Web Speech service may process audio externally; MEDRAS will not send this recording to Sarvam."
      : "Provider status is still loading. Recording will use the configured Sarvam backend or the browser speech service.";

  if (!profileId) {
    return (
      <main className="mx-auto max-w-xl p-8 text-ink" role="status" aria-live="polite">
        <h1 className="text-xl font-bold">Opening your private health session…</h1>
        {profileSessionError ? (
          <>
            <p className="mt-2 text-sm text-inkMuted">{profileSessionError}</p>
            <button
              type="button"
              onClick={() => {
                setProfileSessionError(null);
                void ensureBrowserSession()
                  .then((sessionProfileId) => {
                    profileIdRef.current = sessionProfileId;
                    journeyLoadedProfileRef.current = sessionProfileId;
                    setMilestones(loadJourneyProgress(sessionProfileId));
                    setSessionRootId(sessionProfileId);
                    setProfileId(sessionProfileId);
                  })
                  .catch((err: unknown) =>
                    setProfileSessionError(
                      err instanceof Error
                        ? err.message
                        : "Could not open an isolated session."
                    )
                  );
              }}
              className="medras-btn-primary mt-4 px-5 py-2 text-sm font-semibold"
            >
              Retry session
            </button>
          </>
        ) : (
          <p className="mt-2 text-sm text-inkMuted">
            Connecting securely to this browser’s isolated demo profile.
          </p>
        )}
      </main>
    );
  }

  return (
    <div className="min-h-screen bg-ivory text-ink pb-24 lg:pb-0">
      <div className="mx-auto flex max-w-7xl flex-col lg:flex-row">
        {/* Clean 5-Section Consumer Desktop Navigation */}
        <aside className="hidden w-64 shrink-0 border-r border-ink/10 bg-ivory p-5 lg:flex lg:min-h-screen lg:flex-col lg:justify-between">
          <div>
            <Link href="/" className="inline-block">
              <MedrasLogo size={36} subtitle="Voice Care OS" />
            </Link>

            <div className="medras-card-sm mt-5 bg-surface p-3.5 text-xs">
              <p className="font-bold text-ink truncate">{activeProfileLabel}</p>
              <p className="mt-0.5 text-[11px] text-inkMuted">
                {documents.length} {documents.length === 1 ? "Record" : "Records"} ·{" "}
                {userUploadedCount} uploaded · {demoDocCount} demo
              </p>
            </div>

            <nav className="mt-5 space-y-1.5" aria-label="MEDRAS workspace navigation">
              {navItems.map((item) => {
                const active = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      setActiveTab(item.id);
                      if (item.id === "health") {
                        setMilestones((p) => ({ ...p, comparisonViewed: true }));
                      }
                    }}
                    className={`flex w-full items-center gap-3 rounded-control px-3.5 py-2.5 text-left text-xs font-semibold transition-colors ${
                      active
                        ? "bg-electric text-white shadow-offsetSm"
                        : "text-inkMuted hover:bg-surface hover:text-ink"
                    }`}
                  >
                    {item.icon}
                    {item.label}
                  </button>
                );
              })}
            </nav>
          </div>

          <div className="space-y-3 text-[11px]">
            <button
              type="button"
              onClick={() => setShowPassportModal(true)}
              className="medras-btn pastel-surface flex w-full items-center justify-center gap-1.5 bg-sunYellow px-3 py-2.5 text-xs font-bold text-[#17191F]"
            >
              <Activity className="h-3.5 w-3.5 text-red-700" /> Emergency Passport
            </button>
            <p className="leading-relaxed text-inkMuted">
              Explains uploaded health documents cleanly. Never diagnoses or replaces clinicians.
            </p>
          </div>
        </aside>

        {/* Main Workspace Canvas */}
        <main id="main-content" className="flex-1 p-4 sm:p-6 lg:p-8">
          {/* Sleek Consumer Top Utility Bar */}
          <header className="mb-6 flex flex-wrap items-center justify-between gap-3 border-b border-ink/10 pb-4">
            <div className="flex items-center gap-2 lg:hidden">
              <Link href="/">
                <MedrasLogo size={32} subtitle="" />
              </Link>
            </div>

            <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
              <div className="inline-flex items-center rounded-full border border-ink/15 bg-surface p-0.5 text-xs font-semibold">
                {(
                  [
                    { code: "ta", label: "தமிழ்" },
                    { code: "en", label: "EN" },
                    { code: "hi", label: "हिन्दी Beta" },
                  ] as const
                ).map((item) => (
                  <button
                    key={item.code}
                    type="button"
                    onClick={() => {
                      setLanguage(item.code);
                      if (item.code === "ta") {
                        setMilestones((p) => ({ ...p, tamilSelected: true }));
                      }
                    }}
                    className={`rounded-full px-2.5 py-1 transition-colors ${
                      language === item.code ? "bg-electric text-white" : "text-inkMuted hover:text-ink"
                    }`}
                  >
                    {item.label}
                  </button>
                ))}
              </div>

              <label className="inline-flex items-center gap-1 rounded-full border border-ink/15 bg-surface px-3 py-1.5 text-xs">
                <span className="sr-only">Active Profile:</span>
                <select
                  aria-label="Active Patient Profile"
                  value={profileId}
                  onChange={(e) => handleSwitchProfile(e.target.value)}
                  disabled={profiles.length === 0}
                  className="max-w-[205px] bg-transparent text-xs font-semibold text-ink focus:outline-none"
                >
                  {profiles.length > 0 ? (
                    profiles.map((p, idx) => (
                      <option key={p.id} value={p.id}>
                        {getFriendlyProfileLabel(p, idx)}
                      </option>
                    ))
                  ) : (
                    <option value={profileId}>{activeProfileLabel}</option>
                  )}
                </select>
              </label>

              <button
                type="button"
                aria-label="Open Voice Studio Settings"
                onClick={() => setShowVoiceStudio(true)}
                className="medras-btn pastel-surface inline-flex items-center gap-1.5 bg-lilac/85 px-3 py-1.5 text-xs font-semibold text-[#17191F]"
              >
                <Sliders className="h-3.5 w-3.5 text-electric" />
                <span className="hidden sm:inline">{activeVoiceBadge}</span>
                <span className="sm:hidden">Voice Studio</span>
              </button>

              <button
                type="button"
                onClick={() => setForce2DOrb((v) => !v)}
                className="medras-btn bg-surface px-2.5 py-1.5 text-xs font-semibold text-ink"
              >
                {force2DOrb ? "3D" : "2D"}
              </button>

              <button
                type="button"
                onClick={() => setShowGuidedDemo((v) => !v)}
                className={`medras-btn px-2.5 py-1.5 text-xs font-semibold ${
                  showGuidedDemo
                    ? "pastel-surface bg-sunYellow text-[#17191F]"
                    : "bg-surface text-inkMuted"
                }`}
              >
                {showGuidedDemo ? "Demo Guide On" : "Demo"}
              </button>

              <button
                type="button"
                onClick={() => setShowPassportModal(true)}
                className="medras-btn pastel-surface bg-sunYellow px-3 py-1.5 text-xs font-bold text-[#17191F] lg:hidden"
              >
                Passport
              </button>

              <ThemeToggle />
            </div>
          </header>

          {/* Offline Recovery Banner */}
          {!online && (
            <div className="medras-card pastel-surface mb-5 flex flex-wrap items-center justify-between gap-3 bg-peach p-4 text-xs">
              <div className="flex items-center gap-2 font-semibold">
                <WifiOff className="h-4 w-4 text-red-900" />
                <span>
                  Network disconnected.{" "}
                  {pinnedSnapshot
                    ? "This tab holds a temporary copy of your passport and confirmed tasks."
                    : "You can keep a passport copy in this tab until it closes."}
                  {offlineQueue.length > 0 && ` (${offlineQueue.length} action(s) queued.)`}
                </span>
              </div>
              <button
                type="button"
                onClick={() => setShowPassportModal(true)}
                className="medras-btn-primary px-3.5 py-1.5 text-xs font-semibold"
              >
                Open Offline Passport
              </button>
            </div>
          )}

          {activeTab === "home" && (
            <div className="space-y-6">
              <div className="medras-card pastel-surface bg-lilac/55 p-6 sm:p-7">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <span className="inline-flex rounded-full bg-white px-3 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-electric">
                      Your Household Care Home
                    </span>
                    <h2 className="mt-2.5 text-2xl font-bold tracking-tight sm:text-3xl">
                      Welcome, {activeProfileLabel}
                    </h2>
                    <p className="mt-1 text-sm text-[#17191F]/80">
                      Ask questions by voice, upload lab scans, track trends over time, or confirm upcoming care visits.
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2.5">
                    <button
                      type="button"
                      onClick={() => setActiveTab("voice")}
                      className="medras-btn-primary inline-flex items-center gap-2 px-5 py-2.5 text-xs font-bold"
                    >
                      <Mic className="h-4 w-4" /> Ask MEDRAS Now
                    </button>
                    <button
                      type="button"
                      onClick={() => setActiveTab("vault")}
                      className="medras-btn bg-white px-4 py-2.5 text-xs font-semibold text-[#17191F]"
                    >
                      Upload Report
                    </button>
                  </div>
                </div>
              </div>

              <div className="grid gap-4 md:grid-cols-3">
                <button
                  type="button"
                  onClick={() => setActiveTab("vault")}
                  className="medras-card bg-surface p-5 text-left transition-transform hover:-translate-y-0.5"
                >
                  <p className="font-mono text-[11px] font-semibold uppercase text-inkMuted">
                    Medical Documents
                  </p>
                  <p className="mt-1.5 text-3xl font-bold text-electric">{documents.length}</p>
                  <p className="mt-1 text-xs text-inkMuted">
                    {userUploadedCount} uploaded · {demoDocCount} demo
                  </p>
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab("health")}
                  className="medras-card bg-surface p-5 text-left transition-transform hover:-translate-y-0.5"
                >
                  <p className="font-mono text-[11px] font-semibold uppercase text-inkMuted">
                    Tracked Lab Series
                  </p>
                  <p className="mt-1.5 text-3xl font-bold text-teal">{comparisons.length}</p>
                  <p className="mt-1 text-xs text-inkMuted">
                    {observations.length} cited measurements
                  </p>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setActiveTab("care");
                    setCareSubSection(conflictCount > 0 ? "teachback" : "schedule");
                  }}
                  className="medras-card bg-surface p-5 text-left transition-transform hover:-translate-y-0.5"
                >
                  <p className="font-mono text-[11px] font-semibold uppercase text-inkMuted">
                    Upcoming Care Tasks
                  </p>
                  <p className="mt-1.5 text-3xl font-bold text-ink">{tasks.length}</p>
                  <p className="mt-1 text-xs text-inkMuted">
                    {pendingTaskCount} awaiting confirmation
                    {conflictCount > 0 ? ` · ${conflictCount} Rx note` : ""}
                  </p>
                </button>
              </div>

              {documents.length === 0 ? (
                <div className="medras-card bg-surface p-6 text-xs">
                  <h3 className="text-base font-bold">Start with a medical report</h3>
                  <p className="mt-1 text-inkMuted">
                    Upload a synthetic lab report or load our demonstration records to try Tamil and English voice Q&amp;A.
                  </p>
                  <div className="mt-4 flex flex-wrap gap-2.5">
                    <button
                      type="button"
                      onClick={() => setActiveTab("vault")}
                      className="medras-btn-primary px-4 py-2 font-semibold"
                    >
                      Open Health Vault
                    </button>
                    <button
                      type="button"
                      disabled={uploading}
                      onClick={() => void handleLoadSyntheticDemo()}
                      className="medras-btn pastel-surface bg-sunYellow px-4 py-2 font-bold text-[#17191F]"
                    >
                      <Sparkles className="mr-1.5 inline h-3.5 w-3.5 text-electric" />
                      {uploading ? "Loading demo pack…" : "Load Synthetic Demo Pack"}
                    </button>
                  </div>
                </div>
              ) : (
                <div className="grid gap-4 md:grid-cols-2">
                  <div className="medras-card bg-surface p-5">
                    <h3 className="text-sm font-bold">Recent Documents</h3>
                    <div className="mt-3 space-y-2 text-xs">
                      {documents.slice(0, 3).map((d) => (
                        <div
                          key={d.document_id}
                          className="flex items-center justify-between gap-2 rounded-control bg-ivory/80 px-3 py-2"
                        >
                          <div className="min-w-0">
                            <p className="truncate font-semibold">{d.title}</p>
                            <p className="text-[11px] text-inkMuted">
                              {formatClinicalDate(d.document_date || d.created_at)}
                            </p>
                          </div>
                          <button
                            type="button"
                            onClick={() => void openSourceDocument(d.document_id, 1)}
                            className="font-semibold text-electric underline"
                          >
                            Inspect
                          </button>
                        </div>
                      ))}
                    </div>
                  </div>
                  <div className="medras-card bg-surface p-5">
                    <h3 className="text-sm font-bold">Recent Lab Observations</h3>
                    <div className="mt-3 space-y-2 text-xs">
                      {observations.slice(0, 3).map((o) => (
                        <div
                          key={o.id}
                          className="flex items-center justify-between gap-2 rounded-control bg-ivory/80 px-3 py-2"
                        >
                          <span className="font-semibold">{o.metric_name}</span>
                          <span className="font-mono font-bold text-teal">
                            {o.value_text} {o.unit || ""}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {activeTab === "voice" && (
            <div className="space-y-6">
              {documents.length === 0 && (
                <div className="medras-card pastel-surface flex flex-wrap items-center justify-between gap-3 bg-mint/65 p-4 text-[#17191F]">
                  <div className="text-xs">
                    <p className="font-bold">
                      Start with a medical report · {activeProfileLabel.replace(/\s*\(Synthetic Demo\)/, "")}
                    </p>
                    <p className="hidden sm:block mt-0.5 text-[#17191F]/80">
                      Upload a medical PDF/photo in Health Vault, or load our synthetic sample pack.
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => setActiveTab("vault")}
                      className="medras-btn bg-white px-3.5 py-1.5 text-xs font-semibold text-[#17191F]"
                    >
                      Open Health Vault
                    </button>
                    <button
                      type="button"
                      disabled={uploading}
                      onClick={() => void handleLoadSyntheticDemo()}
                      className="medras-btn-primary inline-flex items-center gap-1.5 px-4 py-1.5 text-xs font-semibold disabled:opacity-60"
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      {uploading ? "Loading demo pack…" : "Load Synthetic Demo Pack"}
                    </button>
                  </div>
                </div>
              )}

              {/* Conversational Voice Centerpiece */}
              <div className="medras-card bg-surface p-6 sm:p-8">
                <div className="grid items-start gap-8 lg:grid-cols-12">
                  {/* Left: Organic Audio-Reactive Presence & Spoken Controls */}
                  <div className="flex flex-col items-center rounded-card bg-ivory/75 p-5 lg:col-span-5">
                    <VoiceOrb3D
                      state={voiceState}
                      amplitude={amplitude}
                      force2D={force2DOrb}
                      onToggle={() => {
                        if (voiceState === "REQUESTING_MICROPHONE") return;
                        if (voiceState === "LISTENING") {
                          stopCurrentMicCapture();
                        } else {
                          void startLiveMicrophone();
                        }
                      }}
                    />

                    {(playbackTelemetry.isPlaying || playbackTelemetry.autoplayBlocked) && (
                      <div className="mt-4 w-full max-w-xs rounded-control border border-ink/10 bg-surface px-3.5 py-2.5 text-[11px]">
                        <div className="flex items-center justify-between font-mono font-semibold">
                          <span>{playbackTelemetry.voiceLabel}</span>
                          <span className="text-electric">
                            {playbackTelemetry.chunkIndex}/{playbackTelemetry.totalChunks}
                          </span>
                        </div>
                        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-ink/10">
                          <div
                            className="h-full rounded-full bg-electric transition-all"
                            style={{ width: `${Math.round((playbackTelemetry.progress || 0) * 100)}%` }}
                          />
                        </div>
                        {playbackTelemetry.autoplayBlocked && (
                          <button
                            type="button"
                            onClick={() => void playbackRef.current?.retryLast()}
                            className="medras-btn-primary mt-2.5 inline-flex w-full items-center justify-center gap-1 px-3 py-1.5 text-[11px] font-semibold"
                          >
                            <Play className="h-3 w-3" /> Tap to Play Spoken Reply
                          </button>
                        )}
                      </div>
                    )}

                    <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
                      <button
                        type="button"
                        disabled={voiceState === "REQUESTING_MICROPHONE"}
                        onClick={() =>
                          voiceState === "LISTENING"
                            ? stopCurrentMicCapture()
                            : void startLiveMicrophone()
                        }
                        className="medras-btn-primary inline-flex items-center gap-2 px-5 py-2.5 text-xs font-semibold disabled:cursor-wait disabled:opacity-70"
                      >
                        {voiceState === "LISTENING" ? (
                          <>
                            <MicOff className="h-4 w-4" /> Stop Mic
                          </>
                        ) : (
                          <>
                            <Mic className="h-4 w-4" />
                            {voiceState === "REQUESTING_MICROPHONE"
                              ? "Waiting for Permission"
                              : voiceState === "SPEAKING"
                                ? "Barge-In & Speak"
                                : "Speak Now"}
                          </>
                        )}
                      </button>

                      <button
                        type="button"
                        onClick={stopAllSpeech}
                        className="medras-btn inline-flex items-center gap-1.5 bg-surface px-3.5 py-2.5 text-xs font-semibold text-ink"
                      >
                        <VolumeX className="h-3.5 w-3.5 text-inkMuted" /> Interrupt
                      </button>

                      <button
                        type="button"
                        disabled={voiceState === "REQUESTING_MICROPHONE"}
                        onClick={() => void startLiveMicrophone()}
                        aria-label="Retry voice input"
                        className="medras-btn inline-flex items-center gap-1 bg-surface px-3 py-2.5 text-xs font-semibold text-ink disabled:cursor-wait disabled:opacity-60"
                      >
                        <RotateCcw className="h-3.5 w-3.5 text-inkMuted" /> Retry
                      </button>

                      <button
                        type="button"
                        onClick={cycleSpeechPace}
                        aria-label={`Change speech pace; current ${voicePrefs.pace.toFixed(2)} times`}
                        className="medras-btn inline-flex items-center gap-1 bg-surface px-3 py-2.5 text-xs font-semibold text-ink"
                      >
                        <Volume2 className="h-3.5 w-3.5 text-electric" /> {voicePrefs.pace.toFixed(2)}x
                      </button>
                    </div>

                    <VoiceConsentDialog
                      open={showVoiceConsentDialog}
                      language={language}
                      providerDescription={voiceProviderDescription}
                      saving={consentSaving}
                      error={consentError}
                      onAllow={() => void handleAllowMicrophone()}
                      onCancel={handleCancelVoiceConsent}
                    />
                  </div>

                  {/* Right: Conversational Workspace + Prompt Bar + Inline Thread */}
                  <div className="space-y-5 lg:col-span-7">
                    <div>
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-electricTint px-3 py-1 font-mono text-[10px] font-semibold uppercase tracking-wider text-electric">
                        Voice Care Companion · {voicePrefs.preferredBackendVoices[language] || "gokul_ta_narration"}
                      </span>
                      <h1 className="mt-2.5 text-3xl font-bold tracking-tight sm:text-4xl">
                        Ask your health records{" "}
                        <span className="editorial-italic font-normal text-electric">
                          by speaking.
                        </span>
                      </h1>
                      <p className="mt-1.5 text-sm text-inkMuted">
                        Speak in Tamil, Tanglish, or Indian English. Every figure cites an original record page.
                      </p>
                    </div>

                    {/* Sticky Active Document Context */}
                    {documents.length > 0 && (
                      <div className="flex flex-wrap items-center justify-between gap-2.5 rounded-control border border-ink/10 bg-ivory/80 px-3.5 py-2.5 text-xs">
                        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2 sm:flex-nowrap">
                          <span className="shrink-0 font-mono text-[10px] font-semibold uppercase text-inkMuted">
                            Focused Report:
                          </span>
                          <select
                            aria-label="Focus conversation on document"
                            value={focusedDocumentId || ""}
                            onChange={(e) => updateFocusedDocument(e.target.value || null)}
                            className="min-w-0 w-full flex-1 truncate rounded-full border border-ink/15 bg-surface px-3 py-1 text-xs font-semibold text-ink sm:max-w-[340px]"
                          >
                            <option value="">All {documents.length} Authorized Records</option>
                            {documents.map((d) => (
                              <option key={d.document_id} value={d.document_id}>
                                {d.title} ({formatClinicalDate(d.document_date)})
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="flex items-center gap-3">
                          {focusedDocObj && (
                            <>
                              <button
                                type="button"
                                onClick={() => void openSourceDocument(focusedDocObj.document_id, 1)}
                                className="inline-flex items-center gap-1 font-semibold text-electric underline"
                              >
                                <Eye className="h-3.5 w-3.5" /> Open Split Viewer
                              </button>
                              <button
                                type="button"
                                onClick={() => updateFocusedDocument(null)}
                                className="text-[11px] text-inkMuted underline"
                              >
                                Clear
                              </button>
                            </>
                          )}
                        </div>
                      </div>
                    )}

                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        void submitVoiceOrTextQuery(transcriptInput);
                      }}
                      className="flex flex-wrap gap-2.5 sm:flex-nowrap"
                    >
                      <input
                        type="text"
                        value={transcriptInput}
                        onChange={(e) => setTranscriptInput(e.target.value)}
                        placeholder={
                          language === "ta"
                            ? "எ.கா: Blood Urea அளவு என்ன? / Next follow-up eppo?"
                            : language === "hi"
                              ? "उदाहरण: मेरी अगली अपॉइंटमेंट कब है?"
                              : "Ask about a lab result, medicine timing, or follow-up..."
                        }
                        aria-label="Editable voice transcript or text question"
                        className="min-w-0 flex-1 rounded-full border border-ink/15 bg-ivory px-5 py-3 text-sm font-medium text-ink shadow-inner"
                      />
                      <button
                        type="submit"
                        className="medras-btn-primary inline-flex items-center gap-2 px-6 py-3 text-xs font-semibold"
                      >
                        <Send className="h-4 w-4" /> Ask
                      </button>
                    </form>

                    {/* Data-Driven Conversational Prompts */}
                    <div className="flex flex-wrap gap-2">
                      {(dynamicChips.length > 0
                        ? [
                            { label: "Tamil-la pesunga", prompt: "Tamil-la pesunga" },
                            ...dynamicChips,
                          ]
                        : [
                            { label: "Tamil-la pesunga", prompt: "Tamil-la pesunga" },
                            {
                              label: "Latest blood report changes",
                              prompt: "Ennoda latest blood report-la enna change irukku?",
                            },
                            {
                              label: "Next follow-up & calendar",
                              prompt: "When is my next follow-up? Add it to my calendar",
                            },
                          ]
                      ).map((chip) => (
                        <button
                          key={chip.prompt}
                          type="button"
                          onClick={() => {
                            setTranscriptInput(chip.prompt);
                            void submitVoiceOrTextQuery(chip.prompt);
                          }}
                          className="medras-btn bg-ivory px-3.5 py-1.5 text-[11px] font-semibold text-ink hover:border-electric/40"
                        >
                          {chip.label}
                        </button>
                      ))}
                    </div>

                    {voiceNotice && (
                      <div
                        role="status"
                        aria-live="polite"
                        aria-atomic="true"
                        className="pastel-surface rounded-control bg-sunYellow/60 px-4 py-2.5 text-xs font-semibold text-[#17191F]"
                      >
                        {voiceNotice}
                      </div>
                    )}

                    {/* Continuous Conversation Dialogue Stream */}
                    {conversation.length > 0 && (
                      <div className="space-y-2.5 border-t border-ink/10 pt-4">
                        <p className="font-mono text-[10px] font-semibold uppercase tracking-wider text-inkMuted">
                          Conversation Thread
                        </p>
                        <div className="max-h-56 space-y-2 overflow-y-auto pr-1 text-xs">
                          {conversation.map((turn) => (
                            <div
                              key={turn.id}
                              className={`rounded-control px-4 py-2.5 ${
                                turn.role === "user"
                                  ? "ml-6 border border-ink/10 bg-ivory text-ink"
                                  : "pastel-surface mr-4 bg-powderBlue/55 text-[#17191F]"
                              }`}
                            >
                              <div className="flex items-center justify-between font-mono text-[10px] opacity-65">
                                <span>
                                  {turn.role === "user" ? "YOU" : "MEDRAS AI"} · {turn.language.toUpperCase()}
                                </span>
                                <span>{turn.timestamp}</span>
                              </div>
                              <p className="mt-1 leading-relaxed font-medium">{turn.text}</p>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* Grounded / Structured Medical Q&A Response + Evidence + Action Confirmation */}
              {(lastQueryResult || qaAnalysis) && (
                <div
                  className={`medras-card p-6 ${
                    lastQueryResult?.emergency_escalation
                      ? "pastel-surface bg-red-50 text-[#17191F]"
                      : "bg-surface"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`pastel-surface rounded-full px-3 py-1 text-[11px] font-bold uppercase ${
                          qaAnalysis?.outcomeKind === "verified_measurement" ||
                          lastQueryResult?.grounded
                            ? "bg-mint text-[#087F78]"
                            : qaAnalysis?.outcomeKind === "system_error"
                              ? "bg-red-200 text-red-950"
                              : "bg-sunYellow text-[#17191F]"
                        }`}
                      >
                        {qaAnalysis?.statusTitle ||
                          (lastQueryResult?.grounded ? "Evidence Grounded" : "Outside Scope")}
                      </span>
                      {lastQueryResult?.intent && (
                        <span className="pastel-surface rounded-full bg-powderBlue px-3 py-1 text-[11px] font-semibold text-[#17191F]">
                          {lastQueryResult.intent.replace(/_/g, " ")}
                        </span>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => setReplyViewMode("clinical")}
                        className={`medras-btn px-3 py-1.5 text-[11px] font-semibold ${
                          replyViewMode === "clinical"
                            ? "border-electric bg-electric text-white"
                            : "bg-ivory text-ink"
                        }`}
                      >
                        Clinical Evidence
                      </button>
                      <button
                        type="button"
                        onClick={() => setReplyViewMode("spoken")}
                        className={`medras-btn px-3 py-1.5 text-[11px] font-semibold ${
                          replyViewMode === "spoken"
                            ? "border-electric bg-electric text-white"
                            : "bg-ivory text-ink"
                        }`}
                      >
                        Spoken Script
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          const txt =
                            qaAnalysis?.spokenExplanation ||
                            lastQueryResult?.spoken_summary ||
                            lastQueryResult?.answer ||
                            "";
                          void speakText(txt, lastQueryResult?.language || language, {
                            rateOverride: 0.78,
                          });
                        }}
                        className="medras-btn pastel-surface bg-lilac px-3.5 py-1.5 text-xs font-semibold text-[#17191F]"
                      >
                        Repeat Slowly (0.78x)
                      </button>
                    </div>
                  </div>

                  {replyViewMode === "spoken" ? (
                    <div className="mt-4 rounded-control border border-ink/10 bg-ivory p-4 text-sm leading-relaxed">
                      <p className="font-mono text-[10px] font-bold uppercase text-electric">
                        Natural Voice Script ({voicePrefs.preferredBackendVoices[language] || "gokul_ta_narration"} · {voicePrefs.pace.toFixed(2)}x)
                      </p>
                      <p className="mt-1.5 font-medium">
                        {qaAnalysis?.spokenExplanation ||
                          (lastQueryResult
                            ? buildConversationalSpeech(
                                lastQueryResult,
                                (lastQueryResult.language as SupportedLanguage) || language,
                                voicePrefs.verbosity
                              )
                            : "")}
                      </p>
                    </div>
                  ) : (
                    <div className="mt-4 space-y-4">
                      {qaAnalysis?.structuredMeasurement ? (
                        <div className="rounded-control border border-ink/10 bg-ivory/80 p-5 text-xs">
                          <div className="flex flex-wrap items-start justify-between gap-2">
                            <div>
                              <span className="font-mono text-[10px] font-semibold uppercase text-inkMuted">
                                Requested Laboratory Measurement
                              </span>
                              <h3 className="mt-0.5 text-xl font-bold">
                                {qaAnalysis.structuredMeasurement.metricName}
                              </h3>
                            </div>
                            <span
                              className={`pastel-surface rounded-full px-3 py-1 font-mono text-[10px] font-bold ${
                                qaAnalysis.structuredMeasurement.sourceKind === "raw_ocr_match" ||
                                qaAnalysis.structuredMeasurement.needsReview
                                  ? "bg-sunYellow text-[#17191F]"
                                  : "bg-mint text-[#087F78]"
                              }`}
                            >
                              {qaAnalysis.structuredMeasurement.verificationLabel}
                            </span>
                          </div>

                          <div className="mt-4 grid grid-cols-2 gap-3 rounded-control bg-surface p-4 sm:grid-cols-3">
                            <div>
                              <span className="block font-mono text-[10px] uppercase text-inkMuted">
                                Recorded Value
                              </span>
                              <span className="font-mono text-xl font-bold text-teal">
                                {qaAnalysis.structuredMeasurement.valueText}{" "}
                                {qaAnalysis.structuredMeasurement.unit}
                              </span>
                            </div>
                            <div>
                              <span className="block font-mono text-[10px] uppercase text-inkMuted">
                                Measurement Date
                              </span>
                              <span className="font-semibold text-ink">
                                {qaAnalysis.structuredMeasurement.observedDate}
                              </span>
                            </div>
                            <div>
                              <span className="block font-mono text-[10px] uppercase text-inkMuted">
                                Reference Interval
                              </span>
                              <span className="font-semibold text-ink">
                                {qaAnalysis.structuredMeasurement.referenceRange ||
                                  "Not recorded"}
                              </span>
                            </div>
                          </div>

                          <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
                            <div>
                              <span className="font-semibold">Source Evidence:</span>{" "}
                              {qaAnalysis.structuredMeasurement.documentTitle} · Page{" "}
                              {qaAnalysis.structuredMeasurement.pageNumber}
                              <p className="mt-0.5 font-mono text-[11px] text-inkMuted">
                                &ldquo;{qaAnalysis.structuredMeasurement.sourceSnippet}&rdquo;
                              </p>
                            </div>
                            <button
                              type="button"
                              onClick={() =>
                                void openSourceDocument(
                                  qaAnalysis.structuredMeasurement!.documentId,
                                  qaAnalysis.structuredMeasurement!.pageNumber,
                                  qaAnalysis.structuredMeasurement!.sourceSnippet
                                )
                              }
                              className="medras-btn-primary inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold"
                            >
                              <Eye className="h-3.5 w-3.5" /> Inspect Highlighted Page
                            </button>
                          </div>

                          {qaAnalysis.structuredMeasurement.historicalResults.length > 1 && (
                            <div className="mt-4 border-t border-ink/10 pt-3">
                              <p className="font-mono text-[10px] font-bold uppercase text-inkMuted">
                                Historical Results ({qaAnalysis.structuredMeasurement.historicalResults.length})
                              </p>
                              <div className="mt-2 space-y-1.5">
                                {qaAnalysis.structuredMeasurement.historicalResults.map((h) => (
                                  <div
                                    key={h.observationId}
                                    className="flex flex-wrap items-center justify-between gap-2 rounded-control bg-surface px-3 py-2"
                                  >
                                    <span>
                                      <strong>{formatClinicalDate(h.date)}</strong> · {h.valueText} {h.unit}
                                      {h.referenceRange ? ` (Ref: ${h.referenceRange})` : ""}
                                    </span>
                                    <button
                                      type="button"
                                      onClick={() =>
                                        void openSourceDocument(
                                          h.documentId,
                                          h.page,
                                          h.valueText
                                        )
                                      }
                                      className="font-semibold text-electric underline"
                                    >
                                      {h.documentTitle.slice(0, 22)} · p.{h.page}
                                    </button>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>
                      ) : (
                        <p className="text-base font-semibold leading-relaxed text-ink">
                          {qaAnalysis &&
                          (qaAnalysis.outcomeKind === "absent_from_records" ||
                            qaAnalysis.outcomeKind === "processing_incomplete" ||
                            qaAnalysis.outcomeKind === "ambiguous_terminology" ||
                            qaAnalysis.outcomeKind === "system_error")
                            ? qaAnalysis.statusExplanation
                            : lastQueryResult?.answer}
                        </p>
                      )}

                      {qaAnalysis && qaAnalysis.ambiguityChoices.length > 0 && (
                        <div className="flex flex-wrap gap-2">
                          {qaAnalysis.ambiguityChoices.map((ch) => (
                            <button
                              key={ch.metric}
                              type="button"
                              onClick={() => {
                                setTranscriptInput(ch.prompt);
                                void submitVoiceOrTextQuery(ch.prompt);
                              }}
                              className="medras-btn pastel-surface bg-powderBlue px-3.5 py-1.5 text-xs font-semibold text-[#17191F]"
                            >
                              {ch.label}
                            </button>
                          ))}
                        </div>
                      )}

                      {qaAnalysis?.outcomeKind === "processing_incomplete" && (
                        <div className="flex flex-wrap gap-2">
                          <button
                            type="button"
                            onClick={() => setActiveTab("vault")}
                            className="medras-btn pastel-surface bg-sunYellow px-4 py-1.5 text-xs font-bold text-[#17191F]"
                          >
                            Open Health Vault to Inspect OCR
                          </button>
                        </div>
                      )}
                    </div>
                  )}

                  {lastQueryResult && lastQueryResult.unresolved_uncertainties.length > 0 && (
                    <div className="pastel-surface mt-4 rounded-control bg-peach/75 p-3.5 text-xs text-[#17191F]">
                      <p className="font-bold">
                        <AlertTriangle className="mr-1.5 inline h-4 w-4 text-amber-800" />
                        Needs Review / Uncertainties:
                      </p>
                      <ul className="mt-1.5 list-disc pl-5">
                        {lastQueryResult.unresolved_uncertainties.map((u, idx) => (
                          <li key={idx}>{u}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {lastQueryResult && lastQueryResult.citations.length > 0 && (
                    <div className="mt-5">
                      <p className="text-xs font-bold uppercase tracking-wider text-inkMuted">
                        Verified Source Citations (Click to Open Original Page)
                      </p>
                      <div className="mt-2.5 grid gap-2.5 sm:grid-cols-2">
                        {lastQueryResult.citations.map((cit, idx) => (
                          <button
                            key={idx}
                            type="button"
                            onClick={() =>
                              void openSourceDocument(cit.document_id, cit.page, cit.snippet)
                            }
                            className="medras-card-sm bg-ivory/85 p-3.5 text-left text-xs transition-colors hover:border-electric/45"
                          >
                            <div className="font-bold text-electric">
                              {cit.document_title} · Page {cit.page}
                            </div>
                            <p className="mt-1 line-clamp-2 text-inkMuted">&ldquo;{cit.snippet}&rdquo;</p>
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  {pendingAction && (
                    <div className="medras-card-sm pastel-surface mt-5 bg-powderBlue/70 p-4 text-[#17191F]">
                      <p className="text-xs font-bold uppercase text-electric">
                        {pendingAction.date_ambiguous
                          ? "Clarification & Confirmation Required"
                          : "Confirm Before Saving to Care Plan"}
                      </p>
                      <p className="mt-1 text-sm font-bold">
                        {pendingAction.title} — {formatClinicalDate(pendingAction.scheduled_at)}
                      </p>
                      {pendingAction.ambiguity_prompt && (
                        <p className="mt-1 text-xs font-medium text-amber-900">
                          {pendingAction.ambiguity_prompt}
                        </p>
                      )}
                      {pendingAction.date_ambiguous && (
                        <div className="mt-2.5 flex flex-wrap items-center gap-2">
                          <input
                            type="text"
                            aria-label="Clarify appointment date or time"
                            value={clarifiedTimeInput}
                            onChange={(e) => setClarifiedTimeInput(e.target.value)}
                            className="rounded-control border border-ink/20 bg-white px-3 py-1.5 font-mono text-xs"
                          />
                          {pendingAction.scheduled_at &&
                            !pendingAction.scheduled_at.includes("T") && (
                              <button
                                type="button"
                                onClick={() =>
                                  setClarifiedTimeInput(
                                    `${pendingAction.scheduled_at}T10:00:00+05:30`
                                  )
                                }
                                className="medras-btn bg-white px-3 py-1.5 text-[11px] font-semibold"
                              >
                                Specify 10:00 AM IST
                              </button>
                            )}
                        </div>
                      )}
                      <div className="mt-3 flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            void confirmPendingAction(
                              pendingAction.id,
                              true,
                              false,
                              clarifiedTimeInput || undefined,
                              clarifiedTimeInput ? !clarifiedTimeInput.includes("T") : undefined
                            )
                          }
                          className="medras-btn-primary px-4 py-1.5 text-xs font-semibold"
                        >
                          Yes, Add to Local Calendar
                        </button>
                        <button
                          type="button"
                          onClick={() => void confirmPendingAction(pendingAction.id, false)}
                          className="medras-btn bg-white px-4 py-1.5 text-xs font-semibold"
                        >
                          Cancel (Do Not Add)
                        </button>
                      </div>
                    </div>
                  )}

                  {qaAnalysis && qaAnalysis.followUpSuggestions.length > 0 && (
                    <div className="mt-5 border-t border-ink/10 pt-3.5">
                      <p className="text-[10px] font-bold uppercase tracking-wider text-inkMuted">
                        Continue Asking About Your Records
                      </p>
                      <div className="mt-2 flex flex-wrap gap-2">
                        {qaAnalysis.followUpSuggestions.map((chip) => (
                          <button
                            key={chip.prompt}
                            type="button"
                            onClick={() => {
                              setTranscriptInput(chip.prompt);
                              void submitVoiceOrTextQuery(chip.prompt);
                            }}
                            className="medras-btn bg-ivory px-3 py-1.5 text-[11px] font-semibold text-ink hover:border-electric/45"
                          >
                            {chip.label}
                          </button>
                        ))}
                        <button
                          type="button"
                          onClick={() => setActiveTab("health")}
                          className="medras-btn inline-flex items-center gap-1 bg-mint/70 px-3 py-1.5 text-[11px] font-semibold text-[#087F78]"
                        >
                          View Lab Trends
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setActiveTab("care");
                            setCareSubSection("teachback");
                          }}
                          className="medras-btn inline-flex items-center gap-1 bg-lilac/70 px-3 py-1.5 text-[11px] font-semibold text-[#17191F]"
                        >
                          Practice Teach-Back
                        </button>
                      </div>
                    </div>
                  )}

                  {lastQueryResult && (
                    <p className="mt-4 text-[11px] text-inkMuted">{lastQueryResult.safety_notice}</p>
                  )}
                </div>
              )}

              {/* Optional Guided Demo Checklist (hidden from normal patients unless toggled) */}
              {showGuidedDemo && (
                <GuidedJourneyStrip
                  milestones={milestones}
                  defaultOpen={true}
                  onActionPrompt={(p) => {
                    setTranscriptInput(p);
                    void submitVoiceOrTextQuery(p);
                  }}
                  onJumpTab={(t) => {
                    if (t === "vault") setActiveTab("vault");
                    else if (t === "timeline") setActiveTab("health");
                    else if (t === "calendar") {
                      setActiveTab("care");
                      setCareSubSection("schedule");
                    } else if (t === "teachback") {
                      setActiveTab("care");
                      setCareSubSection("teachback");
                    }
                  }}
                />
              )}
            </div>
          )}

          {activeTab === "vault" && (
            <VaultSection
              documents={documents}
              profileId={profileId}
              docDetailsById={docDetailsById}
              ocrCapabilities={providers?.ocr.capabilities}
              uploading={uploading}
              uploadProgress={uploadProgress}
              onUploadFile={handleUploadFile}
              onLoadSyntheticDemo={handleLoadSyntheticDemo}
              onViewDocument={(id, page, snip) => void openSourceDocument(id, page, snip)}
              onDeleteDocument={handleDeleteDoc}
              onReprocessDocument={handleReprocessDocument}
              onVerifyObservation={handleVerifyObservation}
              onAskAboutDocument={handleAskAboutDocument}
              onSelectInlineDocument={(docId) => updateFocusedDocument(docId)}
            />
          )}

          {activeTab === "health" && (
            <TimelineSection
              timeline={timeline}
              comparisons={comparisons}
              medications={medications}
              graph={graph}
              force2D={force2DOrb}
              showGraphSection={true}
              onViewDocument={(id, page, snip) => void openSourceDocument(id, page, snip)}
              onPracticeTeachBack={() => {
                setActiveTab("care");
                setCareSubSection("teachback");
              }}
            />
          )}

          {activeTab === "care" && (
            <div className="space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <span className="inline-flex rounded-full bg-sunYellow px-3 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-[#17191F]">
                    Care Plan &amp; Household Safety
                  </span>
                  <h2 className="mt-1.5 text-2xl font-bold tracking-tight">
                    Schedule, Medicine Teach-Back &amp; Care Circle
                  </h2>
                </div>
                <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Care Plan sections">
                  {[
                    { id: "schedule", label: "Schedule & Calendar", icon: <CalendarCheck className="h-3.5 w-3.5" /> },
                    { id: "teachback", label: "Medicine Teach-Back", icon: <CheckCircle2 className="h-3.5 w-3.5" /> },
                    { id: "safety", label: "Family & Safety", icon: <Shield className="h-3.5 w-3.5" /> },
                  ].map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      role="tab"
                      aria-selected={careSubSection === item.id}
                      onClick={() => setCareSubSection(item.id as CareSubSection)}
                      className={`medras-btn inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold ${
                        careSubSection === item.id
                          ? "border-electric bg-electric text-white"
                          : "bg-surface text-ink"
                      }`}
                    >
                      {item.icon}
                      {item.label}
                    </button>
                  ))}
                </div>
              </div>

              {careSubSection === "schedule" && (
                <CalendarSection
                  tasks={tasks}
                  profileId={profileId}
                  googleConfigured={googleCfg}
                  googleStatusText={providers?.calendar.google_calendar.status}
                  offlineQueuedIds={offlineQueue.map((q) => q.taskId)}
                  onConfirmTask={(id, conf, syncG, sched, allDay) =>
                    confirmPendingAction(id, conf, syncG, sched, allDay)
                  }
                  onCreateTask={async (title, scheduledAt, allDay) => {
                    await apiFetch("/care-tasks", profileId, {
                      method: "POST",
                      body: JSON.stringify({ title, scheduled_at: scheduledAt, all_day: allDay }),
                    });
                    await refreshProfileData(profileId);
                  }}
                  onViewDocument={(id, page, snip) => void openSourceDocument(id, page, snip)}
                />
              )}

              {careSubSection === "teachback" && (
                <TeachBackSection
                  medications={medications}
                  language={language}
                  onRunTeachBack={async (
                    transcript,
                    medName,
                    instrId,
                    instructionConfirmed,
                    transcriptConfirmed
                  ) => {
                    const res = await apiFetch<TeachBackResult>("/teachback", profileId, {
                      method: "POST",
                      body: JSON.stringify({
                        spoken_transcript: transcript,
                        instruction_confirmed: instructionConfirmed,
                        transcript_confirmed: transcriptConfirmed,
                        medication_name: medName,
                        instruction_id: instrId,
                        language,
                      }),
                    });
                    if (res.status === "mismatch") {
                      setMilestones((p) => ({ ...p, teachbackMismatchSeen: true }));
                    }
                    if (res.status === "matched") {
                      setMilestones((p) => ({ ...p, teachbackCorrected: true }));
                    }
                    return res;
                  }}
                  onStartVoiceCapture={(cb) => void startLiveMicrophone(cb)}
                  onSpeakText={(txt, langCode, preformatted) =>
                    void speakText(txt, langCode, { preformatted })
                  }
                  onViewDocument={(id, page, snip) => void openSourceDocument(id, page, snip)}
                />
              )}

              {careSubSection === "safety" && (
                <CareCircleAndSafetySection
                  profiles={profiles}
                  activeProfileId={profileId}
                  consentGrants={consentGrants}
                  auditLog={auditLog}
                  onSwitchProfile={handleSwitchProfile}
                  onUpdateConsent={async (grantee, scope, granted) => {
                    await apiFetch(`/profiles/${profileId}/consent`, profileId, {
                      method: "POST",
                      body: JSON.stringify({
                        grantee_profile_id: grantee,
                        scope,
                        granted,
                      }),
                    });
                    await refreshProfileData(profileId);
                  }}
                  onTestIsolation={async () => {
                    try {
                      await apiFetch("/observations?profile=DEMO-001", "DEMO-002");
                      return "Unexpected: cross-profile access was permitted (check consent grants).";
                    } catch (err) {
                      return `Verified Isolation (403 Blocked): ${
                        err instanceof Error ? err.message : "Access denied"
                      }`;
                    }
                  }}
                  onScreenMessage={(text) =>
                    apiFetch<ShieldResult>("/shield/screen", profileId, {
                      method: "POST",
                      body: JSON.stringify({ message_text: text, language }),
                    })
                  }
                  onChangeReachCoords={async (lat, lon) => {
                    const facs = await apiFetch<FacilityData>(
                      `/reach/facilities?lat=${lat}&lon=${lon}`,
                      profileId
                    );
                    setFacilities(facs);
                  }}
                  billAudit={billAudit}
                  passport={passport}
                  facilities={facilities}
                  pinnedSnapshot={pinnedSnapshot}
                  onPinPassportOffline={handlePinPassport}
                  onClearOfflineSnapshot={() => {
                    clearAllOfflineData(profileId);
                    setPinnedSnapshot(null);
                    setOfflineQueue([]);
                  }}
                />
              )}
            </div>
          )}

          {activeTab === "assurance" && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <button
                  type="button"
                  onClick={() => setActiveTab("voice")}
                  className="medras-btn bg-surface px-3.5 py-1.5 text-xs font-semibold"
                >
                  ← Back to Consumer Workspace
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab("providers")}
                  className="text-xs font-semibold text-electric underline"
                >
                  Open System Diagnostics →
                </button>
              </div>
              <AssuranceDashboard />
            </div>
          )}

          {activeTab === "providers" && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <button
                  type="button"
                  onClick={() => setActiveTab("voice")}
                  className="medras-btn bg-surface px-3.5 py-1.5 text-xs font-semibold"
                >
                  ← Back to Consumer Workspace
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab("assurance")}
                  className="text-xs font-semibold text-electric underline"
                >
                  Open Release Assurance Dashboard →
                </button>
              </div>
              <ProviderStatusSection
                health={health}
                providers={providers}
                online={online}
                speechRecognitionSupported={speechRecSupported}
                speechSynthesisSupported={speechSynthSupported}
                swRegistered={swRegistered}
                offlineQueue={offlineQueue}
                pinnedSnapshot={pinnedSnapshot}
                onSyncOfflineQueue={replayOfflineQueue}
                onOpenVoiceStudio={() => setShowVoiceStudio(true)}
              />
            </div>
          )}

          {/* Discreet Developer Telemetry Utility Strip (Separated from Patient Nav) */}
          <footer className="mt-12 flex flex-wrap items-center justify-between gap-2 border-t border-ink/10 pt-4 text-[11px] text-inkMuted">
            <span>MEDRAS AI · Experimental synthetic prototype by Riven</span>
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={() => setActiveTab("assurance")}
                className="font-mono font-medium hover:text-electric underline decoration-ink/25"
              >
                Developer · Release Assurance
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("providers")}
                className="font-mono font-medium hover:text-electric underline decoration-ink/25"
              >
                Provider Diagnostics
              </button>
            </div>
          </footer>
        </main>
      </div>

      {/* Accessible 5-Section Mobile Bottom Navigation */}
      <nav
        aria-label="Mobile navigation"
        className="fixed bottom-0 left-0 right-0 z-40 border-t border-ink/15 bg-ivory/95 backdrop-blur-md lg:hidden"
      >
        <div className="grid grid-cols-5 items-center gap-1 px-2 py-1.5 pb-[calc(8px+env(safe-area-inset-bottom))]">
          {navItems.map((item) => {
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveTab(item.id)}
                className={`flex min-h-[48px] flex-col items-center justify-center rounded-control px-1 py-1 text-[10px] font-semibold transition-colors ${
                  active ? "bg-electric text-white" : "text-inkMuted"
                }`}
              >
                {item.icon}
                <span className="mt-1 truncate">{item.shortLabel}</span>
              </button>
            );
          })}
        </div>
      </nav>

      {/* Emergency Passport Modal */}
      {showPassportModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#11161D]/65 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-label="Emergency Health Passport"
        >
          <div className="medras-card pastel-surface w-full max-w-lg bg-peach/90 p-6 text-[#17191F]">
            <div className="flex items-center justify-between border-b border-ink/15 pb-3">
              <h2 className="flex items-center gap-2 text-lg font-bold">
                <Activity className="h-5 w-5 text-red-700" /> Emergency Health Passport
              </h2>
              <button
                type="button"
                onClick={() => setShowPassportModal(false)}
                aria-label="Close emergency passport"
                className="medras-btn bg-white p-1.5 text-[#17191F]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {passport ? (
              <div className="mt-4 space-y-2.5 text-xs">
                <p>
                  <strong>Profile:</strong> {activeProfileLabel}
                </p>
                <p>
                  <strong>Blood Group:</strong> {passport.blood_group || "Not recorded"}
                </p>
                <p>
                  <strong>Allergies:</strong>{" "}
                  {passport.allergies.length > 0 ? passport.allergies.join(", ") : "None recorded"}
                </p>
                <p>
                  <strong>Medications:</strong>{" "}
                  {passport.active_medications.map((m) => m.medication_name).join(", ") || "None"}
                </p>
                <p>
                  <strong>Emergency Contact:</strong> {passport.emergency_contact?.name || "N/A"} (
                  {passport.emergency_contact?.phone || "N/A"})
                </p>
                <p className="rounded-control bg-red-50 p-3 font-semibold text-red-950">
                  {passport.emergency_notice}
                </p>
                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={handlePinPassport}
                    className="medras-btn-primary px-4 py-2 text-xs font-semibold"
                  >
                    {pinnedSnapshot ? "Update Tab Copy" : "Keep in This Tab"}
                  </button>
                </div>
              </div>
            ) : (
              <p className="mt-3 text-xs">Passport loading…</p>
            )}
          </div>
        </div>
      )}

      <VoiceStudio
        open={showVoiceStudio}
        onClose={() => setShowVoiceStudio(false)}
        language={language}
        onLanguageChange={setLanguage}
        prefs={voicePrefs}
        onUpdatePrefs={handleUpdateVoicePrefs}
        onResetPrefs={handleResetVoicePrefs}
        providers={providers}
        browserVoices={browserVoices}
        onRefreshVoices={handleRefreshVoices}
        telemetry={playbackTelemetry}
        onPreviewSpeech={({ text, language: previewLanguage, pace, voiceOverride }) =>
          speakText(text, previewLanguage, {
            rateOverride: pace,
            voiceOverride,
          })
        }
        onStopSpeech={stopAllSpeech}
      />

      {/* Clickable Document Page Provenance Modal */}
      <SourceViewerModal
        key={sourceDetail?.detail.document_id || "none"}
        detail={sourceDetail?.detail ?? null}
        profileId={profileId}
        initialPage={sourceDetail?.page ?? 1}
        highlightSnippet={sourceDetail?.snippet}
        ocrCapabilities={providers?.ocr.capabilities}
        onVerifyObservation={handleVerifyObservation}
        onReprocessDocument={handleReprocessDocument}
        onAskAboutDocument={handleAskAboutDocument}
        onClose={() => setSourceDetail(null)}
      />
    </div>
  );
}

export default function AppWorkspacePage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-ivory text-sm font-bold text-ink">
          Loading MEDRAS AI Workspace…
        </div>
      }
    >
      <WorkspaceInner />
    </Suspense>
  );
}
