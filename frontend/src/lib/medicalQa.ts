import {
  ComparisonItem,
  DocumentDetail,
  DocumentItem,
  MedicationItem,
  ObservationItem,
  QueryResponse,
  SupportedLanguage,
} from "@/lib/api";
import { formatIsoDateForSpeech, humanizeMetricName } from "@/lib/speechFormatter";

export interface RawOcrMention {
  documentId: string;
  documentTitle: string;
  pageNumber: number;
  lineSnippet: string;
  parsedValue?: string;
  parsedUnit?: string;
  parsedRef?: string;
}

export interface StructuredMeasurementCard {
  metricName: string;
  canonicalMetric: string;
  valueText: string;
  unit: string;
  observedDate: string;
  documentId: string;
  documentTitle: string;
  pageNumber: number;
  sourceSnippet: string;
  referenceRange: string | null;
  verified: boolean;
  needsReview: boolean;
  verificationLabel: string;
  statusFlag: string;
  sourceKind: "extracted_observation" | "raw_ocr_match";
  historicalResults: Array<{
    observationId: string;
    date: string;
    valueText: string;
    unit: string;
    documentId: string;
    documentTitle: string;
    page: number;
    referenceRange?: string | null;
    statusFlag: string;
    needsReview: boolean;
  }>;
}

export type QaOutcomeKind =
  | "verified_measurement"
  | "raw_ocr_measurement"
  | "grounded_answer"
  | "absent_from_records"
  | "processing_incomplete"
  | "ambiguous_terminology"
  | "abstained_clinical"
  | "system_error";

export interface DynamicFollowUpChip {
  label: string;
  prompt: string;
  kind: "metric" | "medication" | "document" | "compare";
}

export interface MedicalQaAnalysis {
  outcomeKind: QaOutcomeKind;
  requestedMetric: string | null;
  statusTitle: string;
  statusExplanation: string;
  spokenExplanation: string;
  structuredMeasurement: StructuredMeasurementCard | null;
  rawOcrMentions: RawOcrMention[];
  ambiguityChoices: Array<{ label: string; metric: string; prompt: string }>;
  followUpSuggestions: DynamicFollowUpChip[];
}

export type DocumentOriginKind = "synthetic_demo" | "user_upload";

export interface DocumentHealthSummary {
  origin: DocumentOriginKind;
  originLabel: string;
  progressPercent: number;
  isProcessing: boolean;
  isFailed: boolean;
  searchReady: boolean;
  extractedCount: number;
  observationCount: number;
  medicationCount: number;
  taskCount: number;
  lowConfidenceCount: number;
  verifiedCount: number;
  verificationLabel: "Verified" | "Partially Verified" | "Needs Review" | "Processing" | "Failed";
  errorReason: string | null;
}

const KNOWN_SYNTHETIC_FIXTURE_FILES = new Set([
  "synthetic_lab_report_1.pdf",
  "synthetic_lab_report_2.pdf",
  "synthetic_discharge_summary.pdf",
  "synthetic_hospital_bill.pdf",
]);

export const METRIC_SYNONYM_GROUPS: Array<{
  canonical: string;
  label: string;
  aliases: string[];
}> = [
  {
    canonical: "blood_urea",
    label: "Blood Urea",
    aliases: ["blood urea", "urea", "serum urea", "bun", "blood urea nitrogen"],
  },
  {
    canonical: "creatinine",
    label: "Creatinine",
    aliases: ["creatinine", "serum creatinine", "கிரியாட்டினின்"],
  },
  {
    canonical: "hemoglobin",
    label: "Hemoglobin",
    aliases: ["hemoglobin", "haemoglobin", "hb level", "hb", "ஹீமோகுளோபின்"],
  },
  {
    canonical: "hba1c",
    label: "HbA1c",
    aliases: ["hba1c", "a1c", "glycated hemoglobin", "three month sugar"],
  },
  {
    canonical: "fasting_glucose",
    label: "Fasting Glucose",
    aliases: ["fasting glucose", "fasting blood glucose", "fbs", "fasting sugar"],
  },
  {
    canonical: "random_glucose",
    label: "Random Glucose",
    aliases: ["random glucose", "random blood sugar", "rbs"],
  },
  {
    canonical: "egfr",
    label: "eGFR",
    aliases: ["egfr", "estimated gfr"],
  },
  {
    canonical: "total_cholesterol",
    label: "Total Cholesterol",
    aliases: ["cholesterol", "total cholesterol"],
  },
  {
    canonical: "platelets",
    label: "Platelets",
    aliases: ["platelet", "platelets", "platelet count"],
  },
  {
    canonical: "wbc",
    label: "WBC Count",
    aliases: ["wbc", "white blood cell", "leukocyte"],
  },
  {
    canonical: "tsh",
    label: "TSH",
    aliases: ["tsh", "thyroid"],
  },
  {
    canonical: "bilirubin",
    label: "Bilirubin",
    aliases: ["bilirubin", "total bilirubin"],
  },
  {
    canonical: "sodium",
    label: "Sodium",
    aliases: ["sodium", "serum sodium"],
  },
  {
    canonical: "potassium",
    label: "Potassium",
    aliases: ["potassium", "serum potassium"],
  },
  {
    canonical: "uric_acid",
    label: "Uric Acid",
    aliases: ["uric acid", "serum uric acid"],
  },
];

