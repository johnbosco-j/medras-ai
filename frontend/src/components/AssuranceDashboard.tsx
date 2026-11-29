"use client";

import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileSearch,
  Loader2,
  Mic,
  RefreshCw,
  ShieldCheck,
  Table2,
  XCircle,
} from "lucide-react";

export interface AssuranceCheckResult {
  id: string;
  suite: string;
  status: "PASS" | "FAIL" | "BLOCKED" | "SKIPPED" | "NOT TESTED" | string;
  duration_ms: number;
  detail: string;
}

export interface AssuranceLatencyStat {
  n: number;
  median_ms: number;
}

export interface AssuranceReportPayload {
  schema_version: number;
  timestamp: string;
  target: string;
  origin: string;
  profile: string;
  application_version: string | null;
  reproduce: string;
  counts: Record<string, number>;
  performance: Record<string, AssuranceLatencyStat>;
  results: AssuranceCheckResult[];
}

export interface ProviderAuditionCase {
  language: string;
  model: string;
  speaker: string;
  total_ms: number;
  status: string;
  duration_s: number;
  bytes: number;
  sample: string;
}

export interface AssuranceProviderPayload {
  scope?: string;
  cases?: ProviderAuditionCase[];
}

export interface TableMetricScore {
  correct: number;
  expected: number;
  accuracy: number;
}

export interface TableReadingReportPayload {
  timestamp?: string;
  reproduce?: string;
  counts?: Record<string, number>;
  results?: AssuranceCheckResult[];
  accuracy_metrics?: {
    fixture_corpus?: {
      fixture_count?: number;
      expected_field_count?: number;
      coverage?: string[];
    };
    baseline_reader?: {
      application_version?: string;
      extraction_versions?: string[];
      expected_fields?: number;
      complete_field_accuracy?: TableMetricScore;
      exact_value_accuracy?: TableMetricScore;
      unit_accuracy?: TableMetricScore;
      date_accuracy?: TableMetricScore;
      page_accuracy?: TableMetricScore;
      reference_range_accuracy?: TableMetricScore;
      flag_accuracy?: TableMetricScore;
      missing_values?: number;
      incorrect_values?: number;
      reference_range_substitutions?: number;
      unexpected_observations?: number;
      review_required_count?: number;
    };
    medras_vision_reader?: {
      configured?: boolean;
      status?: string;
      note?: string;
    };
  };
}

export interface AssuranceApiBundle {
  report: AssuranceReportPayload;
  provider?: AssuranceProviderPayload | null;
  tableReading?: TableReadingReportPayload | null;
  report_source?: string;
}

function StatusPill({ status }: { status: string }) {
  const s = status.toUpperCase();
  if (s === "PASS") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-mint px-2.5 py-0.5 font-mono text-[10px] font-bold text-[#087F78]">
        <CheckCircle2 className="h-3 w-3" /> PASS
      </span>
    );
  }
  if (s === "FAIL") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2.5 py-0.5 font-mono text-[10px] font-bold text-red-900">
        <XCircle className="h-3 w-3" /> FAIL
      </span>
    );
  }
  if (s === "BLOCKED") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-sunYellow px-2.5 py-0.5 font-mono text-[10px] font-bold text-[#17191F]">
        <AlertTriangle className="h-3 w-3" /> BLOCKED
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-ink/15 bg-ivory px-2.5 py-0.5 font-mono text-[10px] font-semibold text-inkMuted">
      <Clock className="h-3 w-3 opacity-70" /> {s}
    </span>
  );
}

const DOMAIN_GROUPS: Array<{
  title: string;
  subtitle: string;
  icon: React.ReactNode;
  filter: (r: AssuranceCheckResult) => boolean;
}> = [
  {
    title: "OCR Accuracy & Extraction Checks",
    subtitle: "Scanned images, rotated PDFs, degraded OCR flags, duplicate hashes & upload bounds",
    icon: <FileSearch className="h-4 w-4 text-electric" />,
    filter: (r) => r.suite === "documents",
  },
  {
    title: "Numerical Fidelity, Retrieval, Citations & Care Flows",
    subtitle: "Grounded answers, compatible unit comparisons, abstention, calendar & teach-back",
    icon: <Activity className="h-4 w-4 text-teal" />,
    filter: (r) => r.suite === "retrieval" || r.suite === "care",
  },
  {
    title: "Database Persistence, Profile Isolation & Security",
    subtitle: "Session scoping, CSRF verification, no-store headers, cascade deletion & fallback",
    icon: <ShieldCheck className="h-4 w-4 text-electric" />,
    filter: (r) => r.suite === "system" || r.suite === "privacy" || r.suite === "browser",
  },
  {
    title: "Multilingual Speech & Human Voice Coverage",
    subtitle: "Keyless fallback and bounded paid provider coverage (never auto-billed from UI)",
    icon: <Mic className="h-4 w-4 text-teal" />,
    filter: (r) => r.suite === "voice",
  },
];

