"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Camera,
  CheckCircle2,
  Eye,
  FilePlus2,
  Layers,
  Loader2,
  MessageSquare,
  Pill,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import {
  ComparisonItem,
  DocumentDetail,
  DocumentItem,
  GraphData,
  MedicationItem,
  formatClinicalDate,
} from "@/lib/api";
import { HealthGraphView } from "@/components/HealthGraphView";
import {
  DocumentSplitPanel,
  ObservationVerificationPatch,
  VerifyActionOutcome,
} from "@/components/SourceViewerModal";
import { getDocumentHealthSummary } from "@/lib/medicalQa";

export interface TimelineEvent {
  id: string;
  date: string;
  kind: string;
  title: string;
  subtitle: string;
  document_id?: string | null;
  page?: number;
}

interface FailedUploadEntry {
  id: string;
  file: File;
  reason: string;
}

interface VaultSectionProps {
  documents: DocumentItem[];
  profileId?: string;
  docDetailsById?: Record<string, DocumentDetail>;
  ocrCapabilities?: Record<string, unknown>;
  uploading: boolean;
  uploadProgress: number;
  onUploadFile: (file: File) => Promise<void>;
  onLoadSyntheticDemo: () => Promise<void>;
  onViewDocument: (docId: string, page?: number, snippet?: string) => void;
  onDeleteDocument: (docId: string) => Promise<void>;
  onReprocessDocument?: (docId: string) => Promise<void>;
  onVerifyObservation?: (
    obsId: string,
    patch: ObservationVerificationPatch
  ) => Promise<VerifyActionOutcome>;
  onAskAboutDocument?: (docId: string) => void;
  onSelectInlineDocument?: (docId: string) => void;
}

