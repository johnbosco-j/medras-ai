export type { VoiceState } from "@/components/VoiceOrb3D";

export type SupportedLanguage = "ta" | "en" | "hi";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export interface Profile {
  id: string;
  display_name: string;
  preferred_language: string;
  is_synthetic: boolean;
  voice_consent_granted: boolean;
  blood_group?: string | null;
  emergency_contact_name?: string | null;
  emergency_contact_phone?: string | null;
  allergies: string[];
  conditions: string[];
}

export interface ConsentGrantItem {
  id: string;
  grantee_profile_id: string;
  scope: string;
  active: boolean;
  updated_at: string;
}

export interface AuditEventItem {
  id: string;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  outcome: string;
  details_redacted: string;
  created_at: string;
}

export interface Citation {
  document_id: string;
  document_title: string;
  page: number;
  snippet: string;
  confidence: number;
}

export interface ObservationItem {
  id: string;
  document_id: string;
  page_number: number;
  metric_name: string;
  canonical_metric: string;
  value_numeric: number | null;
  value_text: string;
  unit?: string | null;
  reference_range?: string | null;
  status_flag: string;
  observed_date?: string | null;
  report_date?: string | null;
  confidence: number;
  needs_review: boolean;
  verified?: boolean;
  verified_at?: string | null;
  verification_status?: string;
  extraction_engine?: string;
  qualitative_value?: string | null;
  operator_symbol?: string | null;
  normalized_unit?: string | null;
  source_snippet: string;
  bbox?:
    | [number, number, number, number]
    | { x: number; y: number; width: number; height: number }
    | null;
}

export interface ObservationsPayload {
  patient_id?: string;
  observations: ObservationItem[];
  medications: MedicationItem[];
  comparisons: ComparisonItem[];
}

export interface MedicationItem {
  id: string;
  document_id: string;
  page_number: number;
  medication_name: string;
  strength?: string | null;
  dosage_instruction: string;
  timing_rule?: string | null;
  frequency?: string | null;
  prescribed_date?: string | null;
  confidence?: number;
  needs_review?: boolean;
  conflict_with_id?: string | null;
  source_snippet: string;
}

export interface ComparisonPoint {
  observation_id: string;
  document_id: string;
  document_title: string;
  page: number;
  date: string;
  value_numeric: number | null;
  value_text: string;
  unit: string;
  reference_range?: string | null;
  status_flag: string;
  needs_review: boolean;
}

export interface ComparisonItem {
  canonical_metric: string;
  unit?: string | null;
  compatible: boolean;
  note: string;
  points: ComparisonPoint[];
  delta?: number | null;
}

export interface CareTask {
  id: string;
  document_id?: string | null;
  page_number: number;
  task_type: string;
  title: string;
  generic_title: string;
  description?: string | null;
  scheduled_at?: string | null;
  all_day: boolean;
  timezone: string;
  date_ambiguous: boolean;
  ambiguity_prompt?: string | null;
  status: string;
  idempotency_key?: string | null;
  google_sync_status: string;
  google_event_id?: string | null;
  source_snippet: string;
}

export interface ActionConfirmResponse {
  task: CareTask;
  executed: boolean;
  idempotent_replay: boolean;
  local_calendar_saved: boolean;
  ics_download_url?: string | null;
  google_sync: {
    status?: string;
    synced?: boolean;
    reason?: string;
    event_id?: string | null;
  };
  message: string;
}

export interface QueryResponse {
  answer: string;
  spoken_summary: string;
  speakable_answer?: string;
  speech_segments?: string[];
  pronunciation_terms?: string[];
  language: string;
  intent: string;
  grounded: boolean;
  session_id?: string;
  clarification_state?: string;
  critical_facts?: Array<Record<string, unknown>>;
  suggested_actions?: Array<Record<string, unknown>>;
  citations: Citation[];
  comparisons: ComparisonItem[];
  unresolved_uncertainties: string[];
  action_proposal?: CareTask | null;
  emergency_escalation: boolean;
  generation_mode?: string;
  document_id?: string | null;
  safety_notice: string;
}

export interface DocumentItem {
  document_id: string;
  patient_id: string;
  title: string;
  original_filename: string;
  document_type: string;
  facility?: string | null;
  document_date?: string | null;
  page_count: number;
  status: string;
  overall_confidence: number;
  injection_detected: boolean;
  created_at: string;
  processing_progress?: number;
  extracted_field_count?: number;
  search_ready?: boolean;
  verified?: boolean;
  is_synthetic?: boolean;
  origin?: string;
  error_message?: string | null;
}

