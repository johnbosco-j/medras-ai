import { apiFetch, SupportedLanguage } from "@/lib/api";
import { getBcp47ForLanguage } from "@/lib/voiceCommands";

const EXTENSION_BY_MIME_TYPE: Record<string, string> = {
  "audio/aac": "aac",
  "audio/mp4": "m4a",
  "audio/mpeg": "mp3",
  "audio/ogg": "ogg",
  "audio/wav": "wav",
  "audio/webm": "webm",
};

export async function requestMicrophoneStream(): Promise<MediaStream> {
  if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
    throw new Error("Microphone capture is unavailable in this browser or page context.");
  }
  return navigator.mediaDevices.getUserMedia({ audio: true });
}

export function createRecordedAudioFile(chunks: BlobPart[], mimeType: string): File {
  const normalizedMimeType = mimeType.split(";")[0].trim().toLowerCase();
  const extension = EXTENSION_BY_MIME_TYPE[normalizedMimeType];
  if (!extension) {
    throw new Error(`Unsupported microphone recording format: ${mimeType || "unknown"}.`);
  }
  const blob = new Blob(chunks, { type: mimeType });
  if (blob.size === 0) throw new Error("The microphone recording was empty. Please try again.");
  return new File([blob], `speech.${extension}`, { type: mimeType });
}

export async function transcribeRecordedAudio(
  audioFile: File,
  profileId: string,
  language: SupportedLanguage
): Promise<string> {
  const form = new FormData();
  form.append("file", audioFile, audioFile.name);
  form.append("language", getBcp47ForLanguage(language));
  const result = await apiFetch<{ status: string; transcript: string; message?: string }>(
    "/voice/transcribe",
    profileId,
    { method: "POST", body: form }
  );
  if (result.status !== "ok" || !result.transcript.trim()) {
    throw new Error(result.message || "Speech provider returned no transcript.");
  }
  return result.transcript;
}
