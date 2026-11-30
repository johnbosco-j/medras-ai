"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Download,
  Edit3,
  FileText,
  Loader2,
  MessageSquare,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Table2,
  X,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import {
  DocumentDetail,
  ObservationItem,
  apiFetchBlob,
  formatClinicalDate,
} from "@/lib/api";

export interface ObservationVerificationPatch {
  value_text: string;
  original_value_text?: string;
  unit?: string | null;
  reference_range?: string | null;
  observed_date?: string | null;
  verified: boolean;
}

function normalizeBbox(
  bbox: ObservationItem["bbox"]
): [number, number, number, number] | null {
  if (!bbox) return null;
  if (Array.isArray(bbox) && bbox.length === 4) return bbox;
  if (!Array.isArray(bbox) && typeof bbox === "object") {
    return [bbox.x || 0, bbox.y || 0, bbox.width || 0, bbox.height || 0];
  }
  return null;
}

export interface VerifyActionOutcome {
  persisted: boolean;
  message: string;
}

interface DocumentSplitPanelProps {
  detail: DocumentDetail;
  profileId: string;
  initialPage?: number;
  highlightSnippet?: string;
  ocrCapabilities?: Record<string, unknown>;
  onVerifyObservation?: (
    obsId: string,
    patch: ObservationVerificationPatch
  ) => Promise<VerifyActionOutcome>;
  onReprocessDocument?: (docId: string) => Promise<void>;
  onAskAboutDocument?: (docId: string) => void;
  compactHeader?: boolean;
}

interface SourceViewerModalProps {
  detail: DocumentDetail | null;
  profileId: string;
  initialPage?: number;
  highlightSnippet?: string;
  ocrCapabilities?: Record<string, unknown>;
  onVerifyObservation?: (
    obsId: string,
    patch: ObservationVerificationPatch
  ) => Promise<VerifyActionOutcome>;
  onReprocessDocument?: (docId: string) => Promise<void>;
  onAskAboutDocument?: (docId: string) => void;
  onClose: () => void;
}

function renderHighlightedText(text: string, snippet?: string): React.ReactNode {
  if (!text) {
    return "(No readable OCR text recovered on this page. Inspect the original page scan or retry OCR.)";
  }
  const needle = (snippet || "").trim().slice(0, 72);
  if (!needle || needle.length < 3) return text;
  const idx = text.toLowerCase().indexOf(needle.toLowerCase());
  if (idx === -1) return text;
  return (
    <>
      {text.slice(0, idx)}
      <mark className="rounded bg-sunYellow px-1 font-bold text-[#17191F]">
        {text.slice(idx, idx + needle.length)}
      </mark>
      {text.slice(idx + needle.length)}
    </>
  );
}

function findMatchingLines(rawText: string, snippet?: string): string[] {
  if (!rawText || !snippet) return [];
  const needle = snippet.trim().toLowerCase().slice(0, 48);
  if (needle.length < 3) return [];
  return rawText
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => l.toLowerCase().includes(needle))
    .slice(0, 2);
}