export function VaultSection({
  documents,
  profileId = "default",
  docDetailsById = {},
  ocrCapabilities,
  uploading,
  uploadProgress,
  onUploadFile,
  onLoadSyntheticDemo,
  onViewDocument,
  onDeleteDocument,
  onReprocessDocument,
  onVerifyObservation,
  onAskAboutDocument,
  onSelectInlineDocument,
}: VaultSectionProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const cameraInputRef = useRef<HTMLInputElement | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);
  const [failedUploads, setFailedUploads] = useState<FailedUploadEntry[]>([]);
  const [reprocessingId, setReprocessingId] = useState<string | null>(null);
  const [reprocessNotice, setReprocessNotice] = useState<string | null>(null);
  const [inlineDocId, setInlineDocId] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [typeFilter, setTypeFilter] = useState<string>("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [cameraOpen, setCameraOpen] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);

  const hasUserUploads = documents.some(
    (d) => getDocumentHealthSummary(d, docDetailsById[d.document_id]).origin === "user_upload"
  );

  const processFile = async (file: File) => {
    setUploadError(null);
    setUploadSuccess(null);
    try {
      await onUploadFile(file);
      setFailedUploads((prev) => prev.filter((f) => f.file.name !== file.name));
      setUploadSuccess(
        `Processed "${file.name}" through real PDF/OCR extraction and search indexing.`
      );
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Upload failed";
      setUploadError(msg);
      setFailedUploads((prev) => [
        { id: `fail-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`, file, reason: msg },
        ...prev.filter((item) => item.file.name !== file.name),
      ]);
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    await processFile(file);
  };

  const handleDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) await processFile(file);
  };

  const stopCamera = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraOpen(false);
  };

  useEffect(() => {
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
      }
    };
  }, []);

  const openLiveCamera = async () => {
    setCameraError(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      cameraInputRef.current?.click();
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
      });
      streamRef.current = stream;
      setCameraOpen(true);
      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          void videoRef.current.play().catch(() => {});
        }
      }, 60);
    } catch {
      setCameraError("Camera access unavailable or denied. Using file capture fallback.");
      cameraInputRef.current?.click();
    }
  };

  const capturePhotoFrame = async () => {
    if (!videoRef.current) return;
    const video = videoRef.current;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 1280;
    canvas.height = video.videoHeight || 720;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    stopCamera();
    const blob = await new Promise<Blob | null>((res) => canvas.toBlob(res, "image/jpeg", 0.92));
    if (blob) {
      const file = new File([blob], `camera-scan-${Date.now()}.jpg`, { type: "image/jpeg" });
      await processFile(file);
    }
  };

  const filteredDocs = documents.filter((d) => {
    const matchesType = typeFilter === "all" || d.document_type === typeFilter;
    const q = searchQuery.trim().toLowerCase();
    const matchesSearch =
      !q ||
      d.title.toLowerCase().includes(q) ||
      (d.facility || "").toLowerCase().includes(q) ||
      d.original_filename.toLowerCase().includes(q);
    return matchesType && matchesSearch;
  });

  return (
    <div className="space-y-6">
      {/* Upload & Capture Card */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => void handleDrop(e)}
        className={`medras-card transition-colors p-6 ${
          isDragging ? "border-electric bg-mint/45" : "bg-surface"
        }`}
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="inline-flex rounded-full bg-lilac px-3 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-[#17191F]">
              Health Vault
            </span>
            <h2 className="mt-2 text-2xl font-bold tracking-tight">
              Your Medical Records &amp; Split Viewer
            </h2>
            <p className="mt-1 text-xs text-inkMuted sm:text-sm">
              Drop a synthetic lab PDF, discharge summary, prescription, or photo scan to extract tables
              and trace every number back to its source page.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
              onChange={(e) => void handleFileChange(e)}
              className="hidden"
              aria-label="Choose medical document file"
            />
            <input
              ref={cameraInputRef}
              type="file"
              accept="image/*"
              capture="environment"
              onChange={(e) => void handleFileChange(e)}
              className="hidden"
              aria-label="Capture photo from mobile camera"
            />
            <button
              type="button"
              disabled={uploading}
              onClick={() => fileInputRef.current?.click()}
              className="medras-btn-primary inline-flex items-center gap-2 px-5 py-2.5 text-xs font-semibold"
            >
              {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
              Upload PDF / Image
            </button>
            <button
              type="button"
              disabled={uploading}
              onClick={() => void openLiveCamera()}
              className="medras-btn inline-flex items-center gap-2 bg-ivory px-4 py-2.5 text-xs font-semibold text-ink"
            >
              <Camera className="h-4 w-4 text-electric" /> Camera Scan
            </button>
            {!hasUserUploads && documents.length === 0 && (
              <button
                type="button"
                disabled={uploading}
                onClick={() => void onLoadSyntheticDemo()}
                className="medras-btn pastel-surface inline-flex items-center gap-2 bg-sunYellow px-4 py-2.5 text-xs font-bold text-[#17191F]"
              >
                <Sparkles className="h-4 w-4 text-electric" /> Load Synthetic Demo Pack
              </button>
            )}
          </div>
        </div>

        {uploading && (
          <div className="mt-4 space-y-1.5">
            <div className="flex items-center justify-between text-xs font-semibold">
              <span>
                {uploadProgress < 95
                  ? "Uploading file securely…"
                  : "Running OCR extraction, table parsing & search indexing…"}
              </span>
              <span className="font-mono text-electric">{uploadProgress}%</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-ink/10">
              <div
                className="h-full rounded-full bg-electric transition-all"
                style={{ width: `${Math.max(8, uploadProgress)}%` }}
              />
            </div>
          </div>
        )}

        {uploadSuccess && (
          <div className="mt-4 rounded-control bg-mint/70 px-4 py-2.5 text-xs font-semibold text-[#17191F]">
            {uploadSuccess}
          </div>
        )}
        {reprocessNotice && (
          <div className="mt-4 rounded-control bg-powderBlue/70 px-4 py-2.5 text-xs font-semibold text-[#17191F]">
            {reprocessNotice}
          </div>
        )}
        {(uploadError || cameraError) && (
          <div className="mt-4 rounded-control bg-red-50 px-4 py-2.5 text-xs font-semibold text-red-900">
            {uploadError || cameraError}
          </div>
        )}
        {failedUploads.length > 0 && (
          <div className="mt-4 space-y-2 rounded-control bg-red-50/90 p-3.5 text-xs text-red-950">
            <p className="font-bold">Failed Uploads Pending Retry ({failedUploads.length})</p>
            {failedUploads.map((item) => (
              <div key={item.id} className="flex flex-wrap items-center justify-between gap-2">
                <span>
                  <strong>{item.file.name}</strong> — {item.reason}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={uploading}
                    onClick={() => void processFile(item.file)}
                    className="medras-btn-primary px-3 py-1 text-[11px] font-semibold"
                  >
                    <RefreshCw className="mr-1 inline h-3 w-3" /> Retry Upload
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      setFailedUploads((prev) => prev.filter((f) => f.id !== item.id))
                    }
                    className="text-[11px] underline"
                  >
                    Dismiss
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {cameraOpen && (
        <div className="medras-card bg-surface p-5">
          <div className="mb-3 flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-inkMuted">
              Live Document Camera Capture
            </span>
            <button
              type="button"
              onClick={stopCamera}
              className="medras-btn bg-ivory px-3 py-1 text-xs font-semibold"
            >
              <X className="inline h-3.5 w-3.5" /> Close
            </button>
          </div>
          <video
            ref={videoRef}
            playsInline
            muted
            className="max-h-72 w-full rounded-control border border-ink/10 bg-black object-contain"
          />
          <div className="mt-3 flex justify-end">
            <button
              type="button"
              onClick={() => void capturePhotoFrame()}
              className="medras-btn-primary px-5 py-2 text-xs font-semibold"
            >
              Capture &amp; Run OCR
            </button>
          </div>
        </div>
      )}

      {/* Search & Category Filters */}
      {documents.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="relative min-w-[220px] flex-1">
            <Search className="absolute left-3.5 top-2.5 h-4 w-4 text-inkMuted" aria-hidden="true" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filter records by title, facility, or filename…"
              aria-label="Filter uploaded documents"
              className="w-full rounded-full border border-ink/15 bg-surface py-2 pl-10 pr-4 text-xs font-medium text-ink"
            />
          </div>
          <div className="flex flex-wrap gap-1.5">
            {["all", "lab_report", "discharge_summary", "prescription", "medical_bill", "unknown"].map(
              (cat) => (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setTypeFilter(cat)}
                  className={`medras-btn px-3 py-1.5 text-[11px] font-semibold capitalize ${
                    typeFilter === cat
                      ? "border-electric bg-electric text-white"
                      : "bg-surface text-ink"
                  }`}
                >
                  {cat.replace("_", " ")}
                </button>
              )
            )}
          </div>
        </div>
      )}

      {filteredDocs.length === 0 ? (
        <div className="medras-card flex flex-col items-center justify-center bg-surface p-12 text-center">
          <FilePlus2 className="h-10 w-10 text-inkMuted opacity-60" aria-hidden="true" />
          <p className="mt-3 text-sm font-bold">
            {documents.length === 0
              ? "No records in this profile yet."
              : "No documents match your filter."}
          </p>
          <p className="mt-1 text-xs text-inkMuted">
            Upload a synthetic report or click Load Synthetic Demo Pack to explore real PDF/OCR extraction.
          </p>
        </div>
      ) : (
        <div className="space-y-5">
          <div className="grid gap-4 md:grid-cols-2">
            {filteredDocs.map((doc) => {
              const detail = docDetailsById[doc.document_id];
              const summary = getDocumentHealthSummary(doc, detail);
              const isSelectedInline = inlineDocId === doc.document_id;

              return (
                <div
                  key={doc.document_id}
                  className={`medras-card flex flex-col justify-between bg-surface p-5 transition ${
                    isSelectedInline ? "ring-2 ring-electric" : ""
                  }`}
                >
                  <div>
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="pastel-surface rounded-full bg-powderBlue px-2.5 py-0.5 text-[10px] font-bold uppercase text-[#17191F]">
                          {doc.document_type.replace(/_/g, " ")}
                        </span>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold ${
                            summary.origin === "synthetic_demo"
                              ? "bg-ivory text-inkMuted"
                              : "bg-lilac text-[#17191F]"
                          }`}
                        >
                          {summary.originLabel}
                        </span>
                      </div>
                      <span
                        className={`pastel-surface inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                          summary.isFailed
                            ? "bg-red-100 text-red-900"
                            : summary.verificationLabel === "Verified"
                              ? "bg-mint text-[#087F78]"
                              : "bg-sunYellow text-[#17191F]"
                        }`}
                      >
                        {summary.verificationLabel === "Verified" && (
                          <CheckCircle2 className="h-3 w-3" />
                        )}
                        {summary.verificationLabel}
                      </span>
                    </div>

                    <h3 className="mt-3 text-base font-bold leading-snug">{doc.title}</h3>
                    <p className="mt-0.5 font-mono text-[11px] text-inkMuted break-all">
                      {doc.original_filename}
                    </p>

                    <div className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1.5 rounded-control bg-ivory/80 px-3.5 py-2.5 text-[11px]">
                      <span>
                        <strong className="text-inkMuted">Uploaded:</strong>{" "}
                        {formatClinicalDate(doc.created_at)}
                      </span>
                      <span>
                        <strong className="text-inkMuted">Report Date:</strong>{" "}
                        {formatClinicalDate(doc.document_date)}
                      </span>
                      <span>
                        <strong className="text-inkMuted">Pages:</strong> {doc.page_count} page(s)
                      </span>
                      <span>
                        <strong className="text-inkMuted">OCR Confidence:</strong>{" "}
                        {Math.round(doc.overall_confidence * 100)}%
                      </span>
                      <span>
                        <strong className="text-inkMuted">Extracted:</strong>{" "}
                        {detail || typeof doc.extracted_field_count === "number"
                          ? `${summary.extractedCount} (${summary.observationCount} labs · ${summary.medicationCount} rx)`
                          : "Loading…"}
                      </span>
                      <span>
                        <strong className="text-inkMuted">Index:</strong>{" "}
                        <span className={summary.searchReady ? "font-bold text-teal" : "font-bold text-amber-800"}>
                          {summary.searchReady
                            ? "Search Ready"
                            : summary.isProcessing
                              ? "Indexing..."
                              : "Not Searchable"}
                        </span>
                      </span>
                    </div>

                    <div className="mt-3">
                      <div className="flex items-center justify-between text-[10px] font-mono text-inkMuted">
                        <span>
                          Extraction:{" "}
                          {summary.isProcessing
                            ? "In Progress"
                            : summary.isFailed
                              ? "Failed"
                              : "Completed"}
                        </span>
                        <span>{summary.progressPercent}%</span>
                      </div>
                      <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-ink/10">
                        <div
                          className={`h-full rounded-full ${
                            summary.isFailed
                              ? "bg-red-600"
                              : summary.isProcessing
                                ? "bg-amber-500"
                                : "bg-teal"
                          }`}
                          style={{ width: `${summary.progressPercent}%` }}
                        />
                      </div>
                    </div>

                    {summary.errorReason && (
                      <div className="mt-2.5 rounded-control bg-red-50 px-3 py-2 text-[11px] font-semibold text-red-900">
                        <AlertTriangle className="mr-1 inline h-3.5 w-3.5" />
                        {summary.errorReason}
                      </div>
                    )}

                    {doc.injection_detected && (
                      <p className="pastel-surface mt-2.5 inline-flex items-center gap-1 rounded-full bg-peach px-2.5 py-0.5 text-[11px] font-bold text-red-950">
                        <AlertTriangle className="h-3.5 w-3.5" /> Prompt-injection text quarantined
                      </p>
                    )}
                  </div>

                  <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-ink/10 pt-3">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => {
                          if (detail && onSelectInlineDocument) {
                            setInlineDocId(isSelectedInline ? null : doc.document_id);
                            onSelectInlineDocument(doc.document_id);
                          } else if (detail) {
                            setInlineDocId(isSelectedInline ? null : doc.document_id);
                          } else {
                            onViewDocument(doc.document_id, 1);
                          }
                        }}
                        className="medras-btn-primary inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold"
                      >
                        <Eye className="h-3.5 w-3.5" />{" "}
                        {isSelectedInline ? "Hide Split Viewer" : "Inspect Split Viewer"}
                      </button>

                      <button
                        type="button"
                        onClick={() => onViewDocument(doc.document_id, 1)}
                        className="medras-btn bg-ivory px-3 py-1.5 text-xs font-semibold text-ink"
                      >
                        Full Modal
                      </button>

                      {onAskAboutDocument && (
                        <button
                          type="button"
                          onClick={() => onAskAboutDocument(doc.document_id)}
                          className="medras-btn pastel-surface inline-flex items-center gap-1 bg-mint px-3 py-1.5 text-xs font-semibold text-[#17191F]"
                        >
                          <MessageSquare className="h-3.5 w-3.5" /> Ask AI
                        </button>
                      )}

                      {onReprocessDocument && (
                        <button
                          type="button"
                          disabled={reprocessingId === doc.document_id}
                          onClick={() => {
                            setReprocessingId(doc.document_id);
                            setReprocessNotice(null);
                            void onReprocessDocument(doc.document_id)
                              .then(() =>
                                setReprocessNotice(
                                  `Verified latest extraction status for "${doc.original_filename}".`
                                )
                              )
                              .catch((err) =>
                                setReprocessNotice(
                                  err instanceof Error ? err.message : "Reprocess failed."
                                )
                              )
                              .finally(() => setReprocessingId(null));
                          }}
                          className="medras-btn inline-flex items-center gap-1 bg-ivory px-3 py-1.5 text-xs font-semibold text-ink disabled:opacity-50"
                        >
                          <RefreshCw
                            className={`h-3 w-3 ${
                              reprocessingId === doc.document_id ? "animate-spin" : ""
                            }`}
                          />{" "}
                          Retry / Refresh
                        </button>
                      )}
                    </div>

                    {confirmDeleteId === doc.document_id ? (
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => {
                            setConfirmDeleteId(null);
                            if (inlineDocId === doc.document_id) setInlineDocId(null);
                            void onDeleteDocument(doc.document_id);
                          }}
                          className="medras-btn bg-red-700 px-3 py-1 text-xs font-semibold text-white"
                        >
                          Confirm Delete
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(null)}
                          className="medras-btn bg-ivory px-2.5 py-1 text-xs font-semibold"
                        >
                          Keep
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setConfirmDeleteId(doc.document_id)}
                        aria-label={`Delete ${doc.title}`}
                        className="medras-btn inline-flex items-center gap-1 bg-ivory px-2.5 py-1.5 text-xs font-semibold text-red-700"
                      >
                        <Trash2 className="h-3.5 w-3.5" /> Delete
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>

          {inlineDocId && docDetailsById[inlineDocId] && (
            <div className="medras-card border-2 border-electric/35 bg-ivory p-5">
              <div className="mb-3 flex items-center justify-between gap-2">
                <h3 className="text-base font-bold">
                  Document Intelligence Split Viewer · {docDetailsById[inlineDocId].title}
                </h3>
                <button
                  type="button"
                  onClick={() => setInlineDocId(null)}
                  className="medras-btn bg-surface px-3.5 py-1 text-xs font-semibold"
                >
                  Close Split Viewer
                </button>
              </div>
              <DocumentSplitPanel
                key={inlineDocId}
                detail={docDetailsById[inlineDocId]}
                profileId={profileId}
                ocrCapabilities={ocrCapabilities}
                onVerifyObservation={onVerifyObservation}
                onReprocessDocument={onReprocessDocument}
                onAskAboutDocument={onAskAboutDocument}
              />
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function parseReferenceInterval(refRange?: string | null): [number, number] | null {
  if (!refRange) return null;
  const m = refRange.match(/(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)/i);
  if (!m) return null;
  const low = Number.parseFloat(m[1]);
  const high = Number.parseFloat(m[2]);
  if (!Number.isFinite(low) || !Number.isFinite(high) || high <= low) return null;
  return [low, high];
}

function formatClinicalUnit(unit?: string | null): string {
  const raw = (unit || "").trim();
  if (!raw || raw.toLowerCase() === "unspecified") return "unit not listed";
  return raw
    .replace(/^mg\/dl$/i, "mg/dL")
    .replace(/^g\/dl$/i, "g/dL")
    .replace(/^mmol\/l$/i, "mmol/L")
    .replace(/^meq\/l$/i, "mEq/L")
    .replace(/^iu\/l$/i, "IU/L")
    .replace(/^miu\/l$/i, "mIU/L")
    .replace(/^u\/l$/i, "U/L");
}

function LabRangeChartSvg({ comp }: { comp: ComparisonItem }) {
  const numericPoints = comp.points.filter((p) => typeof p.value_numeric === "number");
  if (numericPoints.length === 0) return null;
  const refBounds = parseReferenceInterval(numericPoints[0]?.reference_range);
  if (numericPoints.length === 1 && !refBounds) {
    return null;
  }
  const vals = numericPoints.map((p) => p.value_numeric as number);
  if (refBounds) {
    vals.push(refBounds[0], refBounds[1]);
  }
  const minRaw = Math.min(...vals);
  const maxRaw = Math.max(...vals);
  const pad = Math.max(0.5, (maxRaw - minRaw) * 0.25);
  const minY = Math.max(0, minRaw - pad);
  const maxY = maxRaw + pad;
  const spanY = Math.max(0.1, maxY - minY);

  const W = 320;
  const H = 104;
  const yFor = (v: number) => H - 16 - ((v - minY) / spanY) * (H - 32);
  const xFor = (i: number) =>
    numericPoints.length === 1
      ? W / 2
      : 28 + (i / (numericPoints.length - 1)) * (W - 56);

  const linePath = numericPoints
    .map((p, i) => `${i === 0 ? "M" : "L"} ${xFor(i).toFixed(1)} ${yFor(p.value_numeric as number).toFixed(1)}`)
    .join(" ");

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="mt-3 h-24 w-full rounded-control bg-ivory/80"
      role="img"
      aria-label={`${comp.canonical_metric} historical trend chart`}
    >
      {refBounds && (
        <rect
          x={16}
          y={yFor(refBounds[1])}
          width={W - 32}
          height={Math.max(4, yFor(refBounds[0]) - yFor(refBounds[1]))}
          rx={6}
          fill="#D4EDDF"
          fillOpacity={0.7}
        />
      )}
      {numericPoints.length > 1 && (
        <path d={linePath} fill="none" stroke="#0047DF" strokeWidth={2.5} strokeLinecap="round" />
      )}
      {numericPoints.map((p, i) => {
        const cx = xFor(i);
        const cy = yFor(p.value_numeric as number);
        const outOfRange =
          p.status_flag === "high" ||
          p.status_flag === "low" ||
          (refBounds && ((p.value_numeric as number) < refBounds[0] || (p.value_numeric as number) > refBounds[1]));
        return (
          <g key={p.observation_id}>
            <circle
              cx={cx}
              cy={cy}
              r={5.5}
              fill={outOfRange ? "#F59E0B" : "#0047DF"}
              stroke="#FFFFFF"
              strokeWidth={2}
            />
            <text
              x={cx}
              y={Math.max(12, cy - 10)}
              textAnchor="middle"
              fontSize={9.5}
              fontWeight={700}
              fill="#17191F"
            >
              {p.value_text}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

interface TimelineSectionProps {
  timeline: TimelineEvent[];
  comparisons: ComparisonItem[];
  medications?: MedicationItem[];
  graph: GraphData | null;
  force2D?: boolean;
  showGraphSection?: boolean;
  onViewDocument: (docId: string, page?: number, snippet?: string) => void;
  onPracticeTeachBack?: (medName: string) => void;
}

export function TimelineSection({
  timeline,
  comparisons,
  medications = [],
  graph,
  force2D = false,
  showGraphSection = true,
  onViewDocument,
  onPracticeTeachBack,
}: TimelineSectionProps) {
  const [kindFilter, setKindFilter] = useState<string>("all");
  const [subView, setSubView] = useState<"trends" | "graph" | "timeline">("trends");

  const filteredTimeline = timeline.filter(
    (evt) => kindFilter === "all" || evt.kind === kindFilter
  );

  return (
    <div className="space-y-6">
      {/* Sub-navigation inside My Health */}
      {showGraphSection && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="inline-flex rounded-full bg-mint px-3 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-[#087F78]">
              My Health Intelligence
            </span>
            <h2 className="mt-1.5 text-2xl font-bold tracking-tight">
              Trends, Reference Intervals &amp; Records Map
            </h2>
          </div>
          <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="My Health views">
            {[
              { id: "trends", label: "Lab Trends & Medications", icon: <Activity className="h-3.5 w-3.5" /> },
              { id: "graph", label: "Knowledge Graph", icon: <Layers className="h-3.5 w-3.5" /> },
              { id: "timeline", label: "Medical Timeline", icon: <FilePlus2 className="h-3.5 w-3.5" /> },
            ].map((item) => (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={subView === item.id}
                onClick={() => setSubView(item.id as "trends" | "graph" | "timeline")}
                className={`medras-btn inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold ${
                  subView === item.id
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
      )}

      {/* Lab Trends & Reference Intervals */}
      {(!showGraphSection || subView === "trends") && (
        <div className="space-y-6">
          <div className="medras-card bg-surface p-6">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h3 className="text-lg font-bold">
                  Laboratory Comparison (Compatible Units Only)
                </h3>
                <p className="mt-1 text-xs text-inkMuted">
                  Shaded mint bands highlight recorded reference intervals. Incompatible units stay
                  separated safely — never guessed or blended. No synthetic health score is computed.
                </p>
              </div>
            </div>

            {comparisons.length === 0 ? (
              <p className="mt-4 text-sm text-inkMuted">
                Upload lab reports in Health Vault to inspect historical metric comparisons.
              </p>
            ) : (
              <>
                <div className="mt-5 grid gap-4 md:grid-cols-2">
                  {comparisons.map((comp, idx) => (
                    <div
                      key={`${comp.canonical_metric}-${idx}`}
                      className="medras-card-sm border border-ink/10 bg-white p-4 text-[#17191F]"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <h4 className="text-sm font-bold capitalize">
                          {comp.canonical_metric.replace(/_/g, " ")}{" "}
                          <span className="font-mono text-xs font-normal normal-case text-inkMuted">
                            ({formatClinicalUnit(comp.unit)})
                          </span>
                        </h4>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                            comp.compatible ? "bg-mint text-[#087F78]" : "bg-sunYellow text-[#17191F]"
                          }`}
                        >
                          {comp.compatible ? "Compatible Units" : "Separate Unit · Review"}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-inkMuted">{comp.note}</p>
                      {typeof comp.delta === "number" && comp.compatible && (
                        <p className="mt-1.5 inline-flex rounded-md bg-electricTint px-2 py-0.5 font-mono text-xs font-bold text-electric">
                          Change: {comp.delta > 0 ? `+${comp.delta}` : comp.delta}{" "}
                          {formatClinicalUnit(comp.unit)}
                        </p>
                      )}

                      <LabRangeChartSvg comp={comp} />

                      <div className="mt-3 space-y-1.5">
                        {comp.points.map((pt) => (
                          <div
                            key={pt.observation_id}
                            className="flex flex-wrap items-center justify-between gap-2 rounded-control bg-ivory/80 px-3 py-1.5 text-xs"
                          >
                            <button
                              type="button"
                              onClick={() =>
                                onViewDocument(pt.document_id, pt.page, `${pt.value_text}`)
                              }
                              className="font-medium text-ink underline decoration-ink/25 hover:text-electric"
                            >
                              {formatClinicalDate(pt.date)} · {pt.document_title.slice(0, 26)} (p.{pt.page})
                            </button>
                            <span className="font-mono font-bold text-teal">
                              {pt.value_text}{" "}
                              {pt.unit && pt.unit.toLowerCase() !== "unspecified"
                                ? formatClinicalUnit(pt.unit)
                                : ""}{" "}
                              <span className="font-normal text-inkMuted">
                                {pt.reference_range ? `(Ref ${pt.reference_range})` : ""}
                              </span>
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>

                {/* Comparison Summary Table */}
                <div className="medras-card-sm mt-5 overflow-x-auto bg-ivory/75 p-4 text-[#17191F]">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-ink/15 text-[11px] uppercase tracking-wider text-inkMuted">
                        <th className="py-2 pr-3 font-semibold">Metric</th>
                        <th className="py-2 pr-3 font-semibold">Date</th>
                        <th className="py-2 pr-3 font-semibold">Recorded Value</th>
                        <th className="py-2 pr-3 font-semibold">Reference Interval</th>
                        <th className="py-2 pr-3 font-semibold">Unit Check</th>
                        <th className="py-2 font-semibold">Source</th>
                      </tr>
                    </thead>
                    <tbody>
                      {comparisons.flatMap((comp, ci) =>
                        comp.points.map((pt) => (
                          <tr key={`${ci}-${pt.observation_id}`} className="border-b border-ink/10 last:border-b-0">
                            <td className="py-2 pr-3 font-semibold capitalize">
                              {comp.canonical_metric.replace(/_/g, " ")}
                            </td>
                            <td className="py-2 pr-3 text-inkMuted">{formatClinicalDate(pt.date)}</td>
                            <td className="py-2 pr-3 font-mono font-bold text-teal">
                              {pt.value_text} {pt.unit}
                            </td>
                            <td className="py-2 pr-3">{pt.reference_range || "Not recorded"}</td>
                            <td className="py-2 pr-3">
                              {comp.compatible ? "Compatible" : "Incompatible / Separate"}
                            </td>
                            <td className="py-2">
                              <button
                                type="button"
                                onClick={() => onViewDocument(pt.document_id, pt.page, pt.value_text)}
                                className="font-semibold text-electric underline"
                              >
                                {pt.document_title.slice(0, 18)} (p.{pt.page})
                              </button>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>

          {/* Documented Medication Instructions Overview */}
          {medications.length > 0 && (
            <div className="medras-card bg-surface p-6">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="flex items-center gap-2 text-lg font-bold">
                  <Pill className="h-5 w-5 text-electric" /> Documented Medication Instructions ({medications.length})
                </h3>
              </div>
              <div className="mt-4 grid gap-3 md:grid-cols-2">
                {medications.map((m) => (
                  <div key={m.id} className="medras-card-sm bg-ivory/80 p-4 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-sm font-bold">
                        {m.medication_name} {m.strength || ""}
                      </span>
                      {m.conflict_with_id && (
                        <span className="rounded-full bg-peach px-2.5 py-0.5 text-[10px] font-bold text-red-900">
                          Review Timing Conflict
                        </span>
                      )}
                    </div>
                    <p className="mt-1.5 leading-relaxed text-ink">{m.dosage_instruction}</p>
                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={() => onViewDocument(m.document_id, m.page_number, m.source_snippet)}
                        className="font-semibold text-electric underline"
                      >
                        Source Page {m.page_number}
                      </button>
                      {onPracticeTeachBack && (
                        <button
                          type="button"
                          onClick={() => onPracticeTeachBack(m.medication_name)}
                          className="medras-btn pastel-surface bg-mint px-3 py-1 text-[11px] font-semibold"
                        >
                          Practice Teach-Back
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Personal Health Knowledge Graph */}
      {showGraphSection && subView === "graph" && (
        <div className="medras-card bg-surface p-6">
          <h3 className="mb-3 text-lg font-bold">Personal Health Knowledge Graph</h3>
          <HealthGraphView
            graph={graph}
            force2D={force2D}
            onSelectDocument={(id, page) => onViewDocument(id, page || 1)}
          />
        </div>
      )}

      {/* Chronological Timeline */}
      {(!showGraphSection || subView === "timeline") && (
        <div className="medras-card bg-surface p-6">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-lg font-bold">Chronological Medical Timeline</h3>
            <div className="flex flex-wrap gap-1.5">
              {["all", "observation", "medication", "care_task", "document"].map((k) => (
                <button
                  key={k}
                  type="button"
                  onClick={() => setKindFilter(k)}
                  className={`medras-btn px-3 py-1 text-[11px] font-semibold capitalize ${
                    kindFilter === k
                      ? "border-electric bg-electric text-white"
                      : "bg-ivory text-ink"
                  }`}
                >
                  {k.replace("_", " ")}
                </button>
              ))}
            </div>
          </div>

          {filteredTimeline.length === 0 ? (
            <p className="text-sm text-inkMuted">No timeline events match this filter yet.</p>
          ) : (
            <div className="space-y-2.5">
              {filteredTimeline.map((evt) => (
                <div
                  key={evt.id}
                  className="medras-card-sm flex flex-wrap items-center justify-between gap-2 bg-ivory/75 px-4 py-3"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="pastel-surface rounded-full bg-lilac px-2.5 py-0.5 text-[10px] font-bold uppercase text-[#17191F]">
                        {evt.kind.replace("_", " ")}
                      </span>
                      <span className="text-xs font-semibold text-inkMuted">
                        {formatClinicalDate(evt.date)}
                      </span>
                    </div>
                    <p className="mt-1 text-sm font-bold">{evt.title}</p>
                    <p className="text-xs text-inkMuted">{evt.subtitle}</p>
                  </div>
                  {evt.document_id && (
                    <button
                      type="button"
                      onClick={() => onViewDocument(evt.document_id!, evt.page || 1)}
                      className="medras-btn bg-surface px-3.5 py-1.5 text-xs font-semibold text-electric"
                    >
                      Source p.{evt.page || 1}
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