export function classifyDocumentOrigin(doc: DocumentItem): DocumentOriginKind {
  if (doc.origin === "demo_fixture" || doc.origin === "synthetic_demo") {
    return "synthetic_demo";
  }
  if (doc.origin === "user_upload") {
    return "user_upload";
  }
  const fname = (doc.original_filename || "").toLowerCase();
  if (KNOWN_SYNTHETIC_FIXTURE_FILES.has(fname)) {
    return "synthetic_demo";
  }
  return "user_upload";
}

export function getDocumentHealthSummary(
  doc: DocumentItem,
  detail?: DocumentDetail | null
): DocumentHealthSummary {
  const origin = classifyDocumentOrigin(doc);
  const originLabel = origin === "synthetic_demo" ? "Synthetic Demo" : "Uploaded Record";
  const statusLow = (doc.status || "").toLowerCase();

  const isFailed =
    statusLow === "failed" || statusLow === "error" || Boolean(doc.error_message);
  const isProcessing = statusLow === "queued" || statusLow === "processing" || statusLow === "pending";

  const obsList = detail?.observations || [];
  const medList = detail?.medications || [];
  const taskList = detail?.tasks || [];
  const computedFieldCount = obsList.length + medList.length + taskList.length;
  const extractedCount =
    typeof doc.extracted_field_count === "number" ? doc.extracted_field_count : computedFieldCount;

  const pageTextChars = (detail?.pages || []).reduce(
    (sum, p) => sum + (p.raw_text || "").trim().length,
    0
  );
  const searchReady =
    typeof doc.search_ready === "boolean"
      ? doc.search_ready
      : !isFailed && !isProcessing && (detail ? pageTextChars > 0 : doc.page_count > 0);

  const lowConfidenceCount = detail
    ? (detail.low_confidence_fields?.length || 0) +
      obsList.filter((o) => o.needs_review).length +
      medList.filter((m) => m.needs_review).length
    : statusLow === "needs_review"
      ? 1
      : 0;

  const verifiedCount = obsList.filter(
    (o) =>
      o.verified ||
      o.verification_status === "verified" ||
      o.verification_status === "corrected" ||
      !o.needs_review
  ).length;

  let progressPercent = 100;
  if (typeof doc.processing_progress === "number") {
    progressPercent = Math.max(0, Math.min(100, Math.round(doc.processing_progress)));
  } else if (isFailed) {
    progressPercent = 0;
  } else if (isProcessing) {
    progressPercent = 45;
  }

  let verificationLabel: DocumentHealthSummary["verificationLabel"] = "Needs Review";
  if (isFailed) {
    verificationLabel = "Failed";
  } else if (isProcessing) {
    verificationLabel = "Processing";
  } else if (
    doc.verified === true ||
    (obsList.length > 0 &&
      obsList.every(
        (o) =>
          o.verified === true ||
          o.verification_status === "verified" ||
          o.verification_status === "corrected"
      ))
  ) {
    verificationLabel = "Verified";
  } else if (lowConfidenceCount > 0 || statusLow === "needs_review") {
    verificationLabel = "Needs Review";
  } else if (detail && extractedCount > 0) {
    verificationLabel = "Partially Verified";
  } else if (statusLow === "ready" || statusLow === "processed") {
    verificationLabel = "Partially Verified";
  }

  let errorReason: string | null = doc.error_message || null;
  if (!errorReason && isFailed) {
    errorReason = "Document extraction failed cleanly; retry indexing or inspect original file.";
  } else if (!errorReason && detail && detail.pages.length > 0 && pageTextChars === 0) {
    errorReason = "No readable OCR text recovered on stored page(s). Retry OCR or verify scan clarity.";
  }

  return {
    origin,
    originLabel,
    progressPercent,
    isProcessing,
    isFailed,
    searchReady,
    extractedCount,
    observationCount: obsList.length,
    medicationCount: medList.length,
    taskCount: taskList.length,
    lowConfidenceCount,
    verifiedCount,
    verificationLabel,
    errorReason,
  };
}

