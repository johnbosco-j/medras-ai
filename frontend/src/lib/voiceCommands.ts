import { SupportedLanguage } from "@/lib/api";

export type ParsedVoiceDirective =
  | { type: "switch_language"; language: SupportedLanguage }
  | { type: "open_vault_upload" }
  | { type: "open_original_report" }
  | { type: "repeat_slowly" }
  | { type: "explain_detailed" }
  | { type: "open_calendar" }
  | { type: "open_passport" }
  | { type: "open_teachback" }
  | { type: "open_timeline" }
  | { type: "open_graph" }
  | { type: "confirm_pending" }
  | { type: "cancel_action" }
  | { type: "query"; text: string };

/**
 * Deterministic voice command parser supporting English, Tamil, Tanglish, Hindi & Hinglish.
 * Ensures explicit confirmation phrases do not fire spuriously on unrelated medical queries.
 */
export function parseVoiceDirective(
  rawInput: string,
  hasPendingAction: boolean
): ParsedVoiceDirective {
  const q = rawInput.trim();
  const low = q.toLowerCase();

  if (
    low === "cancel" ||
    low === "no" ||
    low === "stop" ||
    low.includes("cancel pannunga") ||
    low.includes("vendam") ||
    low.includes("ரத்து")
  ) {
    return { type: "cancel_action" };
  }

  if (
    low.includes("tamil-la pesunga") ||
    low.includes("tamil la pesunga") ||
    low.includes("switch to tamil") ||
    low.includes("speak in tamil") ||
    low.includes("தமிழில்")
  ) {
    return { type: "switch_language", language: "ta" };
  }

  if (
    low.includes("switch to hindi") ||
    low.includes("hindi mein") ||
    low.includes("hindi-la pesunga") ||
    low.includes("हिन्दी में")
  ) {
    return { type: "switch_language", language: "hi" };
  }

  if (
    low.includes("switch to english") ||
    low.includes("english-la pesunga") ||
    low.includes("speak in english")
  ) {
    return { type: "switch_language", language: "en" };
  }

  if (
    low.includes("add my hospital report") ||
    low.includes("upload report") ||
    low.includes("upload my report") ||
    low.includes("scan my report") ||
    low.includes("ஆவணம் பதிவேற்று")
  ) {
    return { type: "open_vault_upload" };
  }

  if (
    low.includes("show original report") ||
    low.includes("open original report") ||
    low.includes("show source page") ||
    low.includes("அசல் அறிக்கை")
  ) {
    return { type: "open_original_report" };
  }

  if (low.includes("repeat slowly") || low.includes("say again slowly") || low.includes("மெதுவாக")) {
    return { type: "repeat_slowly" };
  }

  if (
    low.includes("explain in detail") ||
    low.includes("read in full") ||
    low.includes("full explanation") ||
    low.includes("விரிவாக")
  ) {
    return { type: "explain_detailed" };
  }

  if (low.includes("emergency passport") || low.includes("my passport")) {
    return { type: "open_passport" };
  }

  if (low.includes("pending tasks") || low.includes("open calendar") || low.includes("show care calendar")) {
    return { type: "open_calendar" };
  }

  if (low.includes("open teach back") || low.includes("open teach-back") || low.includes("start teachback")) {
    return { type: "open_teachback" };
  }

  if (low.includes("show knowledge graph") || low.includes("open graph")) {
    return { type: "open_graph" };
  }

  if (low.includes("show timeline") || low.includes("open timeline")) {
    return { type: "open_timeline" };
  }

  // Only interpret short affirmative phrases as calendar confirmation when an action is awaiting confirmation
  if (
    hasPendingAction &&
    (low === "yes" ||
      low === "confirm" ||
      low === "seri" ||
      low === "aamam" ||
      low.includes("yes, add") ||
      low.includes("yes add") ||
      low.includes("add pannunga") ||
      low.includes("confirm pannunga") ||
      low.includes("உறுதி"))
  ) {
    return { type: "confirm_pending" };
  }

  return { type: "query", text: q };
}

export function getBcp47ForLanguage(lang: SupportedLanguage): string {
  if (lang === "ta") return "ta-IN";
  if (lang === "hi") return "hi-IN";
  return "en-IN";
}
