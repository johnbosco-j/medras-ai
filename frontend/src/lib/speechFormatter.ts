import { ComparisonItem, QueryResponse, SupportedLanguage, TeachBackResult } from "@/lib/api";

const MONTHS_EN = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

const MONTHS_TA = [
  "ஜனவரி",
  "பிப்ரவரி",
  "மார்ச்",
  "ஏப்ரல்",
  "மே",
  "ஜூன்",
  "ஜூலை",
  "ஆகஸ்ட்",
  "செப்டம்பர்",
  "அக்டோபர்",
  "நவம்பர்",
  "டிசம்பர்",
];

const MONTHS_HI = [
  "जनवरी",
  "फ़रवरी",
  "मार्च",
  "अप्रैल",
  "मई",
  "जून",
  "जुलाई",
  "अगस्त",
  "सितंबर",
  "अक्तूबर",
  "नवंबर",
  "दिसंबर",
];

const METRIC_LABELS: Record<string, string> = {
  hemoglobin: "Hemoglobin",
  hba1c: "HbA1c",
  fasting_glucose: "Fasting Glucose",
  random_glucose: "Random Glucose",
  creatinine: "Creatinine",
  blood_urea: "Blood Urea",
  urea: "Blood Urea",
  bun: "Blood Urea Nitrogen (BUN)",
  egfr: "eGFR",
  bilirubin: "Bilirubin",
  sodium: "Sodium",
  potassium: "Potassium",
  total_cholesterol: "Total Cholesterol",
  platelets: "Platelets",
  wbc: "WBC",
  tsh: "TSH",
};

export function humanizeMetricName(raw: string): string {
  const key = raw.trim().toLowerCase();
  if (METRIC_LABELS[key]) return METRIC_LABELS[key];
  return raw
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export function normalizeMedrasBrandReference(transcript: string): string {
  return transcript
    .replace(/\b((?:hi|hello|hey)\s*,?\s+)madras\b/gi, "$1MEDRAS")
    .replace(/\bmadras(?=\s+(?:app|ai|assistant)\b)/gi, "MEDRAS");
}

export function formatIsoDateForSpeech(iso: string, lang: SupportedLanguage): string {
  const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?/);
  if (!m) return iso;
  const year = m[1];
  const monthIdx = Math.max(0, Math.min(11, parseInt(m[2], 10) - 1));
  const day = parseInt(m[3], 10);
  const monthList = lang === "ta" ? MONTHS_TA : lang === "hi" ? MONTHS_HI : MONTHS_EN;
  const datePart =
    lang === "ta"
      ? `${monthList[monthIdx]} ${day}, ${year}`
      : `${monthList[monthIdx]} ${day}, ${year}`;

  if (m[4] && m[5]) {
    let hh = parseInt(m[4], 10);
    const mm = m[5];
    const ampm = hh >= 12 ? "PM" : "AM";
    hh = hh % 12 || 12;
    const clock = mm === "00" ? `${hh} ${ampm}` : `${hh}:${mm} ${ampm}`;
    return lang === "ta"
      ? `${datePart}, ${clock}`
      : lang === "hi"
        ? `${datePart}, ${clock}`
        : `${datePart} at ${clock}`;
  }
  return datePart;
}

/**
 * Strips Markdown, URLs, JSON syntax, internal IDs, and harsh technical symbols
 * while preserving exact numbers, clinical terms, and units.
 */