function findMetricCandidatesInQuestion(
  question: string,
  allObservations: ObservationItem[]
): Array<{ canonical: string; label: string; aliases: string[] }> {
  const low = question.toLowerCase();
  const matched: Array<{ canonical: string; label: string; aliases: string[] }> = [];

  for (const group of METRIC_SYNONYM_GROUPS) {
    if (
      group.aliases.some((alias) => {
        const re = new RegExp(`\\b${alias.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`, "i");
        return re.test(low) || low.includes(alias);
      })
    ) {
      matched.push(group);
    }
  }

  // Also check custom metric names present in actual uploaded records
  for (const obs of allObservations) {
    const rawName = (obs.metric_name || "").trim();
    const canonical = (obs.canonical_metric || rawName).toLowerCase();
    if (!rawName) continue;
    const rawLow = rawName.toLowerCase();
    if (
      (low.includes(rawLow) || low.includes(canonical.replace(/_/g, " "))) &&
      !matched.some((m) => m.canonical === canonical)
    ) {
      matched.push({
        canonical,
        label: humanizeMetricName(obs.metric_name),
        aliases: [rawLow, canonical.replace(/_/g, " ")],
      });
    }
  }

  return matched;
}

function searchRawOcrForAliases(
  aliases: string[],
  documents: DocumentItem[],
  docDetailsById: Record<string, DocumentDetail>,
  focusedDocumentId?: string | null
): RawOcrMention[] {
  const mentions: RawOcrMention[] = [];
  const docMap = new Map(documents.map((d) => [d.document_id, d]));

  const orderedDetails = Object.values(docDetailsById).sort((a, b) => {
    if (focusedDocumentId) {
      if (a.document_id === focusedDocumentId) return -1;
      if (b.document_id === focusedDocumentId) return 1;
    }
    return 0;
  });

  for (const detail of orderedDetails) {
    const docTitle = docMap.get(detail.document_id)?.title || detail.title;
    for (const page of detail.pages || []) {
      const lines = (page.raw_text || "").split(/\r?\n/);
      for (const line of lines) {
        const cleanLine = line.trim();
        if (!cleanLine) continue;
        const lowLine = cleanLine.toLowerCase();
        const hitAlias = aliases.find((a) => lowLine.includes(a.toLowerCase()));
        if (!hitAlias) continue;

        const valMatch = cleanLine.match(
          /[:|\-\s]\s*([0-9]+(?:\.[0-9]+)?)\s*(mg\/dL|g\/dL|mmol\/L|%|mIU\/L|U\/L|mEq\/L|K\/uL|cells\/uL|mL\/min)?(?:\s*[\(|]?\s*(?:ref(?:erence)?\s*(?:range)?\s*[:\-]?\s*)?([0-9.]+\s*[-–]\s*[0-9.]+|<[0-9.]+|>[0-9.]+)[\)|]?)?/i
        );
        mentions.push({
          documentId: detail.document_id,
          documentTitle: docTitle,
          pageNumber: page.page_number,
          lineSnippet: cleanLine.slice(0, 220),
          parsedValue: valMatch?.[1],
          parsedUnit: valMatch?.[2],
          parsedRef: valMatch?.[3],
        });
      }
    }
  }
  return mentions;
}

