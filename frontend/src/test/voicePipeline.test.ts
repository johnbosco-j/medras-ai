import { afterEach, describe, expect, it, vi } from "vitest";
import {
  QueryResponse,
  ProviderStatusPayload,
} from "@/lib/api";
import {
  buildConversationalSpeech,
  normalizeMedrasBrandReference,
  splitIntoSpeechChunks,
} from "@/lib/speechFormatter";
import { DEFAULT_VOICE_PREFS, loadVoicePreferences } from "@/lib/voicePreferences";
import { VoicePlaybackController } from "@/lib/voiceEngine";

function providerStatus(configured: boolean): ProviderStatusPayload {
  return {
    keyless_ready: true,
    ocr: { available: false, engines: [], tesseract_installed: false },
    retrieval: { mode: "local", available: true },
    speech: {
      backend_stt: { provider: "sarvam", configured, status: configured ? "ready" : "key_not_set" },
      backend_tts: {
        provider: "sarvam",
        configured,
        status: configured ? "ready" : "key_not_set",
        preferred_model: "bulbul:v4-flash",
        voices: [
          {
            id: "gokul_ta_narration",
            name: "Gokul",
            label: "Gokul (Tamil · Narration)",
            language: "ta-IN",
            model: "bulbul:v4-flash",
            style: "narration",
          },
        ],
      },
    },
    llm: { provider: "none", configured: false, status: "key_not_set" },
    calendar: {
      local_calendar: { available: true, timezone: "Asia/Kolkata" },
      ics_export: { available: true },
      google_calendar: { configured: false, status: "key_not_set" },
    },
  };
}