export function sanitizeForSpeech(raw: string, lang: SupportedLanguage = "en"): string {
  if (!raw) return "";
  let s = raw;

  // Remove markdown links [label](url) -> label
  s = s.replace(/\[([^\]]+)\]\((?:https?:\/\/|\/)[^)]+\)/g, "$1");
  // Remove raw URLs
  s = s.replace(/https?:\/\/\S+/gi, "");
  // Remove JSON-looking blobs if accidentally present
  s = s.replace(/\{[^}]{2,}\}/g, " ");
  // Remove internal opaque document/task IDs
  s = s.replace(/\b(?:doc|tsk|obs|med|sp|pg|aud|tb|bil|cns)-[a-f0-9]{6,}\b/gi, "");
  // Strip Markdown formatting markers
  s = s.replace(/[*_`~#>]/g, "");
  // Replace raw snake_case metric tokens
  s = s.replace(/\b([a-z]+_[a-z_]+)\b/g, (m) => humanizeMetricName(m));
  // Strip raw machine error/status tokens and full ISO fractional timestamps
  s = s.replace(/\b(?:unclear_query|missing_evidence|provider_unavailable|internal_error)\b/gi, "");
  s = s.replace(/\bHTTP\s+\d{3}\b/gi, "");
  // Expand ISO dates/datetimes (including optional fractional seconds) to natural spoken form
  s = s.replace(
    /\b\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:[+-]\d{2}:\d{2}|Z)?)?\b/g,
    (d) => formatIsoDateForSpeech(d, lang)
  );
  // Replace arrows, pipes, and excessive brackets cleanly
  s = s.replace(/\s*(?:→|->)\s*/g, ", to ");
  s = s.replace(/\s*\|\s*/g, ". ");
  s = s.replace(/[\[\]]/g, "");
  s = s.replace(/\s*·\s*/g, ", ");
  s = s.replace(/\s*\(Asia\/Kolkata\)/gi, " IST");
  s = s.replace(/%/g, " percent");

  // Deduplicate exact repeated sentences
  const seen = new Set<string>();
  const uniqueSentences: string[] = [];
  for (const part of s.split(/(?<=[.!?।])\s+/)) {
    const clean = part.trim();
    if (!clean) continue;
    const norm = clean.toLowerCase();
    if (seen.has(norm)) continue;
    seen.add(norm);
    uniqueSentences.push(clean);
  }
  return uniqueSentences.join(" ").replace(/\s{2,}/g, " ").trim();
}

function formatComparisonsConversational(
  comparisons: ComparisonItem[],
  lang: SupportedLanguage,
  verbosity: "concise" | "detailed"
): string {
  const compatibleSeries = comparisons.filter((c) => c.compatible && c.points.length >= 2);
  const singleReadings = comparisons.filter((c) => c.compatible && c.points.length === 1);
  const reviewMetrics = Array.from(
    new Set(
      comparisons
        .filter((c) => !c.compatible)
        .map((c) => humanizeMetricName(c.canonical_metric))
    )
  );

  const parts: string[] = [];

  for (const c of compatibleSeries) {
    const name = humanizeMetricName(c.canonical_metric);
    const first = c.points[0];
    const last = c.points[c.points.length - 1];
    const unit = c.unit === "%" ? "percent" : c.unit || "";
    const diff = c.delta ?? 0;
    const absDiff = Math.abs(diff);

    if (lang === "ta") {
      const dir = diff > 0 ? "அதிகரிச்சிருக்கு" : diff < 0 ? "குறைஞ்சிருக்கு" : "மாறாமல் இருக்கு";
      if (verbosity === "detailed") {
        const d1 = formatIsoDateForSpeech(first.date, "ta");
        const d2 = formatIsoDateForSpeech(last.date, "ta");
        parts.push(
          `${name} அளவு ${d1} அன்று ${first.value_text} ${unit}-ல் இருந்து, ${d2} அன்று ${last.value_text} ${unit} ஆக ${absDiff} ${dir}.`
        );
      } else {
        parts.push(
          `உங்க ${name} ${first.value_text}-ல இருந்து ${last.value_text} ${unit} ஆக, ${absDiff} ${dir}.`
        );
      }
    } else if (lang === "hi") {
      const dir = diff > 0 ? "बढ़ा है" : diff < 0 ? "कम हुआ है" : "स्थिर है";
      parts.push(
        `आपकी ${name} रिपोर्ट में मान ${first.value_text} से ${last.value_text} ${unit} होकर ${absDiff} ${dir}.`
      );
    } else {
      const dir = diff > 0 ? `up by ${absDiff}` : diff < 0 ? `down by ${absDiff}` : "unchanged";
      if (verbosity === "detailed") {
        const d1 = formatIsoDateForSpeech(first.date, "en");
        const d2 = formatIsoDateForSpeech(last.date, "en");
        parts.push(
          `Your ${name} went from ${first.value_text} ${unit} on ${d1} to ${last.value_text} ${unit} on ${d2}, which is ${dir}.`
        );
      } else {
        parts.push(
          `Your ${name} moved from ${first.value_text} to ${last.value_text} ${unit}, ${dir}.`
        );
      }
    }
  }

  if (verbosity === "detailed") {
    for (const c of singleReadings) {
      const name = humanizeMetricName(c.canonical_metric);
      const pt = c.points[0];
      const unit = pt.unit === "%" ? "percent" : pt.unit || "";
      const dateStr = formatIsoDateForSpeech(pt.date, lang);
      if (lang === "ta") {
        parts.push(`${name}: ${dateStr} அன்று ${pt.value_text} ${unit} பதிவு உள்ளது.`);
      } else {
        parts.push(`${name} has one recorded value of ${pt.value_text} ${unit} on ${dateStr}.`);
      }
    }
  }

  if (reviewMetrics.length > 0) {
    const joined = reviewMetrics.join(", ");
    if (lang === "ta") {
      parts.push(
        `${joined} அளவுகளில் unit வித்தியாசம் அல்லது missing value இருக்கிறதால், அவற்றை நேரடியாக ஒப்பிடாமல் உங்கள் doctor-கிட்ட சரிபார்க்கவும்.`
      );
    } else if (lang === "hi") {
      parts.push(
        `${joined} में यूनिट का अंतर या अधूरा मान है, इसलिए कृपया इन्हें डॉक्टर से जांच करवाएं।`
      );
    } else {
      parts.push(
        `${joined} has differing units or a missing value across reports, so I have kept those separate for your doctor to review.`
      );
    }
  }

  return parts.join(" ").trim();
}

/**
 * Produces a natural, culturally tuned conversational speech payload from a backend QueryResponse.
 * Separate from the detailed written text while preserving every critical number and instruction.
 */
export function buildConversationalSpeech(
  res: QueryResponse,
  langOverride?: SupportedLanguage,
  verbosity: "concise" | "detailed" = "concise"
): string {
  const rawLang = langOverride || (res.language as SupportedLanguage) || "en";
  const lang: SupportedLanguage = rawLang.startsWith("ta")
    ? "ta"
    : rawLang.startsWith("hi")
      ? "hi"
      : "en";

  if (res.emergency_escalation) {
    return sanitizeForSpeech(res.spoken_summary || res.answer, lang);
  }

  if (
    verbosity === "concise" &&
    res.intent !== "appointment_schedule" &&
    res.speakable_answer?.trim()
  ) {
    return res.speakable_answer.trim();
  }

  if (res.intent === "historical_comparison" && res.comparisons && res.comparisons.length > 0) {
    const formatted = formatComparisonsConversational(res.comparisons, lang, verbosity);
    if (formatted) {
      if (verbosity === "detailed" && res.citations.length > 0) {
        const docTitle = sanitizeForSpeech(res.citations[0].document_title, lang);
        const tail =
          lang === "ta"
            ? `இது ${docTitle}, பக்கம் ${res.citations[0].page} அடிப்படையில் உள்ளது.`
            : `This is based on ${docTitle}, page ${res.citations[0].page}.`;
        return `${formatted} ${tail}`;
      }
      return formatted;
    }
  }

  if (res.intent === "appointment_schedule" && res.action_proposal) {
    const task = res.action_proposal;
    const when = task.scheduled_at
      ? formatIsoDateForSpeech(task.scheduled_at, lang)
      : lang === "ta"
        ? "குறிப்பிட்ட தேதி இல்லை"
        : "an unspecified date";

    if (task.date_ambiguous) {
      if (lang === "ta") {
        return `உங்க record-ல ${when} அன்று follow-up இருக்கு, ஆனா clock time குறிப்பிடல. All-day reminder-ஆ calendar-ல add பண்ணட்டுமா?`;
      }
      if (lang === "hi") {
        return `आपके रिकॉर्ड में ${when} को फॉलो-अप लिखा है, लेकिन समय नहीं है। क्या मैं इसे पूरे दिन के रिमाइंडर के रूप में जोड़ दूं?`;
      }
      return `Your record lists a follow-up on ${when}, with no clock time mentioned. Would you like me to save it as an all-day reminder, or do you want to enter a specific time?`;
    }

    if (lang === "ta") {
      return `உங்க next follow-up ${when} அன்று இருக்கு. இதை Care Calendar-ல add பண்ண confirm பண்ணுங்க — Yes, add pannunga என்று சொல்லுங்க.`;
    }
    if (lang === "hi") {
      return `आपकी अगली अपॉइंटमेंट ${when} को है। कैलेंडर में जोड़ने के लिए कृपया पुष्टि करें।`;
    }
    return `Your documented follow-up is on ${when}. Please say yes or tap confirm if you'd like me to save it to your calendar.`;
  }

  if (!res.grounded) {
    if (lang === "ta") {
      return "இந்தக் கேள்விக்கான நேரடி தகவல் உங்க uploaded documents-ல இல்லை. நான் யூகம் சொல்ல முடியாது — தயவுசெய்து உங்கள் doctor-கிட்ட கேட்டு உறுதிப்படுத்துங்க.";
    }
    if (lang === "hi") {
      return "इस प्रश्न की स्पष्ट जानकारी आपके अपलोड किए गए दस्तावेज़ों में नहीं मिली। कृपया अपने डॉक्टर से पुष्टि करें।";
    }
    return "That isn't documented in your uploaded records, so I won't guess. Please ask your doctor directly.";
  }

  const base = sanitizeForSpeech(res.spoken_summary || res.answer, lang);
  if (verbosity === "concise" && base.length > 260) {
    const sentences = base.split(/(?<=[.!?।])\s+/);
    const short = sentences.slice(0, 2).join(" ");
    return short.length >= 40 ? short : base.slice(0, 240);
  }
  return base;
}