export function getFriendlyProfileLabel(profile: Profile | null | undefined, index?: number): string {
  if (!profile) return "Primary Patient Session";
  const rawName = (profile.display_name || "").trim();
  if (rawName) {
    return rawName
      .replace(/·\s*Synthetic$/i, "(Synthetic Demo)")
      .trim();
  }
  if (profile.id === "DEMO-001") return "Demo Patient One (Primary)";
  if (profile.id === "DEMO-002") return "Demo Patient Two";
  if (profile.id === "CAREGIVER-001") return "Family Caregiver";
  return typeof index === "number" ? `Session Profile ${index + 1}` : "Authorized Session";
}

export function formatClinicalDate(raw?: string | null): string {
  if (!raw) return "Date not recorded";
  const trimmed = raw.trim();
  if (!trimmed) return "Date not recorded";
  const parsed = new Date(trimmed);
  if (Number.isNaN(parsed.getTime())) return trimmed;
  const hasTime = trimmed.includes("T") && !trimmed.endsWith("T00:00:00");
  if (!hasTime) {
    return parsed.toLocaleDateString("en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  }
  return (
    parsed.toLocaleString("en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
      timeZone: "Asia/Kolkata",
    }) + " IST"
  );
}

export function sanitizeConsumerText(raw?: string | null): string {
  if (!raw) return "";
  return raw
    .replace(/\bdemo-[a-f0-9]{12,}\b/gi, "active session")
    .replace(/\bHTTP\s+\d{3}\b/g, "service notice")
    .replace(/unclear_query|missing_evidence/gi, "no matching record found")
    .trim();
}

export interface DocumentUploadResponse {
  document_id: string;
  patient_id: string;
  title: string;
  document_type: string;
  status: string;
  processing_stage?: string;
  index_status?: string;
  page_count: number;
  overall_confidence: number;
  is_duplicate: boolean;
  injection_detected: boolean;
  injection_flags: string[];
  low_confidence_fields: string[];
  quality_flags?: string[];
  quality_suggestions?: string[];
  extracted_observations: number;
  extracted_medications: number;
  proposed_tasks: number;
  bill_items: number;
}

export interface DocumentDetail {
  document_id: string;
  patient_id: string;
  title: string;
  original_filename: string;
  document_type: string;
  facility?: string | null;
  document_date?: string | null;
  status: string;
  processing_stage?: string;
  index_status?: string;
  extraction_version?: string;
  page_count: number;
  overall_confidence: number;
  low_confidence_fields: string[];
  quality_flags?: string[];
  quality_suggestions?: string[];
  injection_detected: boolean;
  injection_flags: string[];
  pages: Array<{
    page_number: number;
    raw_text: string;
    ocr_engine: string;
    confidence: number;
    preview_url: string;
    width?: number;
    height?: number;
    has_embedded_text?: boolean;
    has_images?: boolean;
    is_mixed_page?: boolean;
    ocr_details?: Record<string, unknown>;
  }>;
  observations?: ObservationItem[];
  medications?: MedicationItem[];
  tasks?: CareTask[];
  extraction_runs?: Array<{
    id: string;
    run_version: string;
    engine_summary: string;
    status: string;
    processing_stage: string;
    pages_processed: number;
    observations_extracted: number;
    overall_confidence: number;
  }>;
}

export interface TeachBackResult {
  status: string;
  instruction_id?: string | null;
  medication_name?: string | null;
  expected_instruction: string;
  patient_restatement: string;
  mismatches: string[];
  explanation: string;
  speakable_explanation?: string;
  next_prompt: string;
  requires_professional_review: boolean;
  citations: Citation[];
}

export interface GraphData {
  patient_id: string;
  nodes: Array<{
    id: string;
    kind: string;
    label: string;
    meta: Record<string, unknown>;
  }>;
  edges: Array<{
    source: string;
    target: string;
    relation: string;
  }>;
}

export interface ProviderVoiceOption {
  id: string;
  name?: string;
  label?: string;
  language?: string;
  gender?: string;
  model?: string;
  styles?: string[];
  style?: string;
}

export interface SpeechSynthesizeResponse {
  status: string;
  provider?: string;
  model?: string;
  speaker?: string;
  pace?: number;
  language?: string;
  audio_base64?: string | null;
  audio_url?: string | null;
  content_type?: string;
  sample_rate?: number;
  codec?: string;
  voice?: string;
  speakable_text?: string;
  speech_segments?: string[];
  pronunciation_terms?: string[];
  ttfa_ms?: number;
  total_ms?: number;
  message?: string;
}

export interface ProviderStatusPayload {
  keyless_ready: boolean;
  ocr: {
    available: boolean;
    engines: string[];
    tesseract_installed: boolean;
    tesseract_lang?: string;
    capabilities?: Record<string, unknown>;
  };
  retrieval: {
    mode: string;
    available: boolean;
  };
  speech: {
    backend_stt: {
      provider: string;
      model?: string;
      mode?: string;
      configured: boolean;
      status: string;
      supported_languages?: string[];
      keyterms_supported?: boolean;
    };
    backend_tts: {
      provider: string;
      preferred_model?: string;
      alternative_model?: string;
      configured: boolean;
      status: string;
      streaming_supported?: boolean;
      pace?: number;
      pace_range?: [number, number];
      supported_languages?: string[];
      voices?: ProviderVoiceOption[];
      supported_voices?: ProviderVoiceOption[];
      personas?: {
        "bulbul:v4-flash"?: Record<string, string[]>;
        "bulbul:v3"?: string[];
        [key: string]: unknown;
      };
      styles?: string[];
      default_voice?: string;
      sample_rate?: number;
      supported_sample_rates?: number[];
      codec?: string;
      supported_codecs?: string[];
      medical_dictionary_terms?: string[];
    };
    browser_speech_note?: string;
  };
  llm: {
    provider: string;
    configured: boolean;
    status: string;
    local_llm_enabled?: boolean;
  };
  calendar: {
    local_calendar: { available: boolean; timezone: string };
    ics_export: { available: boolean };
    google_calendar: { configured: boolean; status: string };
  };
}

export interface HealthPayload {
  status: string;
  app: string;
  version: string;
  demo_mode: boolean;
  database: string;
  timestamp: string;
}

export function proxyAssetUrl(path: string): string {
  const cleanPath = path.startsWith("/") ? path.slice(1) : path;
  return `/api/proxy/${cleanPath}`;
}

let sessionReady: Promise<string> | undefined;

export function ensureBrowserSession(): Promise<string> {
  sessionReady ??= fetch("/api/proxy/auth/session", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: "{}",
    cache: "no-store",
  }).then((response) => {
    if (!response.ok) throw new ApiError("Could not open an isolated demo session.", response.status);
    return response.json() as Promise<{ profile_id?: unknown }>;
  }).then((session) => {
    if (typeof session.profile_id !== "string" || !session.profile_id) {
      throw new ApiError("The isolated demo session returned no profile.", 502);
    }
    return session.profile_id;
  }).catch((error) => {
    sessionReady = undefined;
    throw error;
  });
  return sessionReady;
}