function response(overrides: Partial<QueryResponse> = {}): QueryResponse {
  return {
    answer: "Creatinine changed from 1.1 to 1.4.",
    spoken_summary: "Creatinine changed from 1.1 to 1.4.",
    language: "en",
    intent: "historical_comparison",
    grounded: true,
    citations: [],
    comparisons: [],
    unresolved_uncertainties: [],
    emergency_escalation: false,
    safety_notice: "",
    ...overrides,
  };
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe("speech response and chunk preparation", () => {
  it("normalizes the brand only in clear app-reference contexts", () => {
    expect(normalizeMedrasBrandReference("Hello Madras, show my lab report")).toBe(
      "Hello MEDRAS, show my lab report"
    );
    expect(normalizeMedrasBrandReference("Open the Madras app")).toBe(
      "Open the MEDRAS app"
    );
    expect(normalizeMedrasBrandReference("I visited Madras last year")).toBe(
      "I visited Madras last year"
    );
    expect(normalizeMedrasBrandReference("Madras")).toBe("Madras");
  });

  it("uses the backend speakable field for concise, grounded responses", () => {
    expect(
      buildConversationalSpeech(
        response({
          speakable_answer: "Do not change 1.1 mg; the new value is 1.4 mg.",
        })
      )
    ).toBe("Do not change 1.1 mg; the new value is 1.4 mg.");
  });

  it("keeps appointment speech explicitly confirm-before-save", () => {
    const appointment = {
      id: "tsk-synthetic",
      page_number: 1,
      task_type: "appointment",
      title: "Follow-up",
      generic_title: "Healthcare follow-up",
      scheduled_at: "2026-12-05T10:00:00+05:30",
      all_day: false,
      timezone: "Asia/Kolkata",
      date_ambiguous: false,
      status: "proposed",
      google_sync_status: "not_requested",
      source_snippet: "Synthetic follow-up",
    };

    const spoken = buildConversationalSpeech(
      response({
        intent: "appointment_schedule",
        action_proposal: appointment,
        speakable_answer: "Add the follow-up to the calendar.",
      })
    );

    expect(spoken).toMatch(/Please say yes or tap confirm/i);
    expect(spoken).toContain("December 5, 2026");
  });

  it("preserves decimal medical values while splitting overlong speech at word boundaries", () => {
    const text = `HbA1c is 6.9. ${"clinical information ".repeat(140)}`;
    const chunks = splitIntoSpeechChunks(text);
    expect(chunks.length).toBeGreaterThan(1);
    expect(chunks.every((chunk) => chunk.length <= 2500)).toBe(true);
    expect(chunks.join(" ")).toContain("6.9");
    expect(chunks.every((chunk) => !chunk.endsWith("clinical informatio"))).toBe(true);
  });
});

describe("voice preference privacy", () => {
  it("uses Gokul Tamil at natural 1.0x for fresh preferences and preserves saved choices", () => {
    expect(loadVoicePreferences().pace).toBe(1.0);
    expect(loadVoicePreferences().preferredBackendVoices.ta).toBe("gokul_ta_narration");

    localStorage.setItem(
      "medras_voice_studio_prefs_v1",
      JSON.stringify({
        ...DEFAULT_VOICE_PREFS,
        pace: 0.84,
        preferredBackendVoices: { ta: "vijay_ta_narration" },
      })
    );
    const saved = loadVoicePreferences();
    expect(saved.pace).toBe(0.84);
    expect(saved.preferredBackendVoices.ta).toBe("vijay_ta_narration");
  });

  it("migrates legacy free-text feedback out of localStorage", () => {
    localStorage.setItem(
      "medras_voice_studio_prefs_v1",
      JSON.stringify({
        ...DEFAULT_VOICE_PREFS,
        feedbackLog: [{ comment: "private medical details" }],
      })
    );

    const preferences = loadVoicePreferences();
    const stored = JSON.parse(localStorage.getItem("medras_voice_studio_prefs_v1") || "{}");
    expect(preferences.pace).toBe(DEFAULT_VOICE_PREFS.pace);
    expect(stored.feedbackLog).toBeUndefined();
  });
});

describe("neural and browser audio lifecycle", () => {
  it("plays backend audio once and reports the active neural provider", async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      void init;
      if (String(input).includes("/auth/session")) {
        return Promise.resolve(
          new Response(JSON.stringify({ profile_id: "DEMO-001" }), { status: 200 })
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            status: "ok",
            provider: "sarvam",
            speaker: "gokul_ta_narration",
            codec: "wav",
            content_type: "audio/wav",
            audio_base64: "AQID",
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        )
      );
    });
    vi.stubGlobal("fetch", fetchMock);
    vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:synthetic-audio");
    const revokeUrl = vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => undefined);
    const audioInstances: Array<{
      play: ReturnType<typeof vi.fn>;
      playbackRate: number;
      onended: (() => void) | null;
      pause: ReturnType<typeof vi.fn>;
      removeAttribute: ReturnType<typeof vi.fn>;
      load: ReturnType<typeof vi.fn>;
      onerror: (() => void) | null;
      onplay: (() => void) | null;
    }> = [];
    class FakeAudio {
      playbackRate = 1;
      onended: (() => void) | null = null;
      onerror: (() => void) | null = null;
      onplay: (() => void) | null = null;
      pause = vi.fn();
      removeAttribute = vi.fn();
      load = vi.fn();
      play = vi.fn(async () => {
        this.onplay?.();
        this.onended?.();
      });

      constructor(src: string) {
        void src;
        audioInstances.push(this);
      }
    }
    vi.stubGlobal("Audio", FakeAudio);
    const telemetry = vi.fn();
    const controller = new VoicePlaybackController();

    await controller.speak({
      text: "Synthetic voice sample.",
      language: "ta",
      profileId: "DEMO-001",
      providers: providerStatus(true),
      prefs: { ...DEFAULT_VOICE_PREFS, pace: 0.88 },
      onTelemetry: telemetry,
    });

    const ttsCall = fetchMock.mock.calls.find(([input]) =>
      String(input).includes("/voice/synthesize")
    );
    expect(ttsCall).toBeDefined();
    const requestBody = JSON.parse(ttsCall?.[1]?.body as string);
    expect(requestBody.speaker).toBe("gokul_ta_narration");
    expect(requestBody.pace).toBe(0.88);
    expect(audioInstances).toHaveLength(1);
    expect(audioInstances[0].play).toHaveBeenCalledTimes(1);
    expect(audioInstances[0].playbackRate).toBe(1);
    expect(revokeUrl).toHaveBeenCalledWith("blob:synthetic-audio");
    expect(telemetry.mock.calls.some(([event]) => event.engine === "backend")).toBe(true);
  });

  it("does not queue a second synthesis request when the first download fails", async () => {
    const synthesize = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) =>
      String(input).includes("/auth/session")
        ? Promise.resolve(
            new Response(JSON.stringify({ profile_id: "DEMO-001" }), { status: 200 })
          )
        : synthesize()
    ));
    class FakeUtterance {
      onend: (() => void) | null = null;
    }
    vi.stubGlobal("SpeechSynthesisUtterance", FakeUtterance);
    const speak = vi.fn((utterance: FakeUtterance) => queueMicrotask(() => utterance.onend?.()));
    vi.stubGlobal("speechSynthesis", { getVoices: () => [], speak, cancel: vi.fn() });
    const text = "A synthetic lab result is available with its source document. ".repeat(3);
    const chunks = splitIntoSpeechChunks(text);
    expect(chunks.length).toBeGreaterThan(1);
    const onError = vi.fn();

    await new VoicePlaybackController().speak({
      text,
      language: "ta",
      profileId: "DEMO-001",
      providers: providerStatus(true),
      prefs: DEFAULT_VOICE_PREFS,
      onError,
    });

    expect(synthesize).toHaveBeenCalledTimes(1);
    expect(speak).toHaveBeenCalledTimes(chunks.length);
    expect(onError).toHaveBeenCalledWith(expect.stringContaining("using browser fallback"));
  });

  it("cancels a pending backend request before it can start audio playback", async () => {
    let requestSignal: AbortSignal | undefined;
    vi.stubGlobal(
      "fetch",
      vi.fn(
        (_input: RequestInfo | URL, init?: RequestInit) =>
          new Promise<Response>((_resolve, reject) => {
            requestSignal = init?.signal as AbortSignal;
            requestSignal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
          })
      )
    );
    const audio = vi.fn();
    vi.stubGlobal("Audio", audio);
    const controller = new VoicePlaybackController();
    const speaking = controller.speak({
      text: "Synthetic sample.",
      language: "ta",
      profileId: "DEMO-001",
      providers: providerStatus(true),
      prefs: DEFAULT_VOICE_PREFS,
    });

    await vi.waitFor(() => expect(requestSignal).toBeDefined());
    controller.stop();
    await speaking;

    expect(requestSignal?.aborted).toBe(true);
    expect(audio).not.toHaveBeenCalled();
  });

  it("stops prior neural playback before starting a repeated utterance", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) =>
        String(input).includes("/auth/session")
          ? Promise.resolve(
              new Response(JSON.stringify({ profile_id: "DEMO-001" }), { status: 200 })
            )
          : Promise.resolve(
              new Response(
                JSON.stringify({
                  status: "ok",
                  provider: "sarvam",
                  speaker: "gokul_ta_narration",
                  codec: "wav",
                  content_type: "audio/wav",
                  audio_base64: "AQID",
                }),
                { status: 200, headers: { "content-type": "application/json" } }
              )
            )
      )
    );
    vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:synthetic-audio");
    vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => undefined);
    const audioInstances: Array<{
      onended: (() => void) | null;
      pause: ReturnType<typeof vi.fn>;
      play: ReturnType<typeof vi.fn>;
    }> = [];
    class FakeAudio {
      onended: (() => void) | null = null;
      onerror: (() => void) | null = null;
      onplay: (() => void) | null = null;
      playbackRate = 1;
      pause = vi.fn();
      removeAttribute = vi.fn();
      load = vi.fn();
      play = vi.fn(async () => undefined);

      constructor(src: string) {
        void src;
        audioInstances.push(this);
      }
    }
    vi.stubGlobal("Audio", FakeAudio);
    const controller = new VoicePlaybackController();
    const options = {
      text: "Synthetic voice sample.",
      language: "ta" as const,
      profileId: "DEMO-001",
      providers: providerStatus(true),
      prefs: DEFAULT_VOICE_PREFS,
    };

    const first = controller.speak(options);
    await vi.waitFor(() => expect(audioInstances).toHaveLength(1));
    const second = controller.speak(options);
    await vi.waitFor(() => expect(audioInstances).toHaveLength(2));
    expect(audioInstances[0].pause).toHaveBeenCalled();

    audioInstances[1].onended?.();
    await Promise.all([first, second]);
  });

  it("recovers from neural audio playback failure with labelled browser speech", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) =>
        String(input).includes("/auth/session")
          ? Promise.resolve(
              new Response(JSON.stringify({ profile_id: "DEMO-001" }), { status: 200 })
            )
          : Promise.resolve(
              new Response(
                JSON.stringify({
                  status: "ok",
                  provider: "sarvam",
                  speaker: "gokul_ta_narration",
                  codec: "wav",
                  content_type: "audio/wav",
                  audio_base64: "AQID",
                }),
                { status: 200, headers: { "content-type": "application/json" } }
              )
            )
      )
    );
    vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:synthetic-audio");
    vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => undefined);
    class FailedAudio {
      onended: (() => void) | null = null;
      onerror: (() => void) | null = null;
      onplay: (() => void) | null = null;
      playbackRate = 1;
      pause = vi.fn();
      removeAttribute = vi.fn();
      load = vi.fn();
      play = vi.fn(async () => this.onerror?.());

      constructor(src: string) {
        void src;
      }
    }
    class FakeUtterance {
      onstart: (() => void) | null = null;
      onend: (() => void) | null = null;
      onerror: ((event: { error: string }) => void) | null = null;
      lang = "";
      rate = 1;
      pitch = 1;
      voice: SpeechSynthesisVoice | null = null;
    }
    vi.stubGlobal("Audio", FailedAudio);
    vi.stubGlobal("SpeechSynthesisUtterance", FakeUtterance);
    const speak = vi.fn((utterance: FakeUtterance) => {
      setTimeout(() => utterance.onend?.(), 0);
    });
    Object.defineProperty(window, "speechSynthesis", {
      configurable: true,
      value: { getVoices: () => [], speak, cancel: vi.fn() },
    });
    const telemetry = vi.fn();
    const onError = vi.fn();
    const controller = new VoicePlaybackController();

    await controller.speak({
      text: "Synthetic fallback sample.",
      language: "en",
      profileId: "DEMO-001",
      providers: providerStatus(true),
      prefs: DEFAULT_VOICE_PREFS,
      onTelemetry: telemetry,
      onError,
    });

    expect(speak).toHaveBeenCalledTimes(1);
    expect(telemetry.mock.calls.some(([event]) => event.engine === "browser")).toBe(true);
    expect(onError).toHaveBeenCalledWith(
      expect.stringContaining("using browser fallback")
    );
  });

  it("labels keyless browser TTS as fallback and allows it to be stopped", async () => {
    class FakeUtterance {
      onstart: (() => void) | null = null;
      onend: (() => void) | null = null;
      onerror: ((event: { error: string }) => void) | null = null;
      lang = "";
      rate = 1;
      pitch = 1;
      voice: SpeechSynthesisVoice | null = null;

      constructor(text: string) {
        void text;
      }
    }
    vi.stubGlobal("SpeechSynthesisUtterance", FakeUtterance);
    const speak = vi.fn((value: FakeUtterance) => value.onstart?.());
    const cancel = vi.fn();
    Object.defineProperty(window, "speechSynthesis", {
      configurable: true,
      value: { getVoices: () => [], speak, cancel },
    });
    const telemetry = vi.fn();
    const controller = new VoicePlaybackController();
    const speaking = controller.speak({
      text: "Synthetic browser fallback.",
      language: "en",
      profileId: "DEMO-001",
      providers: providerStatus(false),
      prefs: DEFAULT_VOICE_PREFS,
      onTelemetry: telemetry,
    });

    await vi.waitFor(() => expect(speak).toHaveBeenCalledTimes(1));
    expect(telemetry.mock.calls.some(([event]) => event.providerLabel.includes("Browser Web Speech Fallback"))).toBe(true);
    controller.stop();
    await speaking;

    expect(cancel).toHaveBeenCalled();
  });
});
