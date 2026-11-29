import { afterEach, describe, expect, it, vi } from "vitest";
import {
  createRecordedAudioFile,
  requestMicrophoneStream,
  transcribeRecordedAudio,
} from "@/lib/voiceCapture";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("microphone capture and Sarvam transcription", () => {
  it("reports browser microphone permission denial", async () => {
    const getUserMedia = vi.fn().mockRejectedValue(
      new DOMException("Permission denied", "NotAllowedError")
    );
    vi.stubGlobal("navigator", { mediaDevices: { getUserMedia } });

    await expect(requestMicrophoneStream()).rejects.toMatchObject({
      name: "NotAllowedError",
    });
    expect(getUserMedia).toHaveBeenCalledWith({ audio: true });
  });

  it("packages recorded browser chunks using the recorder's real MIME type", () => {
    const file = createRecordedAudioFile(
      [new Blob([new Uint8Array([1, 2, 3])], { type: "audio/webm" })],
      "audio/webm;codecs=opus"
    );

    expect(file.name).toBe("speech.webm");
    expect(file.type).toBe("audio/webm;codecs=opus");
    expect(file.size).toBe(3);
  });

  it("sends a captured file to the transcription endpoint and returns its real transcript", async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).includes("/auth/session")) {
        return Promise.resolve(
          new Response(JSON.stringify({ profile_id: "demo-0123456789abcdef0123456789abcdef" }), {
            status: 200,
          })
        );
      }
      const body = init?.body as FormData;
      expect((body.get("file") as File).name).toBe("speech.webm");
      expect(body.get("language")).toBe("ta-IN");
      return Promise.resolve(
        new Response(JSON.stringify({ status: "ok", transcript: "என் ரிப்போர்ட்" }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      );
    });
    vi.stubGlobal("fetch", fetchMock);
    const audio = createRecordedAudioFile(
      [new Blob([new Uint8Array([1, 2, 3])], { type: "audio/webm" })],
      "audio/webm"
    );

    await expect(
      transcribeRecordedAudio(audio, "demo-0123456789abcdef0123456789abcdef", "ta")
    ).resolves.toBe("என் ரிப்போர்ட்");
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes("/voice/transcribe"))).toBe(true);
  });
});
