import { ProviderStatusPayload, ProviderVoiceOption, SupportedLanguage } from "@/lib/api";

export type DeliveryPreset = "natural" | "measured" | "elder";

export interface VoiceQualityFeedbackEntry {
  id: string;
  provider: string;
  voiceLabel: string;
  language: SupportedLanguage;
  rating: number; // 1..5
  comment: string;
  createdAt: string;
}

export interface VoicePreferences {
  deliveryPreset: DeliveryPreset;
  pace: number;
  verbosity: "concise" | "detailed";
  autoResumeMic: boolean;
  preferredBrowserVoices: Partial<Record<SupportedLanguage, string>>;
  preferredBackendVoices: Partial<Record<SupportedLanguage, string>>;
}

export interface RankedBrowserVoice {
  voice: SpeechSynthesisVoice;
  score: number;
  qualityHint: string;
}

const PREFS_KEY = "medras_voice_studio_prefs_v1";

export const DEFAULT_VOICE_PREFS: VoicePreferences = {
  deliveryPreset: "natural",
  pace: 1.0,
  verbosity: "concise",
  autoResumeMic: false,
  preferredBrowserVoices: {},
  preferredBackendVoices: { ta: "gokul_ta_narration" },
};

export const PRESET_RATES: Record<DeliveryPreset, { pace: number; label: string; desc: string }> = {
  natural: {
    pace: 1.0,
    label: "Natural Conversational",
    desc: "Warm, balanced clinic-companion cadence",
  },
  measured: {
    pace: 0.88,
    label: "Clear & Measured",
    desc: "Slightly slower for lab numbers & medicine names",
  },
  elder: {
    pace: 0.78,
    label: "Elder-Friendly Slow",
    desc: "Gentle pacing with clear pauses between facts",
  },
};

export const VOICE_SAMPLE_PASSAGES: Record<
  SupportedLanguage,
  { title: string; text: string }
> = {
  ta: {
    title: "Tamil + English Medical Code-Switch",
    text: "வணக்கம். உங்க latest blood report-ல HbA1c 7.8 percent-ல இருந்து 6.9 percent ஆக குறைஞ்சிருக்கு. Medicine A 500 mg மாத்திரையை சாப்பாட்டுக்குப் பின் தினமும் ஒரு முறை எடுத்துக்கோங்க.",
  },
  en: {
    title: "Indian English Clinical Readout",
    text: "Hello. In your latest lab report, HbA1c improved from 7.8 to 6.9 percent. Your follow-up visit is documented for December 5, 2026 at 10 AM.",
  },
  hi: {
    title: "Hindi + English Care Update",
    text: "नमस्ते। आपकी ताज़ा रिपोर्ट में HbA1c 7.8 प्रतिशत से घटकर 6.9 प्रतिशत हो गया है। Medicine A नाश्ते के बाद दिन में एक बार लें।",
  },
};

export function loadVoicePreferences(): VoicePreferences {
  if (typeof window === "undefined" || !window.localStorage) {
    return DEFAULT_VOICE_PREFS;
  }
  try {
    const raw = window.localStorage.getItem(PREFS_KEY);
    if (!raw) return DEFAULT_VOICE_PREFS;
    const parsed = JSON.parse(raw) as Partial<VoicePreferences>;
    const preferences: VoicePreferences = {
      deliveryPreset:
        parsed.deliveryPreset && parsed.deliveryPreset in PRESET_RATES
          ? parsed.deliveryPreset
          : DEFAULT_VOICE_PREFS.deliveryPreset,
      pace:
        typeof parsed.pace === "number" && Number.isFinite(parsed.pace)
          ? Math.max(0.7, Math.min(1.25, parsed.pace))
          : DEFAULT_VOICE_PREFS.pace,
      verbosity: parsed.verbosity === "detailed" ? "detailed" : "concise",
      autoResumeMic: parsed.autoResumeMic === true,
      preferredBrowserVoices: {
        ...(parsed.preferredBrowserVoices || {}),
      },
      preferredBackendVoices: {
        ...(parsed.preferredBackendVoices || {}),
      },
    };
    saveVoicePreferences(preferences);
    return preferences;
  } catch {
    return DEFAULT_VOICE_PREFS;
  }
}

export function saveVoicePreferences(prefs: VoicePreferences): void {
  if (typeof window === "undefined" || !window.localStorage) return;
  try {
    window.localStorage.setItem(
      PREFS_KEY,
      JSON.stringify({
        deliveryPreset: prefs.deliveryPreset,
        pace: prefs.pace,
        verbosity: prefs.verbosity,
        autoResumeMic: prefs.autoResumeMic,
        preferredBrowserVoices: prefs.preferredBrowserVoices,
        preferredBackendVoices: prefs.preferredBackendVoices,
      })
    );
  } catch {
    // ignore storage quota errors
  }
}

export function resetVoicePreferences(): VoicePreferences {
  saveVoicePreferences(DEFAULT_VOICE_PREFS);
  return DEFAULT_VOICE_PREFS;
}

