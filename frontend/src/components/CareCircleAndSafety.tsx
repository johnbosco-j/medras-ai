"use client";

import React, { useState } from "react";
import {
  Activity,
  CheckCircle2,
  Database,
  Lock,
  MapPin,
  Pin,
  ReceiptText,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  UserCheck,
  Users,
  Wifi,
  WifiOff,
} from "lucide-react";
import {
  AuditEventItem,
  ConsentGrantItem,
  HealthPayload,
  Profile,
  ProviderStatusPayload,
  formatClinicalDate,
  getFriendlyProfileLabel,
  sanitizeConsumerText,
} from "@/lib/api";
import { PinnedPassportSnapshot, QueuedActionItem } from "@/lib/offlineVault";

export interface ShieldResult {
  risk_level: string;
  language: string;
  detected_urls: string[];
  indicators: string[];
  injection_detected: boolean;
  explanation: string;
  guidance: string[];
  links_opened: boolean;
}

export interface BillAuditData {
  items: Array<{
    id: string;
    description: string;
    quantity: number;
    unit_price: number;
    line_total: number;
    is_duplicate_candidate: boolean;
    arithmetic_mismatch: boolean;
  }>;
  audit: {
    computed_sum?: number;
    stated_total?: number | null;
    needs_review: boolean;
    notice: string;
  };
}

export interface PassportData {
  patient_id: string;
  display_name: string;
  blood_group?: string;
  allergies: string[];
  recorded_conditions: string[];
  active_medications: Array<{
    medication_name: string;
    strength?: string | null;
    instruction: string;
  }>;
  emergency_contact?: { name?: string | null; phone?: string | null };
  generated_at?: string;
  emergency_notice: string;
}

export interface FacilityData {
  facilities: Array<{
    id: string;
    name: string;
    type: string;
    distance_km: number;
    languages: string[];
    wheelchair_accessible: boolean;
  }>;
  notice: string;
}

interface CareCircleAndSafetyProps {
  profiles: Profile[];
  activeProfileId: string;
  consentGrants: ConsentGrantItem[];
  auditLog: AuditEventItem[];
  onSwitchProfile: (id: string) => void;
  onUpdateConsent: (granteeId: string, scope: string, granted: boolean) => Promise<void>;
  onTestIsolation: () => Promise<string>;
  onScreenMessage: (text: string) => Promise<ShieldResult>;
  onChangeReachCoords: (lat: number, lon: number) => Promise<void>;
  billAudit: BillAuditData | null;
  passport: PassportData | null;
  facilities: FacilityData | null;
  pinnedSnapshot: PinnedPassportSnapshot | null;
  onPinPassportOffline: () => void;
  onClearOfflineSnapshot: () => void;
}