export async function apiFetch<T>(
  path: string,
  profileId: string,
  init?: RequestInit
): Promise<T> {
  const cleanPath = path.startsWith("/") ? path.slice(1) : path;
  if (!["health", "providers/status", "reach/facilities"].includes(cleanPath.split("?")[0])) {
    await ensureBrowserSession();
  }
  const headers = new Headers(init?.headers || {});
  headers.set("X-Profile-ID", profileId);
  if (init?.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`/api/proxy/${cleanPath}`, {
    ...init,
    headers,
  });
  if (!res.ok) {
    if (res.status === 401) sessionReady = undefined;
    const errText = await res.text();
    let msg = errText;
    try {
      const parsed = JSON.parse(errText);
      msg = parsed.detail || errText;
    } catch {
      // keep raw text
    }
    throw new ApiError(msg || `HTTP ${res.status}`, res.status);
  }
  return res.json() as Promise<T>;
}

export async function apiFetchBlob(path: string, profileId: string): Promise<Blob> {
  await ensureBrowserSession();
  const res = await fetch(proxyAssetUrl(path), {
    headers: { "X-Profile-ID": profileId },
    cache: "no-store",
  });
  if (!res.ok) {
    const errText = await res.text().catch(() => "");
    throw new ApiError(errText || `HTTP ${res.status}`, res.status);
  }
  return res.blob();
}

export async function apiUploadDocument(
  file: File,
  profileId: string,
  onProgress?: (percent: number) => void
): Promise<DocumentUploadResponse> {
  await ensureBrowserSession();
  return new Promise((resolve, reject) => {
    const form = new FormData();
    form.append("file", file);
    form.append("profile_id", profileId);

    if (typeof XMLHttpRequest === "undefined") {
      apiFetch<DocumentUploadResponse>("/documents", profileId, {
        method: "POST",
        body: form,
      })
        .then(resolve)
        .catch(reject);
      return;
    }

    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/proxy/documents");
    xhr.setRequestHeader("X-Profile-ID", profileId);

    xhr.upload.onprogress = (ev) => {
      if (ev.lengthComputable && onProgress) {
        onProgress(Math.min(95, Math.round((ev.loaded / ev.total) * 100)));
      }
    };

    xhr.onload = () => {
      if (onProgress) onProgress(100);
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as DocumentUploadResponse);
        } catch {
          reject(new ApiError("Invalid JSON response from server", xhr.status));
        }
      } else {
        let msg = xhr.responseText;
        try {
          const parsed = JSON.parse(xhr.responseText);
          msg = parsed.detail || xhr.responseText;
        } catch {
          // keep raw
        }
        reject(new ApiError(msg || `Upload failed (${xhr.status})`, xhr.status));
      }
    };

    xhr.onerror = () => reject(new ApiError("Network error during upload.", 0));
    xhr.send(form);
  });
}