export function buildDynamicFollowUps(
  documents: DocumentItem[],
  observations: ObservationItem[],
  comparisons: ComparisonItem[],
  medications: MedicationItem[],
  focusedDocumentId?: string | null
): DynamicFollowUpChip[] {
  const chips: DynamicFollowUpChip[] = [];
  const seen = new Set<string>();
  const addChip = (chip: DynamicFollowUpChip) => {
    if (seen.has(chip.prompt) || chips.length >= 4) return;
    seen.add(chip.prompt);
    chips.push(chip);
  };

  for (const comp of comparisons) {
    if (comp.points.length >= 2 && comp.compatible) {
      const label = humanizeMetricName(comp.canonical_metric);
      addChip({
        label: `Compare ${label} (${comp.points.length})`,
        prompt: `How has my ${label} changed across reports?`,
        kind: "compare",
      });
    }
  }

  for (const obs of observations) {
    const label = humanizeMetricName(obs.metric_name);
    addChip({
      label: `Latest ${label}`,
      prompt: `What is my ${label} level?`,
      kind: "metric",
    });
  }

  if (medications.length > 0) {
    const medName = medications[0].medication_name;
    addChip({
      label: `${medName} schedule`,
      prompt: `What is my schedule for ${medName}?`,
      kind: "medication",
    });
  }

  if (focusedDocumentId) {
    const focused = documents.find((d) => d.document_id === focusedDocumentId);
    if (focused) {
      addChip({
        label: `Check date on ${focused.title.slice(0, 18)}`,
        prompt: `What follow-up or date is recorded in ${focused.title}?`,
        kind: "document",
      });
    }
  }

  return chips;
}

