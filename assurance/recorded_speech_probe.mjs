import { chromium } from "@playwright/test";
import { readFileSync, statSync } from "node:fs";
import { basename, extname, resolve } from "node:path";

const origin = process.env.MEDRAS_LOCAL_URL || "http://localhost:3000";
const audioPath = process.env.MEDRAS_SYNTHETIC_AUDIO_FILE;

if (process.env.MEDRAS_ENABLE_LIVE_STT !== "1") {
  console.error("BLOCKED: set MEDRAS_ENABLE_LIVE_STT=1 to allow one live STT request.");
  process.exit(2);
}
if (!audioPath) {
  console.error("BLOCKED: set MEDRAS_SYNTHETIC_AUDIO_FILE to a synthetic WAV file.");
  process.exit(2);
}

const target = new URL(origin);
if (!["localhost", "127.0.0.1", "::1"].includes(target.hostname)) {
  console.error("BLOCKED: the live STT probe only accepts a local MEDRAS URL.");
  process.exit(2);
}

const audioFile = resolve(audioPath);
const audioStats = statSync(audioFile);
if (
  !audioStats.isFile() ||
  extname(audioFile).toLowerCase() !== ".wav" ||
  !basename(audioFile).toLowerCase().includes("synthetic") ||
  audioStats.size === 0 ||
  audioStats.size > 5 * 1024 * 1024
) {
  console.error("BLOCKED: provide a non-empty synthetic WAV named with 'synthetic', no larger than 5 MiB.");
  process.exit(2);
}

const wavBase64 = readFileSync(audioFile).toString("base64");
const browser = await chromium.launch({ headless: true });

try {
  const context = await browser.newContext({ permissions: ["microphone"] });
  const page = await context.newPage();
  let transcriptionRequests = 0;

  page.on("request", (request) => {
    if (request.url().includes("/api/proxy/voice/transcribe")) transcriptionRequests += 1;
  });
  await page.addInitScript((encodedWav) => {
    navigator.mediaDevices.getUserMedia = async () => {
      const context = new AudioContext();
      const binary = atob(encodedWav);
      const bytes = new Uint8Array(binary.length);
      for (let index = 0; index < binary.length; index += 1) {
        bytes[index] = binary.charCodeAt(index);
      }
      const audio = await context.decodeAudioData(bytes.buffer);
      const destination = context.createMediaStreamDestination();
      const source = context.createBufferSource();
      source.buffer = audio;
      source.connect(destination);
      source.start();
      return destination.stream;
    };
  }, wavBase64);

  await page.goto(`${origin}/app`, { waitUntil: "domcontentloaded", timeout: 30_000 });
  await page.getByRole("heading", { name: /ask your health records/i }).waitFor({ timeout: 30_000 });

  const providers = await page.evaluate(async () => {
    const response = await fetch("/api/proxy/providers/status");
    if (!response.ok) throw new Error(`Provider status returned HTTP ${response.status}`);
    return response.json();
  });
  if (!providers.speech?.backend_stt?.configured) {
    throw new Error("Sarvam STT is not configured on this local application.");
  }

  await page.getByRole("button", { name: "Speak Now" }).click();
  await page
    .getByRole("dialog", { name: /microphone and transcription consent/i })
    .waitFor({ timeout: 5_000 });
  await page.getByRole("button", { name: "Cancel" }).click();
  if (transcriptionRequests !== 0) throw new Error("Cancel unexpectedly started transcription.");

  await page.getByRole("button", { name: "Speak Now" }).click();
  await page
    .getByRole("dialog", { name: /microphone and transcription consent/i })
    .waitFor({ timeout: 5_000 });
  const consentResponse = page.waitForResponse(
    (response) => response.url().includes("/voice-consent"),
    { timeout: 15_000 }
  );
  const transcriptionResponse = page.waitForResponse(
    (response) => response.url().includes("/api/proxy/voice/transcribe"),
    { timeout: 45_000 }
  );
  await page.getByRole("button", { name: "Allow Microphone" }).click();
  const savedConsent = await consentResponse;
  if (!savedConsent.ok()) throw new Error(`Consent save returned HTTP ${savedConsent.status()}.`);
  await page.getByRole("button", { name: "Stop Mic" }).waitFor({ timeout: 15_000 });

  const response = await transcriptionResponse;
  const result = await response.json();
  if (!response.ok() || result.status !== "ok" || !result.transcript?.trim()) {
    throw new Error(`Transcription failed: ${result.message || `HTTP ${response.status()}`}`);
  }
  if (transcriptionRequests !== 1) {
    throw new Error(`Expected one bounded STT request, observed ${transcriptionRequests}.`);
  }

  console.log(
    JSON.stringify({
      status: "PASS",
      capture: "browser MediaRecorder with synthetic WebAudio input; physical microphone not tested",
      input: basename(audioFile),
      provider: result.provider,
      model: result.model,
      transcript: result.transcript,
      transcriptionRequests,
    })
  );
} catch (error) {
  console.error(`FAIL: ${error instanceof Error ? error.message : "Recorded speech probe failed."}`);
  process.exitCode = 1;
} finally {
  await browser.close();
}