export function DocumentSplitPanel({
  detail,
  profileId,
  initialPage = 1,
  highlightSnippet,
  onVerifyObservation,
  onReprocessDocument,
  onAskAboutDocument,
  compactHeader = false,
}: DocumentSplitPanelProps) {
  const [activePage, setActivePage] = useState(initialPage);
  const [activeHighlight, setActiveHighlight] = useState<string | undefined>(highlightSnippet);
  const [activeBbox, setActiveBbox] = useState<[number, number, number, number] | null>(null);
  const [rightTab, setRightTab] = useState<"structured" | "raw_ocr">("structured");
  const [zoomPct, setZoomPct] = useState(100);
  const [previewSrc, setPreviewSrc] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);
  const [reprocessing, setReprocessing] = useState(false);

  const [editingObsId, setEditingObsId] = useState<string | null>(null);
  const [editValue, setEditValue] = useState("");
  const [editUnit, setEditUnit] = useState("");
  const [editRef, setEditRef] = useState("");
  const [editDate, setEditDate] = useState("");
  const [verifyBusy, setVerifyBusy] = useState(false);
  const [verifyBanner, setVerifyBanner] = useState<{ ok: boolean; text: string } | null>(null);
  const [localVerifiedOverrides, setLocalVerifiedOverrides] = useState<
    Record<string, ObservationVerificationPatch>
  >({});

  const currentPage =
    detail.pages.find((p) => p.page_number === activePage) || detail.pages[0] || null;

  useEffect(() => {
    if (!currentPage?.preview_url) return;
    let cancelled = false;
    let objectUrl: string | null = null;

    Promise.resolve()
      .then(() => {
        if (!cancelled) {
          setPreviewLoading(true);
          setPreviewError(null);
        }
        return apiFetchBlob(currentPage.preview_url, profileId);
      })
      .then((blob) => {
        if (cancelled) return;
        objectUrl = URL.createObjectURL(blob);
        setPreviewSrc(objectUrl);
      })
      .catch((err) => {
        if (cancelled) return;
        setPreviewError(err instanceof Error ? err.message : "Could not load page preview.");
      })
      .finally(() => {
        if (!cancelled) setPreviewLoading(false);
      });

    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [detail.document_id, currentPage?.preview_url, profileId]);

  const effectivePreviewSrc = currentPage?.preview_url ? previewSrc : null;

  const handleDownloadSource = async () => {
    setDownloading(true);
    try {
      const blob = await apiFetchBlob(`/documents/${detail.document_id}/source`, profileId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = detail.original_filename || `${detail.document_id}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setPreviewError(err instanceof Error ? err.message : "Download failed.");
    } finally {
      setDownloading(false);
    }
  };

  const handleSelectSourceAnchor = (
    pageNumber: number,
    snippet: string,
    bbox?: ObservationItem["bbox"]
  ) => {
    setActivePage(pageNumber || 1);
    setActiveHighlight(snippet);
    setActiveBbox(normalizeBbox(bbox));
  };

  const startEditingObs = (obs: ObservationItem) => {
    const ov = localVerifiedOverrides[obs.id];
    setEditingObsId(obs.id);
    setEditValue(ov?.value_text ?? obs.value_text);
    setEditUnit(ov?.unit ?? obs.unit ?? "");
    setEditRef(ov?.reference_range ?? obs.reference_range ?? "");
    setEditDate(ov?.observed_date ?? obs.observed_date ?? detail.document_date ?? "");
    setVerifyBanner(null);
  };

  const submitObsVerification = async (
    obs: ObservationItem,
    patch: ObservationVerificationPatch
  ) => {
    setVerifyBusy(true);
    setVerifyBanner(null);
    try {
      if (onVerifyObservation) {
        const res = await onVerifyObservation(obs.id, patch);
        setVerifyBanner({ ok: res.persisted, text: res.message });
        if (res.persisted) {
          setLocalVerifiedOverrides((prev) => ({ ...prev, [obs.id]: patch }));
        }
      } else {
        setVerifyBanner({
          ok: false,
          text: "Verification API callback is not connected in this preview context.",
        });
      }
      setEditingObsId(null);
    } catch (err) {
      setVerifyBanner({
        ok: false,
        text: err instanceof Error ? err.message : "Verification update failed.",
      });
    } finally {
      setVerifyBusy(false);
    }
  };

  const obsList = detail.observations || [];
  const medList = detail.medications || [];
  const taskList = detail.tasks || [];
  const matchedLines = currentPage
    ? findMatchingLines(currentPage.raw_text, activeHighlight)
    : [];

  const pageTables = currentPage?.ocr_details?.tables;
  const reconstructedTables = Array.isArray(pageTables) ? pageTables.filter(
    (table): table is string[][] => Array.isArray(table) && table.every(
      (row) => Array.isArray(row) && row.every((cell) => typeof cell === "string"),
    ),
  ) : [];
  const latestRun = detail.extraction_runs?.[0];

  return (
    <div className="flex flex-col space-y-4">
      {!compactHeader && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-control border border-ink/10 bg-surface px-4 py-3 text-xs">
          <div className="min-w-0">
            <p className="font-bold text-ink truncate">{detail.original_filename || detail.title}</p>
            <p className="mt-0.5 text-[11px] text-inkMuted">
              {detail.document_type.replace(/_/g, " ")} · {detail.facility || "Facility unspecified"} ·{" "}
              {formatClinicalDate(detail.document_date)} · OCR{" "}
              {Math.round(detail.overall_confidence * 100)}%
              {detail.extraction_version ? ` · Reader v${detail.extraction_version}` : ""}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {onAskAboutDocument && (
              <button
                type="button"
                onClick={() => onAskAboutDocument(detail.document_id)}
                className="medras-btn-primary inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold"
              >
                <MessageSquare className="h-3.5 w-3.5" /> Ask About Document
              </button>
            )}
            {onReprocessDocument && (
              <button
                type="button"
                disabled={reprocessing}
                onClick={() => {
                  setReprocessing(true);
                  void onReprocessDocument(detail.document_id).finally(() =>
                    setReprocessing(false)
                  );
                }}
                className="medras-btn inline-flex items-center gap-1.5 bg-ivory px-3 py-1.5 text-xs font-semibold text-ink disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${reprocessing ? "animate-spin" : ""}`} /> Reprocess OCR
              </button>
            )}
            <button
              type="button"
              disabled={downloading}
              onClick={() => void handleDownloadSource()}
              className="medras-btn inline-flex items-center gap-1.5 bg-ivory px-3 py-1.5 text-xs font-semibold text-ink"
            >
              {downloading ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Download className="h-3.5 w-3.5" />
              )}
              Original File
            </button>
          </div>
        </div>
      )}

      {detail.injection_detected && (
        <div className="medras-card-sm pastel-surface flex items-start gap-2.5 bg-peach p-3.5 text-xs">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-red-700" />
          <div>
            <p className="font-bold text-red-950">Untrusted Instruction Text Quarantined</p>
            <p className="mt-0.5 opacity-90">
              Detected flags: {detail.injection_flags.join(", ")}. Text stays isolated as data and
              cannot trigger clinical or calendar actions.
            </p>
          </div>
        </div>
      )}

      {((detail.low_confidence_fields?.length ?? 0) > 0 ||
        (detail.quality_flags?.length ?? 0) > 0) && (
        <div className="medras-card-sm pastel-surface flex flex-col gap-1 bg-sunYellow/50 p-3.5 text-xs text-[#17191F]">
          {detail.low_confidence_fields.length > 0 && (
            <div className="flex items-start gap-2">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-800" />
              <span>
                <strong>Review required before relying on value:</strong>{" "}
                {detail.low_confidence_fields.join(" · ")}
              </span>
            </div>
          )}
          {detail.quality_suggestions && detail.quality_suggestions.length > 0 && (
            <p className="pl-6 text-[11px] opacity-85">
              Scan suggestion: {detail.quality_suggestions.join(" ")}
            </p>
          )}
        </div>
      )}

      {/* Responsive Split-Screen Document Intelligence Workspace */}
      <div className="grid gap-5 lg:grid-cols-12">
        {/* LEFT PANE: Original Source Document + Zoom + Highlighting */}
        <section
          aria-label="Original source document preview"
          className="medras-card-sm flex flex-col bg-surface p-4 lg:col-span-6"
        >
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-ink/10 pb-2.5">
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                aria-label="Previous page"
                disabled={(currentPage?.page_number ?? 1) <= 1}
                onClick={() => setActivePage((p) => Math.max(1, p - 1))}
                className="medras-btn bg-ivory p-1.5 text-ink disabled:opacity-40"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
              </button>
              <span className="font-mono text-xs font-semibold">
                Page {currentPage?.page_number ?? 1} / {Math.max(1, detail.page_count)}
              </span>
              <button
                type="button"
                aria-label="Next page"
                disabled={(currentPage?.page_number ?? 1) >= detail.page_count}
                onClick={() => setActivePage((p) => Math.min(detail.page_count, p + 1))}
                className="medras-btn bg-ivory p-1.5 text-ink disabled:opacity-40"
              >
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
              {currentPage && (
                <span className="rounded-full bg-ivory px-2.5 py-0.5 font-mono text-[10px] font-medium text-inkMuted">
                  {currentPage.ocr_engine} · {Math.round(currentPage.confidence * 100)}%
                </span>
              )}
            </div>

            <div className="flex items-center gap-1">
              <button
                type="button"
                aria-label="Zoom out document page"
                onClick={() => setZoomPct((z) => Math.max(75, z - 25))}
                className="medras-btn bg-ivory p-1.5 text-ink"
              >
                <ZoomOut className="h-3.5 w-3.5" />
              </button>
              <span className="min-w-[44px] text-center font-mono text-[11px] font-semibold">
                {zoomPct}%
              </span>
              <button
                type="button"
                aria-label="Zoom in document page"
                onClick={() => setZoomPct((z) => Math.min(200, z + 25))}
                className="medras-btn bg-ivory p-1.5 text-ink"
              >
                <ZoomIn className="h-3.5 w-3.5" />
              </button>
              {zoomPct !== 100 && (
                <button
                  type="button"
                  onClick={() => setZoomPct(100)}
                  className="ml-1 rounded px-1.5 py-0.5 font-mono text-[10px] text-electric underline"
                >
                  Reset
                </button>
              )}
            </div>
          </div>

          {detail.pages.length > 1 && (
            <div className="mb-2.5 flex flex-wrap gap-1.5">
              {detail.pages.map((p) => (
                <button
                  key={p.page_number}
                  type="button"
                  onClick={() => setActivePage(p.page_number)}
                  className={`rounded-full px-3 py-0.5 font-mono text-[11px] font-semibold transition-colors ${
                    p.page_number === (currentPage?.page_number ?? 1)
                      ? "bg-electric text-white"
                      : "bg-ivory text-inkMuted hover:text-ink"
                  }`}
                >
                  Page {p.page_number}
                </button>
              ))}
            </div>
          )}

          {activeHighlight && (
            <div
              data-testid="source-highlight-banner"
              className="mb-3 rounded-control border border-amber-500/40 bg-sunYellow/45 px-3.5 py-2.5 text-xs text-[#17191F]"
            >
              <div className="flex items-center justify-between gap-2 font-bold">
                <span>Source Evidence Anchor (Page {currentPage?.page_number ?? 1})</span>
                <button
                  type="button"
                  onClick={() => {
                    setActiveHighlight(undefined);
                    setActiveBbox(null);
                  }}
                  className="text-electric underline"
                >
                  Clear
                </button>
              </div>
              <p className="mt-1 font-mono text-[11px] break-words">&ldquo;{activeHighlight}&rdquo;</p>
              {matchedLines.length > 0 && (
                <p className="mt-1 text-[11px] font-semibold text-teal">
                  Exact span matched in OCR page {currentPage?.page_number}.
                </p>
              )}
            </div>
          )}

          <div className="relative h-[380px] sm:h-[460px] w-full overflow-auto rounded-control border border-ink/10 bg-white p-2">
            {previewLoading ? (
              <div className="flex h-full items-center justify-center text-xs text-inkMuted">
                <Loader2 className="mr-2 h-4 w-4 animate-spin text-electric" /> Rendering authenticated scan…
              </div>
            ) : previewError ? (
              <div className="rounded border border-red-300 bg-red-50 p-3 text-xs text-red-900">
                {previewError}
              </div>
            ) : effectivePreviewSrc ? (
              <div
                className="relative mx-auto origin-top-left transition-all"
                style={{ width: `${zoomPct}%`, minWidth: "100%" }}
              >
                <img
                  src={effectivePreviewSrc}
                  alt={`Page ${currentPage?.page_number ?? 1} of ${detail.title}`}
                  className="h-auto w-full rounded object-contain"
                />
                {activeBbox && activeBbox.length === 4 && (
                  <div
                    aria-label="Source bounding box highlight"
                    className="pointer-events-none absolute rounded border-2 border-electric bg-sunYellow/35"
                    style={{
                      left: `${activeBbox[0] * 100}%`,
                      top: `${activeBbox[1] * 100}%`,
                      width: `${activeBbox[2] * 100}%`,
                      height: `${activeBbox[3] * 100}%`,
                    }}
                  />
                )}
              </div>
            ) : (
              <p className="p-4 text-xs text-inkMuted">No raster preview stored for this page.</p>
            )}
          </div>
        </section>

        {/* RIGHT PANE: Reconstructed Laboratory Table, Extracted Fields, Verification & Raw OCR */}
        <section
          aria-label="Extracted medical intelligence and original OCR text"
          className="medras-card-sm flex flex-col bg-surface p-4 lg:col-span-6"
        >
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-ink/10 pb-2.5">
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                onClick={() => setRightTab("structured")}
                className={`medras-btn inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold ${
                  rightTab === "structured"
                    ? "border-electric bg-electric text-white"
                    : "bg-ivory text-ink"
                }`}
              >
                <Table2 className="h-3.5 w-3.5" /> Extracted Fields ({obsList.length + medList.length + taskList.length})
              </button>
              <button
                type="button"
                onClick={() => setRightTab("raw_ocr")}
                className={`medras-btn px-3 py-1.5 text-xs font-semibold ${
                  rightTab === "raw_ocr"
                    ? "border-electric bg-electric text-white"
                    : "bg-ivory text-ink"
                }`}
              >
                Original OCR Text (p.{currentPage?.page_number ?? 1})
              </button>
            </div>
            <span className="rounded-full bg-electricTint px-2.5 py-0.5 font-mono text-[10px] font-semibold text-electric">
              {rightTab === "structured" ? "Click row to highlight page" : "Unedited source OCR"}
            </span>
          </div>

          {verifyBanner && (
            <div
              role="status"
              className={`mb-3 rounded-control px-3.5 py-2 text-xs font-semibold ${
                verifyBanner.ok
                  ? "bg-mint text-[#17191F]"
                  : "bg-peach text-[#17191F]"
              }`}
            >
              {verifyBanner.text}
            </div>
          )}

          {rightTab === "structured" ? (
            <div className="max-h-[480px] space-y-5 overflow-y-auto pr-1 text-xs">
              {/* Reconstructed Laboratory Table */}
              <div>
                <div className="mb-2 flex items-center justify-between">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-inkMuted">
                    Reconstructed Laboratory Table ({obsList.length})
                  </h3>
                  <span className="font-mono text-[10px] text-inkMuted">
                    Reader v{detail.extraction_version || "2.0"}
                    {latestRun?.engine_summary ? ` · ${latestRun.engine_summary}` : ""}
                  </span>
                </div>

                {obsList.length === 0 ? (
                  <div className="rounded-control border border-dashed border-ink/20 bg-ivory/60 p-4 text-xs text-inkMuted">
                    No structured lab rows recovered automatically yet. Inspect{" "}
                    <button
                      type="button"
                      onClick={() => setRightTab("raw_ocr")}
                      className="font-semibold text-electric underline"
                    >
                      Original OCR Text
                    </button>{" "}
                    or retry extraction.
                  </div>
                ) : (
                  <div className="overflow-x-auto rounded-control border border-ink/10">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-ivory/90 text-[10px] uppercase tracking-wider text-inkMuted">
                        <tr>
                          <th className="px-3 py-2 font-semibold">Measurement</th>
                          <th className="px-2 py-2 font-semibold">Result &amp; Unit</th>
                          <th className="px-2 py-2 font-semibold">Ref Interval</th>
                          <th className="px-2 py-2 font-semibold">Source &amp; Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-ink/10">
                        {obsList.map((o) => {
                          const override = localVerifiedOverrides[o.id];
                          const displayVal = override?.value_text ?? o.value_text;
                          const displayUnit = override?.unit ?? o.unit ?? "";
                          const displayRef = override?.reference_range ?? o.reference_range;
                          const displayDate =
                            override?.observed_date ?? o.observed_date ?? detail.document_date;
                          const isVerified =
                            override?.verified ??
                            Boolean(
                              o.verified ||
                                o.verification_status === "verified" ||
                                o.verification_status === "corrected"
                            );
                          const isUncertain = !isVerified && (o.needs_review || o.confidence < 0.7);
                          const isActive =
                            activeHighlight &&
                            o.source_snippet
                              .toLowerCase()
                              .includes(activeHighlight.toLowerCase().slice(0, 20));

                          return (
                            <React.Fragment key={o.id}>
                              <tr
                                className={`transition-colors ${
                                  isActive
                                    ? "bg-electricTint/65"
                                    : isUncertain
                                      ? "bg-sunYellow/25"
                                      : "hover:bg-ivory/60"
                                }`}
                              >
                                <td className="px-3 py-2.5 align-top">
                                  <button
                                    type="button"
                                    onClick={() =>
                                      handleSelectSourceAnchor(
                                        o.page_number,
                                        o.source_snippet,
                                        o.bbox
                                      )
                                    }
                                    className="text-left font-bold text-ink hover:text-electric"
                                  >
                                    {o.metric_name}
                                  </button>
                                  <p className="mt-0.5 text-[10px] text-inkMuted">
                                    {formatClinicalDate(displayDate)}
                                  </p>
                                </td>
                                <td className="px-2 py-2.5 align-top font-mono font-bold text-teal">
                                  {displayVal} {displayUnit}
                                </td>
                                <td className="px-2 py-2.5 align-top text-[11px] text-inkMuted">
                                  {displayRef || "Not recorded"}
                                </td>
                                <td className="px-2 py-2.5 align-top">
                                  <div className="flex flex-wrap items-center gap-1.5">
                                    <button
                                      type="button"
                                      onClick={() =>
                                        handleSelectSourceAnchor(
                                          o.page_number,
                                          o.source_snippet,
                                          o.bbox
                                        )
                                      }
                                      className="font-mono text-[10px] font-semibold text-electric underline"
                                    >
                                      p.{o.page_number}
                                    </button>
                                    {isVerified ? (
                                      <span className="inline-flex items-center gap-0.5 rounded-full bg-mint px-2 py-0.5 text-[10px] font-bold text-[#087F78]">
                                        <CheckCircle2 className="h-3 w-3" /> Verified
                                      </span>
                                    ) : isUncertain ? (
                                      <span className="inline-flex items-center gap-0.5 rounded-full bg-sunYellow px-2 py-0.5 text-[10px] font-bold text-[#17191F]">
                                        <AlertTriangle className="h-3 w-3" /> Review
                                      </span>
                                    ) : (
                                      <span className="rounded-full bg-ivory px-2 py-0.5 text-[10px] font-medium text-inkMuted">
                                        {o.status_flag || "extracted"}
                                      </span>
                                    )}
                                    <button
                                      type="button"
                                      onClick={() => startEditingObs(o)}
                                      className="inline-flex items-center gap-1 rounded-full border border-ink/15 bg-white px-2 py-0.5 text-[10px] font-semibold text-ink hover:border-electric"
                                    >
                                      <Edit3 className="h-2.5 w-2.5" /> Edit / Verify
                                    </button>
                                  </div>
                                </td>
                              </tr>
                              {editingObsId === o.id && (
                                <tr>
                                  <td colSpan={4} className="bg-ivory/95 px-3 py-3">
                                    <div className="space-y-2.5 rounded-control border border-ink/15 bg-surface p-3">
                                      <div className="grid grid-cols-2 gap-2.5">
                                        <label className="text-[11px] font-semibold">
                                          Result Value
                                          <input
                                            type="text"
                                            value={editValue}
                                            onChange={(e) => setEditValue(e.target.value)}
                                            className="mt-1 w-full rounded border border-ink/20 bg-ivory px-2.5 py-1.5 font-mono text-xs"
                                          />
                                        </label>
                                        <label className="text-[11px] font-semibold">
                                          Unit
                                          <input
                                            type="text"
                                            value={editUnit}
                                            onChange={(e) => setEditUnit(e.target.value)}
                                            className="mt-1 w-full rounded border border-ink/20 bg-ivory px-2.5 py-1.5 font-mono text-xs"
                                          />
                                        </label>
                                        <label className="text-[11px] font-semibold">
                                          Reference Interval
                                          <input
                                            type="text"
                                            value={editRef}
                                            onChange={(e) => setEditRef(e.target.value)}
                                            className="mt-1 w-full rounded border border-ink/20 bg-ivory px-2.5 py-1.5 font-mono text-xs"
                                          />
                                        </label>
                                        <label className="text-[11px] font-semibold">
                                          Date (YYYY-MM-DD)
                                          <input
                                            type="text"
                                            value={editDate}
                                            onChange={(e) => setEditDate(e.target.value)}
                                            className="mt-1 w-full rounded border border-ink/20 bg-ivory px-2.5 py-1.5 font-mono text-xs"
                                          />
                                        </label>
                                      </div>
                                      <div className="flex justify-end gap-2">
                                        <button
                                          type="button"
                                          onClick={() => setEditingObsId(null)}
                                          className="medras-btn bg-ivory px-3 py-1 text-[11px] font-semibold"
                                        >
                                          Cancel
                                        </button>
                                        <button
                                          type="button"
                                          disabled={verifyBusy}
                                          onClick={() =>
                                            void submitObsVerification(o, {
                                              value_text: editValue.trim() || o.value_text,
                                              original_value_text: o.value_text,
                                              unit: editUnit.trim() || null,
                                              reference_range: editRef.trim() || null,
                                              observed_date: editDate.trim() || null,
                                              verified: true,
                                            })
                                          }
                                          className="medras-btn-primary inline-flex items-center gap-1 px-3.5 py-1 text-[11px] font-semibold disabled:opacity-50"
                                        >
                                          <CheckCircle2 className="h-3 w-3" /> Save Verified Field
                                        </button>
                                      </div>
                                    </div>
                                  </td>
                                </tr>
                              )}
                            </React.Fragment>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              {/* Medications & Follow-up Schedules */}
              {medList.length === 0 && taskList.length === 0 ? (
                <div className="rounded-control border border-ink/10 bg-ivory/60 px-3.5 py-2.5 text-[11px] text-inkMuted">
                  No medication schedules or follow-up dates detected in this document.
                </div>
              ) : (
                <>
                  {medList.length > 0 && (
                    <div>
                      <h3 className="text-xs font-bold uppercase tracking-wider text-inkMuted">
                        Medication Instructions ({medList.length})
                      </h3>
                      <ul className="mt-2 space-y-2">
                        {medList.map((m) => (
                          <li key={m.id}>
                            <button
                              type="button"
                              onClick={() => handleSelectSourceAnchor(m.page_number, m.source_snippet)}
                              className="w-full rounded-control border border-ink/10 bg-ivory/75 p-3 text-left transition-colors hover:border-electric/40"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <span className="font-bold">
                                  {m.medication_name} {m.strength || ""}
                                </span>
                                {m.conflict_with_id && (
                                  <span className="pastel-surface rounded-full bg-peach px-2 py-0.5 text-[10px] font-bold text-red-950">
                                    Timing differs from prior record
                                  </span>
                                )}
                              </div>
                              <p className="mt-1">{m.dosage_instruction}</p>
                              <p className="mt-1 font-mono text-[10px] text-inkMuted">
                                Page {m.page_number} · &ldquo;{m.source_snippet}&rdquo;
                              </p>
                            </button>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {taskList.length > 0 && (
                    <div>
                      <h3 className="text-xs font-bold uppercase tracking-wider text-inkMuted">
                        Follow-up Schedule Mentions ({taskList.length})
                      </h3>
                      <ul className="mt-2 space-y-2">
                        {taskList.map((t) => (
                          <li key={t.id}>
                            <button
                              type="button"
                              onClick={() => handleSelectSourceAnchor(t.page_number, t.source_snippet)}
                              className="w-full rounded-control border border-ink/10 bg-ivory/75 p-3 text-left hover:border-teal/50"
                            >
                              <span className="font-bold">{t.title}</span> —{" "}
                              <span>{formatClinicalDate(t.scheduled_at)}</span> ({t.status})
                            </button>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </>
              )}

              {reconstructedTables.length > 0 && (
                <details className="rounded-control border border-ink/10 p-3">
                  <summary className="cursor-pointer font-semibold">
                    Transcribed table cells · Page {currentPage?.page_number}
                  </summary>
                  <p className="my-2 text-inkMuted">Check uncertain cells against the original page.</p>
                  {reconstructedTables.map((table, tableIndex) => (
                    <div key={tableIndex} className="mb-3 overflow-x-auto">
                      <table className="w-full text-left">
                        <caption className="sr-only">Source table {tableIndex + 1}</caption>
                        <tbody>
                          {table.map((row, rowIndex) => (
                            <tr key={rowIndex} className="border-b border-ink/10">
                              {row.map((cell, columnIndex) => (
                                <td className="p-2 align-top" key={columnIndex}>{cell}</td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ))}
                </details>
              )}

              {/* Genuine OCR / Vision Capability Disclosure */}
              <div className="rounded-control border border-ink/10 bg-ivory/60 p-3 text-[11px] text-inkMuted">
                <p className="flex items-center gap-1.5 font-semibold text-ink">
                  <Cpu className="h-3.5 w-3.5 text-electric" /> Extraction Pipeline Provenance
                </p>
                <p className="mt-1">
                  Stage: <strong>{detail.processing_stage || detail.status}</strong> · Search Index:{" "}
                  <strong>{detail.index_status || "indexed"}</strong> · Page Engine:{" "}
                  <strong>{currentPage?.ocr_engine || "Unknown"}</strong>
                </p>
                <p className="mt-0.5">
                  {detail.extraction_version === "3.0-vision"
                    ? "Table reader: MEDRAS Vision (local spatial model)"
                    : "Table reader: PDF text and OCR fallback"}
                </p>
              </div>
            </div>
          ) : (
            <div className="flex flex-col space-y-2.5">
              <div className="flex items-center justify-between rounded-control bg-ivory px-3 py-2 text-[11px]">
                <span className="font-bold">
                  Raw OCR Text · Page {currentPage?.page_number ?? 1}
                </span>
                <span className="font-mono text-inkMuted">
                  Engine: {currentPage?.ocr_engine || "none"} · Confidence:{" "}
                  {currentPage ? Math.round(currentPage.confidence * 100) : 0}%
                </span>
              </div>
              <pre className="max-h-[440px] overflow-y-auto whitespace-pre-wrap rounded-control border border-ink/10 bg-ivory p-3.5 font-mono text-xs leading-relaxed">
                {renderHighlightedText(currentPage?.raw_text || "", activeHighlight)}
              </pre>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

export function SourceViewerModal({
  detail,
  profileId,
  initialPage = 1,
  highlightSnippet,
  onVerifyObservation,
  onReprocessDocument,
  onAskAboutDocument,
  onClose,
}: SourceViewerModalProps) {
  useEffect(() => {
    if (!detail) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [detail, onClose]);

  if (!detail) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#11161D]/65 p-3 backdrop-blur-sm sm:p-6"
      role="dialog"
      aria-modal="true"
      aria-label={`Source Document Viewer: ${detail.title}`}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="medras-card flex max-h-[94dvh] w-full max-w-6xl flex-col overflow-hidden bg-ivory text-ink">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-ink/10 bg-surface px-5 py-3.5">
          <div className="flex min-w-0 items-center gap-2.5">
            <span className="rounded-xl bg-electricTint p-2 text-electric">
              <FileText className="h-5 w-5" aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <h2 className="truncate text-sm font-bold sm:text-base">{detail.title}</h2>
              <p className="truncate text-[11px] text-inkMuted">
                {detail.original_filename} · {formatClinicalDate(detail.document_date)} · OCR{" "}
                {Math.round(detail.overall_confidence * 100)}%
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {onAskAboutDocument && (
              <button
                type="button"
                onClick={() => {
                  onAskAboutDocument(detail.document_id);
                  onClose();
                }}
                className="medras-btn-primary inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold"
              >
                <Sparkles className="h-3.5 w-3.5" /> Ask About This Report
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              aria-label="Close source viewer"
              className="medras-btn flex h-8 w-8 items-center justify-center bg-ivory text-ink"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="overflow-y-auto p-4 sm:p-5">
          <DocumentSplitPanel
            key={`${detail.document_id}-${initialPage}-${highlightSnippet || ""}`}
            detail={detail}
            profileId={profileId}
            initialPage={initialPage}
            highlightSnippet={highlightSnippet}
            onVerifyObservation={onVerifyObservation}
            onReprocessDocument={onReprocessDocument}
            onAskAboutDocument={
              onAskAboutDocument
                ? (docId) => {
                    onAskAboutDocument(docId);
                    onClose();
                  }
                : undefined
            }
            compactHeader
          />
        </div>
      </div>
    </div>
  );
}