export function analyzeMedicalQueryOutcome(params: {
  question: string;
  queryResponse: QueryResponse | null;
  errorStatus?: number | null;
  errorDetail?: string | null;
  documents: DocumentItem[];
  observations: ObservationItem[];
  comparisons: ComparisonItem[];
  medications: MedicationItem[];
  docDetailsById: Record<string, DocumentDetail>;
  focusedDocumentId?: string | null;
  language: SupportedLanguage;
}): MedicalQaAnalysis {
  const {
    question,
    queryResponse,
    errorStatus,
    errorDetail,
    documents,
    observations,
    comparisons,
    medications,
    docDetailsById,
    focusedDocumentId,
    language,
  } = params;

  const followUpSuggestions = buildDynamicFollowUps(
    documents,
    observations,
    comparisons,
    medications,
    focusedDocumentId
  );

  if (errorStatus || errorDetail) {
    const isAuth = errorStatus === 401 || errorStatus === 403;
    return {
      outcomeKind: "system_error",
      requestedMetric: null,
      statusTitle: isAuth ? "Authorized Session Needed" : "Temporary System Connection Error",
      statusExplanation:
        errorDetail ||
        (isAuth
          ? "Your authorized session expired or does not own this profile. Reopen your session cleanly."
          : "MEDRAS could not reach the document retrieval endpoint. Your uploaded records were not modified."),
      spokenExplanation: isAuth
        ? "Your session needs authorization before viewing these records."
        : "I had trouble reaching the medical records server just now. Please try again in a moment.",
      structuredMeasurement: null,
      rawOcrMentions: [],
      ambiguityChoices: [],
      followUpSuggestions,
    };
  }

  const metricCandidates = findMetricCandidatesInQuestion(question, observations);
  const docMap = new Map(documents.map((d) => [d.document_id, d]));

  // Check if user asked a generic ambiguous sugar/blood question with multiple lab series
  const lowQ = question.toLowerCase();
  const isAmbiguousSugar =
    /\bsugar\b/.test(lowQ) &&
    !lowQ.includes("fasting") &&
    !lowQ.includes("hba1c") &&
    !lowQ.includes("random") &&
    comparisons.some((c) => c.canonical_metric === "hba1c") &&
    comparisons.some((c) => c.canonical_metric === "fasting_glucose");

  if (isAmbiguousSugar && (!queryResponse || !queryResponse.grounded)) {
    return {
      outcomeKind: "ambiguous_terminology",
      requestedMetric: "Blood Sugar",
      statusTitle: "Clarify Laboratory Metric",
      statusExplanation:
        "Your records contain both HbA1c (3-month average) and Fasting Glucose. Choose which measurement you would like to inspect.",
      spokenExplanation:
        "Your records contain both HbA1c and Fasting Glucose. Which reading should I read out?",
      structuredMeasurement: null,
      rawOcrMentions: [],
      ambiguityChoices: [
        {
          label: "Check HbA1c (%)",
          metric: "hba1c",
          prompt: "What is my HbA1c level?",
        },
        {
          label: "Check Fasting Glucose",
          metric: "fasting_glucose",
          prompt: "What is my fasting glucose level?",
        },
      ],
      followUpSuggestions,
    };
  }

  // If a specific metric was requested (e.g., "Blood Urea" or "Hemoglobin")
  const primaryMetric = metricCandidates[0] || null;
  if (primaryMetric) {
    const matchingObs = observations.filter((o) => {
      const canon = (o.canonical_metric || "").toLowerCase();
      const nameLow = (o.metric_name || "").toLowerCase();
      return (
        canon === primaryMetric.canonical ||
        primaryMetric.aliases.some((al) => canon === al.replace(/\s+/g, "_") || nameLow.includes(al))
      );
    });

    if (matchingObs.length > 0) {
      const sorted = [...matchingObs].sort((a, b) => {
        if (focusedDocumentId) {
          if (a.document_id === focusedDocumentId && b.document_id !== focusedDocumentId) return -1;
          if (b.document_id === focusedDocumentId && a.document_id !== focusedDocumentId) return 1;
        }
        return (b.observed_date || "").localeCompare(a.observed_date || "");
      });
      const latest = sorted[0];
      const latestDoc = docMap.get(latest.document_id);
      const rawDate = latest.observed_date || latestDoc?.document_date || "Date not recorded";
      const displayDate =
        rawDate !== "Date not recorded" ? formatIsoDateForSpeech(rawDate, "en") : rawDate;
      const spokenDate =
        rawDate !== "Date not recorded" ? formatIsoDateForSpeech(rawDate, language) : rawDate;
      const compMatch = comparisons.find(
        (c) => c.canonical_metric.toLowerCase() === latest.canonical_metric.toLowerCase()
      );
      const historical = compMatch?.points?.length
        ? compMatch.points.map((p) => ({
            observationId: p.observation_id,
            date: p.date,
            valueText: p.value_text,
            unit: p.unit,
            documentId: p.document_id,
            documentTitle: p.document_title,
            page: p.page,
            referenceRange: p.reference_range,
            statusFlag: p.status_flag,
            needsReview: p.needs_review,
          }))
        : sorted.map((o) => ({
            observationId: o.id,
            date: o.observed_date || docMap.get(o.document_id)?.document_date || "unknown",
            valueText: o.value_text,
            unit: o.unit || "",
            documentId: o.document_id,
            documentTitle: docMap.get(o.document_id)?.title || "Uploaded Document",
            page: o.page_number,
            referenceRange: o.reference_range,
            statusFlag: o.status_flag,
            needsReview: o.needs_review,
          }));

      const isObsVerified =
        Boolean(latest.verified) ||
        latest.verification_status === "verified" ||
        latest.verification_status === "corrected";
      const verificationLabel = isObsVerified
        ? "Verified by patient/reviewer"
        : latest.needs_review
          ? "Needs human review (low OCR confidence or missing value)"
          : "Extracted automatically from verified source";

      const unitStr = latest.unit || "";
      const refPart = latest.reference_range
        ? ` Reference range documented is ${latest.reference_range}.`
        : "";
      const tamilReply = `உங்கள் ${primaryMetric.label} அளவு ${spokenDate} தேதியிட்ட ${latestDoc?.title || "மருத்துவ அறிக்கை"} (பக்கம் ${latest.page_number}) ஆவணத்தில் ${latest.value_text} ${unitStr} என பதிவாகியுள்ளது.${latest.reference_range ? ` குறிப்பு அளவு ${latest.reference_range}.` : ""}`;
      const englishReply = `Your ${primaryMetric.label} is recorded as ${latest.value_text} ${unitStr} on ${displayDate} in ${latestDoc?.title || "your uploaded report"} (Page ${latest.page_number}).${refPart}`;

      return {
        outcomeKind: "verified_measurement",
        requestedMetric: primaryMetric.label,
        statusTitle: `${primaryMetric.label} Found in Your Records`,
        statusExplanation: englishReply,
        spokenExplanation: language === "ta" ? tamilReply : englishReply,
        structuredMeasurement: {
          metricName: humanizeMetricName(latest.metric_name),
          canonicalMetric: latest.canonical_metric,
          valueText: latest.value_text,
          unit: unitStr,
          observedDate: displayDate,
          documentId: latest.document_id,
          documentTitle: latestDoc?.title || "Uploaded Report",
          pageNumber: latest.page_number,
          sourceSnippet: latest.source_snippet,
          referenceRange: latest.reference_range || null,
          verified: isObsVerified,
          needsReview: Boolean(latest.needs_review),
          verificationLabel,
          statusFlag: latest.status_flag,
          sourceKind: "extracted_observation",
          historicalResults: historical,
        },
        rawOcrMentions: [],
        ambiguityChoices: [],
        followUpSuggestions,
      };
    }

    // No structured SQL Observation — inspect verbatim cached OCR pages for honest provenance!
    const rawMentions = searchRawOcrForAliases(
      primaryMetric.aliases,
      documents,
      docDetailsById,
      focusedDocumentId
    );
    const hitWithNum = rawMentions.find((m) => Boolean(m.parsedValue));
    if (hitWithNum) {
      const unitStr = hitWithNum.parsedUnit || "";
      const doc = docMap.get(hitWithNum.documentId);
      const rawDate = doc?.document_date || "Date not recorded";
      return {
        outcomeKind: "raw_ocr_measurement",
        requestedMetric: primaryMetric.label,
        statusTitle: `${primaryMetric.label} Found in Original Document Text (Pending Verification)`,
        statusExplanation: `Structured table extraction missed "${primaryMetric.label}", but the exact OCR text on ${hitWithNum.documentTitle} (Page ${hitWithNum.pageNumber}) states: "${hitWithNum.lineSnippet}". Inspect the source page to verify.`,
        spokenExplanation:
          language === "ta"
            ? `${hitWithNum.documentTitle} பக்கம் ${hitWithNum.pageNumber}-ல் ${primaryMetric.label} ${hitWithNum.parsedValue} ${unitStr} என உள்ளது. தயவுசெய்து மூலப் பக்கத்தில் சரிபார்க்கவும்.`
            : `In ${hitWithNum.documentTitle} page ${hitWithNum.pageNumber}, the source text reads ${primaryMetric.label} ${hitWithNum.parsedValue} ${unitStr}. Please open the original page to confirm this unverified extraction.`,
        structuredMeasurement: {
          metricName: primaryMetric.label,
          canonicalMetric: primaryMetric.canonical,
          valueText: hitWithNum.parsedValue || "See snippet",
          unit: unitStr,
          observedDate: rawDate,
          documentId: hitWithNum.documentId,
          documentTitle: hitWithNum.documentTitle,
          pageNumber: hitWithNum.pageNumber,
          sourceSnippet: hitWithNum.lineSnippet,
          referenceRange: hitWithNum.parsedRef || null,
          verified: false,
          needsReview: true,
          verificationLabel: "Unverified OCR Text Match (Backend Structured Indexing Pending)",
          statusFlag: "needs_review",
          sourceKind: "raw_ocr_match",
          historicalResults: [],
        },
        rawOcrMentions: rawMentions,
        ambiguityChoices: [],
        followUpSuggestions,
      };
    }

    if (rawMentions.length > 0) {
      const first = rawMentions[0];
      return {
        outcomeKind: "processing_incomplete",
        requestedMetric: primaryMetric.label,
        statusTitle: `${primaryMetric.label} Mention Spotted — Value Unreadable or Incomplete`,
        statusExplanation: `The label "${primaryMetric.label}" appears on ${first.documentTitle} (Page ${first.pageNumber}), but no verified numerical reading was parsed ("${first.lineSnippet}"). Open the Document Viewer to inspect the scan or retry OCR.`,
        spokenExplanation:
          language === "ta"
            ? `${first.documentTitle} ஆவணத்தில் ${primaryMetric.label} குறிப்பிடப்பட்டுள்ளது, ஆனால் எண் அளவு தெளிவாகப் படிக்கப்படவில்லை. மூலப் பக்கத்தைத் திறந்து பார்க்கவும்.`
            : `${primaryMetric.label} is mentioned in ${first.documentTitle}, page ${first.pageNumber}, but the numeric value could not be parsed reliably. Open the viewer to verify the original scan.`,
        structuredMeasurement: null,
        rawOcrMentions: rawMentions,
        ambiguityChoices: [],
        followUpSuggestions,
      };
    }
  }

  // Check if any document has pending processing / failures / empty OCR
  const incompleteDocs = documents.filter((d) => {
    const h = getDocumentHealthSummary(d, docDetailsById[d.document_id]);
    return h.isProcessing || h.isFailed || !h.searchReady;
  });
  if ((!queryResponse || !queryResponse.grounded) && incompleteDocs.length > 0) {
    return {
      outcomeKind: "processing_incomplete",
      requestedMetric: primaryMetric?.label || null,
      statusTitle: "Document Processing Incomplete or Low OCR Readability",
      statusExplanation: `${incompleteDocs.length} document(s) in your Health Vault (${incompleteDocs.map((d) => d.original_filename).join(", ")}) have incomplete extraction or unreadable OCR. Retry processing in Health Vault before relying on missing-value results.`,
      spokenExplanation:
        language === "ta"
          ? `உங்கள் ${incompleteDocs.length} ஆவணத்தில் OCR பிரித்தெடுத்தல் முழுமையடையவில்லை. Health Vault-ல் மீண்டும் முயற்சிக்கவும்.`
          : `${incompleteDocs.length} document in your Health Vault still needs OCR verification before MEDRAS can answer reliably.`,
      structuredMeasurement: null,
      rawOcrMentions: [],
      ambiguityChoices: [],
      followUpSuggestions,
    };
  }

  if (queryResponse?.intent === "unsupported_clinical_why") {
    return {
      outcomeKind: "abstained_clinical",
      requestedMetric: primaryMetric?.label || null,
      statusTitle: "Outside Document Scope (Clinician Review)",
      statusExplanation: queryResponse.answer,
      spokenExplanation: queryResponse.spoken_summary || queryResponse.answer,
      structuredMeasurement: null,
      rawOcrMentions: [],
      ambiguityChoices: [],
      followUpSuggestions,
    };
  }

  if (queryResponse && !queryResponse.grounded) {
    const availableMetrics = Array.from(
      new Set(observations.map((o) => humanizeMetricName(o.metric_name)))
    ).slice(0, 6);
    const seriesList =
      availableMetrics.length > 0
        ? ` Available extracted measurements: ${availableMetrics.join(", ")}.`
        : "";
    const subject = primaryMetric ? primaryMetric.label : "That specific measurement";

    return {
      outcomeKind: "absent_from_records",
      requestedMetric: primaryMetric?.label || null,
      statusTitle: `${subject} Not Found in Your ${documents.length} Processed Record(s)`,
      statusExplanation:
        documents.length === 0
          ? "No documents are uploaded to this authorized profile yet. Upload a lab report or prescription in Health Vault first."
          : `${subject} does not appear in the extracted text or structured labs of your ${documents.length} processed document(s).${seriesList}`,
      spokenExplanation:
        language === "ta"
          ? `${primaryMetric?.label || "இந்த அளவீடு"} உங்கள் ${documents.length} ஆவணங்களில் பதிவாகவில்லை.${availableMetrics.length > 0 ? ` உங்கள் அறிக்கைகளில் ${availableMetrics.slice(0, 3).join(", ")} உள்ளன.` : ""}`
          : `${subject} is not recorded in your ${documents.length} uploaded documents.${seriesList}`,
      structuredMeasurement: null,
      rawOcrMentions: [],
      ambiguityChoices: [],
      followUpSuggestions,
    };
  }

  return {
    outcomeKind: "grounded_answer",
    requestedMetric: primaryMetric?.label || null,
    statusTitle: "Evidence-Grounded Answer",
    statusExplanation: queryResponse?.answer || "",
    spokenExplanation: queryResponse?.spoken_summary || queryResponse?.answer || "",
    structuredMeasurement: null,
    rawOcrMentions: [],
    ambiguityChoices: [],
    followUpSuggestions,
  };
}