/**
 * Ranks installed OS/browser voices honestly without ever pretending a missing language exists.
 */
export function rankBrowserVoices(
  voices: SpeechSynthesisVoice[],
  lang: SupportedLanguage
): RankedBrowserVoice[] {
  const prefix = lang === "ta" ? "ta" : lang === "hi" ? "hi" : "en";
  const targetLocale = lang === "ta" ? "ta-in" : lang === "hi" ? "hi-in" : "en-in";

  const matching = voices.filter((v) => {
    const vl = v.lang.toLowerCase();
    return vl.startsWith(prefix);
  });

  return matching
    .map((voice) => {
      const vl = voice.lang.toLowerCase();
      const name = voice.name.toLowerCase();
      let score = 10;
      const hints: string[] = [];

      if (vl === targetLocale) {
        score += 40;
        hints.push(lang === "en" ? "Indian English" : lang === "ta" ? "Tamil (India)" : "Hindi (India)");
      } else if (lang === "en" && (vl === "en-gb" || vl === "en-au")) {
        score += 10;
      }

      if (name.includes("natural") || name.includes("neural") || name.includes("online")) {
        score += 35;
        hints.push("Neural/Natural");
      } else if (name.includes("enhanced") || name.includes("premium")) {
        score += 30;
        hints.push("Enhanced");
      } else if (name.includes("google")) {
        score += 24;
        hints.push("Google Voice");
      } else if (
        name.includes("lekha") ||
        name.includes("vani") ||
        name.includes("rishi") ||
        name.includes("veena") ||
        name.includes("valluvar")
      ) {
        score += 26;
        hints.push("Regional OS Voice");
      } else if (name.includes("compact") || name.includes("fred") || name.includes("albert")) {
        score -= 15;
        hints.push("Basic Synth");
      }

      if (voice.localService) {
        hints.push("On-device");
      } else {
        hints.push("Network");
      }

      return {
        voice,
        score,
        qualityHint: hints.join(" · ") || voice.lang,
      };
    })
    .sort((a, b) => b.score - a.score);
}

function formatPersonaLabel(id: string, model: string): string {
  const parts = id.split("_").filter(Boolean);
  const name = parts[0] ? parts[0].charAt(0).toUpperCase() + parts[0].slice(1) : id;
  const tagMap: Record<string, string> = {
    ta: "Tamil",
    en: "English",
    hi: "Hindi",
    enhi: "Bilingual EN/HI",
    narration: "Narration",
    customer: "Care Support",
    edtech: "Clear Explainer",
    conversational: "Conversational",
    ads: "Expressive",
  };
  const rest = parts
    .slice(1)
    .map((p) => tagMap[p.toLowerCase()] || p)
    .join(" · ");
  return rest ? `${name} (${rest}) · ${model}` : `${name} · ${model}`;
}

/**
 * Extracts only actually supported backend voices reported by `/providers/status`.
 * Reads both structured `voices`/`supported_voices` and `personas` (`bulbul:v4-flash`, `bulbul:v3`).
 * Never invents backend voice IDs.
 */
export function getBackendSupportedVoices(
  providers: ProviderStatusPayload | null,
  lang?: SupportedLanguage
): ProviderVoiceOption[] {
  const tts = providers?.speech?.backend_tts;
  if (!tts) return [];

  const collected: ProviderVoiceOption[] = [];
  const seen = new Set<string>();

  const explicitList = tts.voices || tts.supported_voices || [];
  for (const item of explicitList) {
    if (!item?.id || seen.has(item.id)) continue;
    seen.add(item.id);
    collected.push(item);
  }

  const personas = tts.personas;
  if (personas) {
    const v4 = personas["bulbul:v4-flash"];
    if (v4 && typeof v4 === "object" && !Array.isArray(v4)) {
      for (const [bcp47, speakerIds] of Object.entries(v4)) {
        if (!Array.isArray(speakerIds)) continue;
        for (const id of speakerIds) {
          if (!id || seen.has(`${id}::v4`)) continue;
          seen.add(`${id}::v4`);
          const segs = id.split("_");
          collected.push({
            id,
            name: segs[0] || id,
            label: formatPersonaLabel(id, "bulbul:v4-flash"),
            language: bcp47,
            model: "bulbul:v4-flash",
            style: segs[2] || "conversational",
          });
        }
      }
    }
    const v3 = personas["bulbul:v3"];
    if (Array.isArray(v3)) {
      for (const id of v3) {
        if (!id || seen.has(`${id}::v3`)) continue;
        seen.add(`${id}::v3`);
        collected.push({
          id,
          name: id,
          label: formatPersonaLabel(id, "bulbul:v3"),
          language: "ta-IN / en-IN / hi-IN",
          model: "bulbul:v3",
          style: "general",
        });
      }
    }
  }

  if (!lang) return collected;
  return collected.filter((v) => {
    if (!v.language) return true;
    const low = v.language.toLowerCase();
    // Multilingual v3 catalog supports all three target languages
    if (low.includes("/")) return low.includes(`${lang}-`);
    return low.startsWith(lang);
  });
}
