import { describe, expect, it } from "vitest";
import { getBcp47ForLanguage, parseVoiceDirective } from "@/lib/voiceCommands";

describe("parseVoiceDirective", () => {
  it("routes Tamil, English, and Hindi language switch voice commands", () => {
    expect(parseVoiceDirective("Tamil-la pesunga", false)).toEqual({
      type: "switch_language",
      language: "ta",
    });
    expect(parseVoiceDirective("Switch to English", false)).toEqual({
      type: "switch_language",
      language: "en",
    });
    expect(parseVoiceDirective("Hindi mein baat karo", false)).toEqual({
      type: "switch_language",
      language: "hi",
    });
  });

  it("routes navigation & playback commands accurately", () => {
    expect(parseVoiceDirective("Add my hospital reports", false).type).toBe("open_vault_upload");
    expect(parseVoiceDirective("Show original report", false).type).toBe("open_original_report");
    expect(parseVoiceDirective("Repeat slowly", false).type).toBe("repeat_slowly");
    expect(parseVoiceDirective("Open Emergency Passport", false).type).toBe("open_passport");
    expect(parseVoiceDirective("Show pending tasks", false).type).toBe("open_calendar");
  });

  it("confirms pending calendar action ONLY when an action is awaiting confirmation", () => {
    expect(parseVoiceDirective("Yes, add pannunga", true)).toEqual({
      type: "confirm_pending",
    });
    expect(parseVoiceDirective("Yes, add pannunga", false)).toEqual({
      type: "query",
      text: "Yes, add pannunga",
    });
  });

  it("treats cancel and vendam as explicit cancellation", () => {
    expect(parseVoiceDirective("Cancel pannunga", true).type).toBe("cancel_action");
    expect(parseVoiceDirective("vendam", true).type).toBe("cancel_action");
  });

  it("passes natural Tanglish medical queries through to backend RAG", () => {
    const q = "Ennoda latest blood report-la enna change irukku?";
    expect(parseVoiceDirective(q, false)).toEqual({ type: "query", text: q });
  });
});

describe("getBcp47ForLanguage", () => {
  it("maps ta/hi/en to regional Indian BCP-47 tags", () => {
    expect(getBcp47ForLanguage("ta")).toBe("ta-IN");
    expect(getBcp47ForLanguage("hi")).toBe("hi-IN");
    expect(getBcp47ForLanguage("en")).toBe("en-IN");
  });
});