export function AssuranceDashboard({
  initialBundle,
}: {
  initialBundle?: AssuranceApiBundle | null;
}) {
  const [bundle, setBundle] = useState<AssuranceApiBundle | null>(initialBundle ?? null);
  const [loading, setLoading] = useState(!initialBundle);
  const [error, setError] = useState<string | null>(null);

  const loadReport = (showSpinner = true) => {
    if (showSpinner) setLoading(true);
    setError(null);
    return fetch("/api/assurance", { cache: "no-store" })
      .then(async (res) => {
        if (!res.ok) {
          throw new Error(`Assurance report unavailable (${res.status}).`);
        }
        return (await res.json()) as AssuranceApiBundle;
      })
      .then((data) => {
        setBundle(data);
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Could not load Assurance JSON.");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  useEffect(() => {
    if (initialBundle) return;
    let cancelled = false;
    fetch("/api/assurance", { cache: "no-store" })
      .then(async (res) => {
        if (!res.ok) throw new Error(`Assurance report unavailable (${res.status}).`);
        return (await res.json()) as AssuranceApiBundle;
      })
      .then((data) => {
        if (!cancelled) setBundle(data);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load Assurance JSON.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [initialBundle]);

  if (loading && !bundle) {
    return (
      <div className="medras-card flex items-center justify-center bg-surface p-12 text-sm font-medium text-inkMuted">
        <Loader2 className="mr-2 h-4 w-4 animate-spin text-electric" />
        Loading verified MEDRAS Assurance telemetry…
      </div>
    );
  }

  if (error && !bundle) {
    return (
      <div className="medras-card bg-surface p-6 text-xs">
        <p className="font-bold text-red-700">{error}</p>
        <button
          type="button"
          onClick={() => void loadReport(true)}
          className="medras-btn-primary mt-3 px-4 py-1.5 font-semibold"
        >
          Retry
        </button>
      </div>
    );
  }

  if (!bundle?.report) return null;

  const { report, provider, tableReading, report_source } = bundle;
  const perfEntries = Object.entries(report.performance || {}).sort(
    (a, b) => b[1].median_ms - a[1].median_ms
  );
  const maxMedian = Math.max(1, ...perfEntries.map(([, s]) => s.median_ms));
  const blockedOrFailed = (report.results || []).filter(
    (r) => r.status === "BLOCKED" || r.status === "FAIL"
  );
  const baseline = tableReading?.accuracy_metrics?.baseline_reader;

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="medras-card bg-[#11161D] p-6 text-[#FAFAE9]">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="inline-flex items-center rounded-full bg-sunYellow px-3 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-[#17191F]">
              Developer Telemetry · Assurance Schema v{report.schema_version}
            </span>
            <h2 className="mt-2.5 text-2xl font-bold tracking-tight sm:text-3xl">
              MEDRAS Release Assurance Dashboard
            </h2>
            <p className="mt-1.5 text-xs text-[#FAFAE9]/80">
              Target: <strong className="font-mono">{report.target}</strong> ({report.origin}) · Profile:{" "}
              <strong className="font-mono">{report.profile}</strong> · Version:{" "}
              <strong className="font-mono">{report.application_version || "0.2.0"}</strong> · Run:{" "}
              {new Date(report.timestamp).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })} IST
            </p>
            <p className="mt-1 font-mono text-[11px] text-[#D4EDDF]">
              Source: {report_source === "live_assurance_workspace" ? "Live assurance/reports/latest.json" : "Verified bundled snapshot"} ·{" "}
              {report.reproduce}
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadReport(true)}
            className="medras-btn inline-flex items-center gap-1.5 bg-[#FAFAE9] px-4 py-2 text-xs font-bold text-[#17191F]"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh JSON
          </button>
        </div>

        <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-5">
          {[
            { label: "PASS", value: report.counts.PASS ?? 0, bg: "bg-mint text-[#17191F]" },
            { label: "FAIL", value: report.counts.FAIL ?? 0, bg: "bg-red-200 text-red-950" },
            { label: "BLOCKED", value: report.counts.BLOCKED ?? 0, bg: "bg-sunYellow text-[#17191F]" },
            { label: "SKIPPED", value: report.counts.SKIPPED ?? 0, bg: "bg-powderBlue text-[#17191F]" },
            { label: "NOT TESTED", value: report.counts["NOT TESTED"] ?? 0, bg: "bg-[#FAFAE9] text-[#17191F]" },
          ].map((stat) => (
            <div key={stat.label} className={`rounded-control px-4 py-3 ${stat.bg}`}>
              <span className="font-mono text-[10px] font-semibold uppercase opacity-75">
                {stat.label}
              </span>
              <p className="font-mono text-2xl font-bold">{stat.value}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Explicit Known Limitations & Blockers */}
      <div className="medras-card pastel-surface bg-peach/70 p-5 text-xs text-[#17191F]">
        <h3 className="flex items-center gap-2 text-sm font-bold">
          <AlertTriangle className="h-4 w-4 text-amber-800" /> Known Limitations, Blockers &amp; Untested Scope
        </h3>
        <ul className="mt-2.5 space-y-1.5">
          {blockedOrFailed.map((item) => (
            <li key={item.id} className="flex flex-wrap items-center gap-2">
              <StatusPill status={item.status} />
              <strong className="font-mono">{item.id}</strong>
              <span>— {item.detail}</span>
            </li>
          ))}
          <li className="text-[#17191F]/80">
            · Physical microphone capture, real Tamil/English human listening quality, Google Calendar external OAuth sync, and clinical efficacy remain outside synthetic automated checks.
          </li>
        </ul>
      </div>

      {/* Independent Medical Field Extraction & Table-Reading Evaluation */}
      {baseline && (
        <div className="medras-card bg-surface p-5 sm:p-6">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-ink/10 pb-4">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-lilac px-3 py-0.5 font-mono text-[10px] font-bold uppercase text-[#17191F]">
                <Table2 className="h-3 w-3" /> Independent Corpus Evaluation (4 Layouts · {baseline.expected_fields || 24} Fields)
              </span>
              <h3 className="mt-2 text-lg font-bold">
                Medical Field Extraction &amp; Table-Reader Baseline (v{baseline.extraction_versions?.[0] || "2.0"})
              </h3>
              <p className="text-xs text-inkMuted">
                Measures native, rotated, scanned multipage PDF, and photographed borderless tables using synthetic reference values.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <StatusPill status={tableReading?.accuracy_metrics?.medras_vision_reader?.configured ? "PASS" : "NOT TESTED"} />
              <span className="text-xs font-medium text-inkMuted">
                MEDRAS Vision reader: {tableReading?.accuracy_metrics?.medras_vision_reader?.configured ? "Configured" : "Not Tested (No Vision evaluation target)"}
              </span>
            </div>
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                label: "Complete Field Accuracy",
                metric: baseline.complete_field_accuracy,
                tone: "bg-peach/65 text-[#17191F]",
              },
              {
                label: "Exact Numerical Value",
                metric: baseline.exact_value_accuracy,
                tone: "bg-powderBlue/70 text-[#17191F]",
              },
              {
                label: "Reference Range Match",
                metric: baseline.reference_range_accuracy,
                tone: "bg-mint/70 text-[#17191F]",
              },
              {
                label: "Unit Association",
                metric: baseline.unit_accuracy,
                tone: "bg-ivory text-[#17191F]",
              },
            ].map((item) => (
              <div key={item.label} className={`medras-card-sm pastel-surface p-3.5 ${item.tone}`}>
                <span className="font-mono text-[10px] font-semibold uppercase opacity-75">
                  {item.label}
                </span>
                <p className="mt-1 font-mono text-xl font-bold">
                  {item.metric ? `${item.metric.correct}/${item.metric.expected}` : "—"}{" "}
                  <span className="text-xs font-medium opacity-75">
                    ({item.metric ? `${Math.round(item.metric.accuracy * 100)}%` : "—"})
                  </span>
                </p>
              </div>
            ))}
          </div>

          <div className="mt-4 flex flex-wrap gap-3 text-xs text-inkMuted">
            <span>
              Incorrect measured values: <strong className="text-ink">{baseline.incorrect_values ?? 0}</strong>
            </span>
            <span>·</span>
            <span>
              Reference range substitutions: <strong className="text-ink">{baseline.reference_range_substitutions ?? 0}</strong>
            </span>
            <span>·</span>
            <span>
              Missing values: <strong className="text-ink">{baseline.missing_values ?? 0}</strong>
            </span>
            <span>·</span>
            <span>
              Review-required flagged: <strong className="text-ink">{baseline.review_required_count ?? 0}</strong>
            </span>
          </div>
        </div>
      )}

      {/* Domain Suites Grid */}
      <div className="grid gap-5 lg:grid-cols-2">
        {DOMAIN_GROUPS.map((group) => {
          const items = (report.results || []).filter(group.filter);
          return (
            <div key={group.title} className="medras-card bg-surface p-5">
              <div className="flex items-start gap-2.5 border-b border-ink/10 pb-3">
                <span className="mt-0.5 rounded-lg bg-electricTint p-1.5">{group.icon}</span>
                <div>
                  <h3 className="text-sm font-bold sm:text-base">{group.title}</h3>
                  <p className="text-xs text-inkMuted">{group.subtitle}</p>
                </div>
              </div>
              <div className="mt-3.5 space-y-2.5">
                {items.map((r) => (
                  <div
                    key={r.id}
                    className="rounded-control border border-ink/10 bg-ivory/75 px-3.5 py-2.5 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono font-semibold">{r.id}</span>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[10px] text-inkMuted">
                          {r.duration_ms.toFixed(1)} ms
                        </span>
                        <StatusPill status={r.status} />
                      </div>
                    </div>
                    <p className="mt-1 text-inkMuted">{r.detail}</p>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>

      {/* Verified Provider Audition Cases */}
      {provider?.cases && provider.cases.length > 0 && (
        <div className="medras-card bg-surface p-5 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-bold">
                Speech Provider Adapter Auditions (<code>provider.json</code>)
              </h3>
              <p className="text-inkMuted">
                {provider.scope || "Synthetic adapter audition; human listening remains separate."}
              </p>
            </div>
            <span className="rounded-full bg-lilac px-3 py-1 font-mono text-[10px] font-semibold text-[#17191F]">
              CLI only · Never auto-billed from UI
            </span>
          </div>
          <div className="mt-3.5 grid gap-3 sm:grid-cols-2">
            {provider.cases.map((c) => (
              <div
                key={`${c.language}-${c.speaker}`}
                className="rounded-control border border-ink/10 bg-ivory p-3.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-bold">
                    {c.language} · {c.speaker}
                  </span>
                  <StatusPill status={c.status} />
                </div>
                <p className="mt-1.5 font-mono text-[11px] text-inkMuted">
                  Model: {c.model} · Duration: {c.duration_s}s · Latency: {c.total_ms} ms ·{" "}
                  {(c.bytes / 1024).toFixed(1)} KB ({c.sample})
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Endpoint Latency & Performance Table */}
      <div className="medras-card bg-surface p-5 text-xs">
        <h3 className="text-base font-bold">
          Endpoint Round-Trip Latency ({perfEntries.length} Routes)
        </h3>
        <p className="mt-0.5 text-inkMuted">
          Measured median round-trip timing across synthetic assurance runs.
        </p>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left">
            <thead>
              <tr className="border-b border-ink/15 text-[11px] uppercase tracking-wider text-inkMuted">
                <th className="py-2 pr-3 font-semibold">Route</th>
                <th className="py-2 pr-3 font-semibold">Samples</th>
                <th className="py-2 pr-3 font-semibold">Median</th>
                <th className="py-2 font-semibold">Scale</th>
              </tr>
            </thead>
            <tbody>
              {perfEntries.map(([route, stat]) => (
                <tr key={route} className="border-b border-ink/10 last:border-b-0">
                  <td className="py-2 pr-3 font-mono font-semibold">{route}</td>
                  <td className="py-2 pr-3 font-mono text-inkMuted">{stat.n}</td>
                  <td className="py-2 pr-3 font-mono font-semibold text-electric">
                    {stat.median_ms.toFixed(2)} ms
                  </td>
                  <td className="min-w-[120px] py-2">
                    <div className="h-2 w-full overflow-hidden rounded-full bg-ink/10">
                      <div
                        className="h-full rounded-full bg-electric"
                        style={{
                          width: `${Math.max(4, Math.round((stat.median_ms / maxMedian) * 100))}%`,
                        }}
                      />
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-[11px] text-inkMuted">
          Disclosure: Synthetic software verification is not clinical validation. No patient records, session tokens, or API keys are included in assurance telemetry.
        </p>
      </div>
    </div>
  );
}