export function CareCircleAndSafetySection({
  profiles,
  activeProfileId,
  consentGrants,
  auditLog,
  onSwitchProfile,
  onUpdateConsent,
  onTestIsolation,
  onScreenMessage,
  onChangeReachCoords,
  billAudit,
  passport,
  facilities,
  pinnedSnapshot,
  onPinPassportOffline,
  onClearOfflineSnapshot,
}: CareCircleAndSafetyProps) {
  const [smsText, setSmsText] = useState("");
  const [shieldRes, setShieldRes] = useState<ShieldResult | null>(null);
  const [consentMsg, setConsentMsg] = useState<string | null>(null);
  const [isolationCheckMsg, setIsolationCheckMsg] = useState<string | null>(null);
  const [selectedScope, setSelectedScope] = useState("read_docs");

  const activeProfile = profiles.find((p) => p.id === activeProfileId);
  const activeLabel = getFriendlyProfileLabel(activeProfile);

  const labelForProfileId = (id: string): string => {
    const match = profiles.find((p) => p.id === id);
    if (match) return getFriendlyProfileLabel(match);
    if (id.includes("CAREGIVER")) return "Family Caregiver";
    if (id.startsWith("DEMO-")) return id.replace("DEMO-00", "Demo Patient ");
    return "Family Member";
  };

  const handleScreen = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!smsText.trim()) return;
    const res = await onScreenMessage(smsText);
    setShieldRes(res);
  };

  const handleConsent = async (granted: boolean) => {
    try {
      await onUpdateConsent("CAREGIVER-001", selectedScope, granted);
      setConsentMsg(
        granted
          ? `Granted Family Caregiver "${selectedScope}" access for ${activeLabel}.`
          : `Revoked Family Caregiver "${selectedScope}" access.`
      );
    } catch (err) {
      setConsentMsg(err instanceof Error ? err.message : "Consent update blocked.");
    }
  };

  return (
    <div className="space-y-6">
      {/* Care Circle & Isolation */}
      <div className="medras-card bg-surface p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="inline-flex rounded-full bg-lilac px-3 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-[#17191F]">
              Family Care Circle
            </span>
            <h2 className="mt-2 flex items-center gap-2 text-2xl font-bold tracking-tight">
              <Users className="h-5 w-5 text-electric" /> Care Circle Profiles &amp; Consent
            </h2>
            <p className="mt-1 text-xs text-inkMuted">
              Patient records remain separated server-side. Switching profiles clears pending
              voice confirmations automatically.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {profiles.map((p, idx) => (
              <button
                key={p.id}
                type="button"
                onClick={() => onSwitchProfile(p.id)}
                className={`medras-btn px-3.5 py-2 text-xs font-semibold ${
                  p.id === activeProfileId
                    ? "border-electric bg-electric text-white"
                    : "bg-ivory text-ink"
                }`}
              >
                {getFriendlyProfileLabel(p, idx)}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-2.5">
          <select
            aria-label="Caregiver permission scope"
            value={selectedScope}
            onChange={(e) => setSelectedScope(e.target.value)}
            className="rounded-control border border-ink/15 bg-ivory px-3.5 py-2 text-xs font-semibold"
          >
            <option value="read_docs">Scope: read_docs</option>
            <option value="schedule_tasks">Scope: schedule_tasks</option>
            <option value="full_caregiver">Scope: full_caregiver</option>
          </select>
          <button
            type="button"
            onClick={() => void handleConsent(true)}
            className="medras-btn pastel-surface inline-flex items-center gap-1.5 bg-mint px-4 py-2 text-xs font-bold text-[#087F78]"
          >
            <UserCheck className="h-3.5 w-3.5" /> Grant Caregiver Consent
          </button>
          <button
            type="button"
            onClick={() => void handleConsent(false)}
            className="medras-btn pastel-surface bg-peach px-4 py-2 text-xs font-semibold"
          >
            Revoke Consent
          </button>
          <button
            type="button"
            onClick={() => void onTestIsolation().then(setIsolationCheckMsg)}
            className="medras-btn inline-flex items-center gap-1.5 bg-ivory px-4 py-2 text-xs font-semibold"
          >
            <Lock className="h-3.5 w-3.5 text-electric" /> Verify Cross-Profile Block
          </button>
        </div>

        {consentMsg && <p className="mt-3 text-xs font-semibold text-teal">{consentMsg}</p>}
        {isolationCheckMsg && (
          <p className="mt-3 rounded-control bg-ivory px-3.5 py-2 text-xs font-medium text-ink">
            {sanitizeConsumerText(isolationCheckMsg)}
          </p>
        )}

        {consentGrants.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2 text-[11px]">
            {consentGrants.map((g) => (
              <span
                key={g.id}
                className={`pastel-surface rounded-full px-3 py-1 font-semibold ${
                  g.active ? "bg-mint text-[#087F78]" : "bg-ivory text-inkMuted"
                }`}
              >
                {labelForProfileId(g.grantee_profile_id)} · {g.scope.replace("_", " ")}:{" "}
                {g.active ? "Active" : "Revoked"}
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Emergency Health Passport & Nearby Facilities */}
      <div className="grid gap-5 md:grid-cols-2">
        <div className="medras-card pastel-surface bg-peach/65 p-6 text-[#17191F]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="flex items-center gap-2 text-lg font-bold">
              <Activity className="h-5 w-5 text-red-700" /> Emergency Health Passport
            </h3>
            <div className="flex gap-1.5">
              <button
                type="button"
                onClick={onPinPassportOffline}
                className="medras-btn inline-flex items-center gap-1 bg-white px-3 py-1 text-[11px] font-semibold text-[#17191F]"
              >
                <Pin className="h-3 w-3 text-electric" /> {pinnedSnapshot ? "Update Tab Copy" : "Keep in This Tab"}
              </button>
              {pinnedSnapshot && (
                <button
                  type="button"
                  onClick={onClearOfflineSnapshot}
                  aria-label="Clear offline passport cache"
                  className="medras-btn bg-white px-2.5 py-1 text-[11px] font-semibold text-red-700"
                >
                  <Trash2 className="h-3 w-3" />
                </button>
              )}
            </div>
          </div>

          {passport ? (
            <div className="mt-4 space-y-2 text-xs">
              <p>
                <strong>Profile:</strong> {activeLabel}
              </p>
              <p>
                <strong>Blood Group:</strong> {passport.blood_group || "Not recorded"}
              </p>
              <p>
                <strong>Allergies:</strong>{" "}
                {passport.allergies.length > 0 ? passport.allergies.join(", ") : "None recorded"}
              </p>
              <p>
                <strong>Emergency Contact:</strong> {passport.emergency_contact?.name || "N/A"} (
                {passport.emergency_contact?.phone || "N/A"})
              </p>
              <p>
                <strong>Documented Medications ({passport.active_medications.length}):</strong>{" "}
                {passport.active_medications
                  .map((m) => `${m.medication_name} ${m.strength || ""}`.trim())
                  .join(", ") || "None uploaded"}
              </p>
              {pinnedSnapshot && (
                <p className="rounded-control bg-mint px-3 py-1.5 font-mono text-[11px] font-semibold">
                  Kept in this tab since{" "}
                  {formatClinicalDate(pinnedSnapshot.pinnedAt)}
                </p>
              )}
              <p className="rounded-control bg-red-50/90 p-2.5 font-semibold text-red-950">
                {passport.emergency_notice}
              </p>
            </div>
          ) : (
            <p className="mt-2 text-xs">Loading passport…</p>
          )}
        </div>

        <div className="medras-card pastel-surface bg-powderBlue/65 p-6 text-[#17191F]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="flex items-center gap-2 text-lg font-bold">
              <MapPin className="h-5 w-5 text-electric" /> Accessible Care Facilities
            </h3>
            <div className="flex gap-1.5 text-[11px]">
              <button
                type="button"
                onClick={() => void onChangeReachCoords(13.04, 80.25)}
                className="medras-btn bg-white px-3 py-1 font-semibold"
              >
                Chennai Central
              </button>
              <button
                type="button"
                onClick={() => void onChangeReachCoords(12.92, 80.1)}
                className="medras-btn bg-white px-3 py-1 font-semibold"
              >
                Tambaram
              </button>
            </div>
          </div>
          {facilities ? (
            <div className="mt-4 space-y-2 text-xs">
              {facilities.facilities.map((f) => (
                <div key={f.id} className="medras-card-sm bg-white/95 px-3.5 py-2.5">
                  <div className="flex items-center justify-between font-bold">
                    <span>{f.name}</span>
                    <span className="font-mono text-electric">{f.distance_km} km</span>
                  </div>
                  <p className="mt-0.5 text-[11px] text-[#17191F]/75">
                    {f.type} · {f.languages.join("/")} ·{" "}
                    {f.wheelchair_accessible ? "Wheelchair Accessible" : "Accessibility unverified"}
                  </p>
                </div>
              ))}
              <p className="text-[11px] text-[#17191F]/75">{facilities.notice}</p>
            </div>
          ) : (
            <p className="mt-2 text-xs">Loading directory…</p>
          )}
        </div>
      </div>

      {/* Scam Screener & Bill Check */}
      <div className="grid gap-5 md:grid-cols-2">
        <div className="medras-card bg-surface p-6">
          <h3 className="flex items-center gap-2 text-lg font-bold">
            <ShieldAlert className="h-5 w-5 text-teal" /> Healthcare Scam Screener
          </h3>
          <p className="mt-1 text-xs text-inkMuted">
            Detects payment coercion, KYC spoofing, or suspicious URLs safely without opening any link.
          </p>
          <form onSubmit={(e) => void handleScreen(e)} className="mt-3.5 space-y-2.5">
            <textarea
              rows={3}
              value={smsText}
              onChange={(e) => setSmsText(e.target.value)}
              placeholder="Paste suspicious SMS / WhatsApp payment or KYC claim text…"
              className="w-full rounded-control border border-ink/15 bg-ivory p-3 text-xs text-ink"
            />
            <div className="flex flex-wrap gap-2">
              <button
                type="submit"
                className="medras-btn-primary px-4 py-2 text-xs font-semibold"
              >
                Screen Message
              </button>
              <button
                type="button"
                onClick={() =>
                  setSmsText(
                    "Urgent: Ayushman Bharat KYC expired. Pay verification fee via UPI at https://claim.example.invalid"
                  )
                }
                className="medras-btn pastel-surface bg-sunYellow px-3.5 py-2 text-xs font-bold text-[#17191F]"
              >
                Insert Sample Scam Text
              </button>
            </div>
          </form>
          {shieldRes && (
            <div className="pastel-surface mt-3.5 rounded-control bg-peach p-3.5 text-xs">
              <p className="font-bold uppercase">
                Risk: {shieldRes.risk_level} (Links opened: {String(shieldRes.links_opened)})
              </p>
              <p className="mt-1">{shieldRes.explanation}</p>
            </div>
          )}
        </div>

        <div className="medras-card bg-surface p-6">
          <h3 className="flex items-center gap-2 text-lg font-bold">
            <ReceiptText className="h-5 w-5 text-electric" /> Deterministic Bill Arithmetic Audit
          </h3>
          {billAudit && billAudit.items.length > 0 ? (
            <div className="mt-3.5 space-y-3 text-xs">
              <div
                className={`pastel-surface rounded-control p-3 font-semibold ${
                  billAudit.audit.needs_review ? "bg-sunYellow/65" : "bg-mint/75"
                }`}
              >
                {billAudit.audit.notice}
              </div>
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-ink/15 text-[11px] uppercase tracking-wider text-inkMuted">
                    <th className="py-1.5">Item</th>
                    <th className="py-1.5">Qty×Rate</th>
                    <th className="py-1.5">Total</th>
                    <th className="py-1.5">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {billAudit.items.map((it) => (
                    <tr key={it.id} className="border-b border-ink/10 last:border-b-0">
                      <td className="py-1.5">{it.description}</td>
                      <td className="py-1.5 font-mono">
                        {it.quantity}×{it.unit_price}
                      </td>
                      <td className="py-1.5 font-mono">{it.line_total}</td>
                      <td className="py-1.5 font-semibold">
                        {it.arithmetic_mismatch
                          ? "Arithmetic mismatch"
                          : it.is_duplicate_candidate
                            ? "Repeated item"
                            : "OK"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="mt-3 text-xs text-inkMuted">
              Upload a hospital invoice in Health Vault to check line-item arithmetic and duplicate items.
            </p>
          )}
        </div>
      </div>

      {/* Zero-PHI Privacy Log */}
      <div className="medras-card bg-surface p-6">
        <h3 className="flex items-center gap-2 text-base font-bold">
          <Lock className="h-4 w-4 text-teal" /> Privacy Activity Log ({auditLog.length})
        </h3>
        <p className="mt-1 text-xs text-inkMuted">
          Redacted access audits for <strong>{activeLabel}</strong> without raw personal text.
        </p>
        {auditLog.length === 0 ? (
          <p className="mt-2.5 text-xs text-inkMuted">No activity entries recorded yet.</p>
        ) : (
          <div className="mt-3 max-h-52 overflow-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-ink/15 text-[11px] uppercase tracking-wider text-inkMuted">
                  <th className="py-1.5 pr-2 font-semibold">Time</th>
                  <th className="py-1.5 pr-2 font-semibold">Action</th>
                  <th className="py-1.5 pr-2 font-semibold">Outcome</th>
                  <th className="py-1.5 font-semibold">Summary</th>
                </tr>
              </thead>
              <tbody>
                {auditLog.map((a) => (
                  <tr key={a.id} className="border-b border-ink/10 last:border-b-0">
                    <td className="py-1.5 pr-2 text-inkMuted">{formatClinicalDate(a.created_at)}</td>
                    <td className="py-1.5 pr-2 font-semibold">{a.action.replace(/_/g, " ")}</td>
                    <td className="py-1.5 pr-2 uppercase">{a.outcome}</td>
                    <td className="py-1.5 font-mono text-[11px] text-inkMuted">
                      {sanitizeConsumerText(a.details_redacted)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

interface ProviderStatusSectionProps {
  health: HealthPayload | null;
  providers: ProviderStatusPayload | null;
  online: boolean;
  speechRecognitionSupported: boolean;
  speechSynthesisSupported: boolean;
  swRegistered: boolean;
  offlineQueue: QueuedActionItem[];
  pinnedSnapshot: PinnedPassportSnapshot | null;
  onSyncOfflineQueue: () => Promise<void>;
  onOpenVoiceStudio?: () => void;
}

export function ProviderStatusSection({
  health,
  providers,
  online,
  speechRecognitionSupported,
  speechSynthesisSupported,
  swRegistered,
  offlineQueue,
  pinnedSnapshot,
  onSyncOfflineQueue,
  onOpenVoiceStudio,
}: ProviderStatusSectionProps) {
  return (
    <div className="space-y-5">
      <div className="medras-card bg-[#11161D] p-6 text-[#FAFAE9]">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="h-5 w-5 text-mint" />
            <h2 className="text-xl font-bold">System, Voice Provider &amp; Offline Diagnostics</h2>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-lilac px-3 py-1 font-mono text-xs font-bold text-[#17191F]">
            {online ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
            {online ? "Browser Online" : "Browser Offline"}
          </span>
        </div>
        <p className="mt-1.5 text-xs text-[#FAFAE9]/80">
          Real backend capability telemetry, configured API status, and offline storage boundaries.
        </p>
      </div>

      <div className="medras-card bg-surface p-6 text-xs">
        <h3 className="flex items-center gap-2 text-sm font-bold">
          <Database className="h-4 w-4 text-electric" /> Local vs External Capability Matrix
        </h3>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left">
            <thead>
              <tr className="border-b border-ink/15 text-[11px] uppercase tracking-wider text-inkMuted">
                <th className="py-2 pr-3 font-semibold">Capability</th>
                <th className="py-2 pr-3 font-semibold">Scope</th>
                <th className="py-2 font-semibold">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink/10">
              <tr>
                <td className="py-2 pr-3 font-semibold">Static App Shell (PWA)</td>
                <td className="py-2 pr-3 text-inkMuted">Browser Service Worker</td>
                <td className="py-2">
                  {swRegistered ? "Registered (caches UI shell only)" : "Dev mode / pending production build"}
                </td>
              </tr>
              <tr>
                <td className="py-2 pr-3 font-semibold">Pinned Emergency Passport</td>
                <td className="py-2 pr-3 text-inkMuted">Explicit tab memory</td>
                <td className="py-2">
                  {pinnedSnapshot
                    ? `Kept since ${formatClinicalDate(pinnedSnapshot.pinnedAt)}`
                    : "Not pinned"}
                </td>
              </tr>
              <tr>
                <td className="py-2 pr-3 font-semibold">Local OCR, SQLite &amp; BM25 Retrieval</td>
                <td className="py-2 pr-3 text-inkMuted">Backend runtime</td>
                <td className="py-2">
                  {health?.database === "connected"
                    ? "Connected & Keyless Ready"
                    : "Backend unreachable"}
                </td>
              </tr>
              <tr>
                <td className="py-2 pr-3 font-semibold">Browser Web Speech STT / TTS</td>
                <td className="py-2 pr-3 text-inkMuted">Client browser</td>
                <td className="py-2">
                  STT: {speechRecognitionSupported ? "Available" : "Unsupported (text fallback active)"} ·{" "}
                  TTS: {speechSynthesisSupported ? "Available" : "Unsupported"}
                </td>
              </tr>
              <tr>
                <td className="py-2 pr-3 font-semibold">Neural Speech Synthesis (TTS)</td>
                <td className="py-2 pr-3 text-inkMuted">Sarvam vs Browser fallback</td>
                <td className="flex flex-wrap items-center gap-2 py-2">
                  <span>
                    {providers?.speech.backend_tts.configured
                      ? `Sarvam Neural (${providers.speech.backend_tts.preferred_model || "bulbul:v4-flash"})`
                      : `Browser Fallback (${providers?.speech.backend_tts.status || "key_not_set"})`}
                  </span>
                  {onOpenVoiceStudio && (
                    <button
                      type="button"
                      onClick={onOpenVoiceStudio}
                      className="rounded-full bg-lilac px-3 py-0.5 text-[11px] font-bold text-[#17191F]"
                    >
                      Open Voice Studio
                    </button>
                  )}
                </td>
              </tr>
              <tr>
                <td className="py-2 pr-3 font-semibold">Optional Cloud Integrations</td>
                <td className="py-2 pr-3 text-inkMuted">External keys</td>
                <td className="py-2">
                  STT: {providers?.speech.backend_stt.status || "unknown"} · LLM:{" "}
                  {providers?.llm.status || "unknown"} · Google Calendar:{" "}
                  {providers?.calendar.google_calendar.status || "unknown"}
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        {offlineQueue.length > 0 && (
          <div className="pastel-surface mt-4 flex flex-wrap items-center justify-between gap-2 rounded-control bg-sunYellow/65 p-3">
            <span className="font-bold">{offlineQueue.length} confirmed action(s) queued offline.</span>
            <button
              type="button"
              onClick={() => void onSyncOfflineQueue()}
              className="medras-btn-primary inline-flex items-center gap-1 px-3 py-1 text-xs font-semibold"
            >
              <CheckCircle2 className="h-3.5 w-3.5" /> Replay Queue Now
            </button>
          </div>
        )}
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <div className="medras-card bg-surface p-5 text-xs">
          <h3 className="text-sm font-bold">Backend Health (`/health`)</h3>
          <pre className="mt-2.5 max-h-64 overflow-auto rounded-control border border-ink/10 bg-ivory p-3 font-mono text-[11px]">
            {health ? JSON.stringify(health, null, 2) : "Loading health status…"}
          </pre>
        </div>

        <div className="medras-card bg-surface p-5 text-xs">
          <h3 className="text-sm font-bold">Provider Capability Matrix (`/providers/status`)</h3>
          <pre className="mt-2.5 max-h-64 overflow-auto rounded-control border border-ink/10 bg-ivory p-3 font-mono text-[11px]">
            {providers ? JSON.stringify(providers, null, 2) : "Loading backend status…"}
          </pre>
        </div>
      </div>
    </div>
  );
}