export function buildTeachBackSpeech(res: TeachBackResult, language: string): string {
  const lang: SupportedLanguage = language.startsWith("ta")
    ? "ta"
    : language.startsWith("hi")
      ? "hi"
      : "en";
  if (res.status === "mismatch") {
    const expected = sanitizeForSpeech(res.expected_instruction, lang);
    if (lang === "ta") {
      return `கவனிக்கவும், சின்ன வித்தியாசம் இருக்கு. உங்க record-ல ${expected} என்று இருக்கு. தயவுசெய்து மீண்டும் சொல்லுங்க அல்லது doctor-கிட்ட confirm பண்ணுங்க.`;
    }
    return `Careful, there is a timing mismatch. Your record says ${expected}. Please repeat that once more or check with your pharmacist.`;
  }
  if (res.status === "matched") {
    if (lang === "ta") {
      return `சரியா சொன்னீங்க! ${sanitizeForSpeech(res.expected_instruction, "ta")}.`;
    }
    return `That matches your prescription: ${sanitizeForSpeech(res.expected_instruction, "en")}.`;
  }
  return sanitizeForSpeech(res.explanation, lang);
}

/**
 * Splits spoken text into clean sentence chunks without breaking decimal numbers (e.g. 7.8, 12.6)
 * or common clinical abbreviations (Dr., Rs., Ref.).
 */
export function splitIntoSpeechChunks(text: string): string[] {
  const clean = text.trim();
  if (!clean) return [];

  // Temporarily protect decimals like 11.2 and abbreviations like Dr.
  const protectedText = clean
    .replace(/(\d)\.(\d)/g, "$1__DOT__$2")
    .replace(/\b(Dr|Mr|Mrs|Ms|Rs|Ref|No)\./gi, "$1__ABBR__");

  const sentences = protectedText.split(/(?<=[.!?।])\s+/);
  const chunks: string[] = [];
  for (const raw of sentences) {
    const sentence = raw.replace(/__DOT__/g, ".").replace(/__ABBR__/g, ".").trim();
    if (!sentence) continue;
    if (sentence.length <= 2500) {
      chunks.push(sentence);
      continue;
    }

    let current = "";
    for (const word of sentence.split(/\s+/)) {
      if (current && current.length + word.length + 1 > 2500) {
        chunks.push(current);
        current = "";
      }
      current = current ? `${current} ${word}` : word;
    }
    if (current) chunks.push(current);
  }
  return chunks;
}
