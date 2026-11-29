import {
  ProviderStatusPayload,
  SpeechSynthesizeResponse,
  SupportedLanguage,
  apiFetch,
} from "@/lib/api";
import { splitIntoSpeechChunks } from "@/lib/speechFormatter";
import {
  VoicePreferences,
  getBackendSupportedVoices,
  rankBrowserVoices,
} from "@/lib/voicePreferences";
import { getBcp47ForLanguage } from "@/lib/voiceCommands";

export function createAudioObjectUrl(audioBase64: string, contentType: string): string {
  if (typeof window === "undefined" || !audioBase64) {
    throw new Error("Audio data is empty or unavailable in this browser.");
  }
  const decoded = window.atob(audioBase64);
  if (!decoded.length) throw new Error("Provider returned empty audio data.");
  const bytes = new Uint8Array(decoded.length);
  for (let i = 0; i < decoded.length; i++) bytes[i] = decoded.charCodeAt(i);
  return URL.createObjectURL(new Blob([bytes], { type: contentType }));
}

export interface PlaybackTelemetry {
  isPlaying: boolean;
  engine: "backend" | "browser" | "none";
  providerLabel: string;
  voiceLabel: string;
  chunkIndex: number;
  totalChunks: number;
  progress: number; // 0..1
  autoplayBlocked: boolean;
  errorMessage: string | null;
  lastSpokenText: string;
  lastLanguage: SupportedLanguage;
}

export interface SpeakRequestOptions {
  text: string;
  language: SupportedLanguage;
  profileId: string;
  providers: ProviderStatusPayload | null;
  prefs: VoicePreferences;
  paceOverride?: number;
  voiceOverride?: string;
  onStart?: () => void;
  onAmplitude?: (amp: number) => void;
  onTelemetry?: (t: PlaybackTelemetry) => void;
  onComplete?: () => void;
  onError?: (msg: string) => void;
}

export class VoicePlaybackController {
  private sessionId = 0;
  private activeAudio: HTMLAudioElement | null = null;
  private activePlaybackCancel: (() => void) | null = null;
  private activeRequestController: AbortController | null = null;
  private audioCtx: AudioContext | null = null;
  private rafId = 0;
  private lastOptions: SpeakRequestOptions | null = null;

  public unlockAudioContext(): void {
    if (typeof window === "undefined") return;
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return;
    if (!this.audioCtx) {
      try {
        this.audioCtx = new AudioCtx();
      } catch {
        return;
      }
    }
    if (this.audioCtx.state === "suspended") {
      void this.audioCtx.resume().catch(() => undefined);
    }
  }

  public stop(onAmplitude?: (amp: number) => void): void {
    this.sessionId += 1;
    this.activeRequestController?.abort();
    this.activeRequestController = null;
    const audio = this.activeAudio;
    this.activePlaybackCancel?.();
    this.activePlaybackCancel = null;
    if (this.rafId) {
      cancelAnimationFrame(this.rafId);
      this.rafId = 0;
    }
    if (audio) {
      try {
        audio.pause();
        audio.removeAttribute("src");
        audio.load();
      } catch {
        // Browser media cleanup is best-effort.
      }
      this.activeAudio = null;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      try {
        window.speechSynthesis.cancel();
      } catch {
        // ignore
      }
    }
    if (onAmplitude) onAmplitude(0);
  }

  public async retryLast(): Promise<void> {
    if (this.lastOptions) {
      await this.speak(this.lastOptions);
    }
  }

  public async speak(opts: SpeakRequestOptions): Promise<void> {
    this.lastOptions = opts;
    this.stop(opts.onAmplitude);

    const mySession = this.sessionId;
    const requestController = new AbortController();
    this.activeRequestController = requestController;
    const clean = opts.text.trim();
    if (!clean) {
      this.activeRequestController = null;
      opts.onComplete?.();
      return;
    }

    this.unlockAudioContext();
    const chunks = splitIntoSpeechChunks(clean);
    const total = chunks.length;
    const pace = opts.paceOverride ?? opts.prefs.pace ?? 0.96;

    const backendConfigured = Boolean(opts.providers?.speech?.backend_tts?.configured);
    const backendProviderName = opts.providers?.speech?.backend_tts?.provider || "none";
    const backendVoices = getBackendSupportedVoices(opts.providers, opts.language);
    const chosenBackendVoice =
      opts.voiceOverride ||
      opts.prefs.preferredBackendVoices[opts.language] ||
      backendVoices[0]?.id;
    const chosenBackendOption = backendVoices.find((v) => v.id === chosenBackendVoice);
    const chosenModel =
      chosenBackendOption?.model || opts.providers?.speech?.backend_tts?.preferred_model;

    if (backendConfigured) {
      opts.onStart?.();
      const voiceLabel =
        chosenBackendOption?.label ||
        chosenBackendVoice ||
        `${backendProviderName} neural`;

      try {
        // Sentence-buffered streaming: prefetch chunk i+1 while chunk i plays
        let nextFetch: Promise<SpeechSynthesizeResponse> | null = this.fetchBackendChunk(
          chunks[0],
          opts.language,
          opts.profileId,
          chosenBackendVoice,
          chosenModel,
          pace,
          requestController.signal
        );

        for (let i = 0; i < total; i++) {
          if (mySession !== this.sessionId) return;

          const currentFetch = nextFetch!;
          nextFetch =
            i + 1 < total
              ? this.fetchBackendChunk(
                  chunks[i + 1],
                  opts.language,
                  opts.profileId,
                  chosenBackendVoice,
                  chosenModel,
                  pace,
                  requestController.signal
                )
              : null;

          const ttsRes = await currentFetch;
          if (mySession !== this.sessionId) return;

          if (ttsRes.status !== "ok" || (!ttsRes.audio_base64 && !ttsRes.audio_url)) {
            throw new Error(ttsRes.message || `Backend TTS (${backendProviderName}) unavailable.`);
          }

          opts.onTelemetry?.({
            isPlaying: true,
            engine: "backend",
            providerLabel: `${ttsRes.provider || backendProviderName} Neural TTS`,
            voiceLabel: ttsRes.speaker || ttsRes.voice || voiceLabel,
            chunkIndex: i + 1,
            totalChunks: total,
            progress: (i + 1) / total,
            autoplayBlocked: false,
            errorMessage: null,
            lastSpokenText: clean,
            lastLanguage: opts.language,
          });

          const mime = ttsRes.content_type || (ttsRes.codec === "mp3" ? "audio/mpeg" : "audio/wav");
          const ownsUrl = !ttsRes.audio_url;
          const src = ttsRes.audio_url || createAudioObjectUrl(ttsRes.audio_base64 || "", mime);
          try {
            await this.playAudioUrl(src, mySession, opts.onAmplitude);
          } finally {
            if (ownsUrl) URL.revokeObjectURL(src);
          }
          if (mySession === this.sessionId && i + 1 < total) {
            await new Promise((r) => setTimeout(r, 90));
          }
        }

        if (mySession === this.sessionId) {
          opts.onAmplitude?.(0);
          opts.onTelemetry?.({
            isPlaying: false,
            engine: "backend",
            providerLabel: `${backendProviderName} Neural TTS`,
            voiceLabel,
            chunkIndex: total,
            totalChunks: total,
            progress: 1,
            autoplayBlocked: false,
            errorMessage: null,
            lastSpokenText: clean,
            lastLanguage: opts.language,
          });
          opts.onComplete?.();
        }
        if (this.activeRequestController === requestController) {
          this.activeRequestController = null;
        }
        return;
      } catch (err) {
        if (mySession !== this.sessionId) return;
        if (this.activeRequestController === requestController) {
          this.activeRequestController = null;
        }
        const msg = err instanceof Error ? err.message : "Backend TTS error";
        if (msg === "AUTOPLAY_BLOCKED") {
          opts.onTelemetry?.({
            isPlaying: false,
            engine: "backend",
            providerLabel: `${backendProviderName} Neural TTS`,
            voiceLabel,
            chunkIndex: 0,
            totalChunks: total,
            progress: 0,
            autoplayBlocked: true,
            errorMessage: "Browser blocked automatic audio playback. Tap Play Audio to listen.",
            lastSpokenText: clean,
            lastLanguage: opts.language,
          });
          opts.onError?.("Browser blocked autoplay. Tap Play Audio to hear MEDRAS.");
          return;
        }
        // Explicitly surface backend TTS failure when falling back to browser speech
        opts.onError?.(
          `Backend TTS (${backendProviderName}) unavailable (${msg}); using browser fallback.`
        );
      }
    }

    // Truthful Browser Web Speech Fallback
    if (this.activeRequestController === requestController) {
      this.activeRequestController = null;
    }
    await this.speakViaBrowser(chunks, clean, pace, mySession, opts);
  }

  private async fetchBackendChunk(
    text: string,
    language: SupportedLanguage,
    profileId: string,
    speaker: string | undefined,
    model: string | undefined,
    pace: number,
    signal: AbortSignal
  ): Promise<SpeechSynthesizeResponse> {
    return apiFetch<SpeechSynthesizeResponse>("/voice/synthesize", profileId, {
      method: "POST",
      signal,
      body: JSON.stringify({
        text,
        language,
        ...(speaker ? { speaker } : {}),
        ...(model ? { model } : {}),
        pace,
      }),
    });
  }

  private playAudioUrl(
    src: string,
    mySession: number,
    onAmplitude?: (amp: number) => void
  ): Promise<void> {
    return new Promise((resolve, reject) => {
      if (mySession !== this.sessionId) {
        resolve();
        return;
      }
      const audio = new Audio(src);
      audio.crossOrigin = "anonymous";
      audio.playbackRate = 1;
      this.activeAudio = audio;
      let settled = false;
      let source: MediaElementAudioSourceNode | null = null;

      const finish = (error?: Error) => {
        if (settled) return;
        settled = true;
        audio.onended = null;
        audio.onerror = null;
        if (this.rafId) {
          cancelAnimationFrame(this.rafId);
          this.rafId = 0;
        }
        source?.disconnect();
        if (this.activeAudio === audio) this.activeAudio = null;
        if (this.activePlaybackCancel === cancel) this.activePlaybackCancel = null;
        onAmplitude?.(0);
        if (error) reject(error);
        else resolve();
      };
      const cancel = () => finish();
      this.activePlaybackCancel = cancel;

      // Connect real audio energy meter via Web Audio AnalyserNode
      if (this.audioCtx && onAmplitude) {
        try {
          source = this.audioCtx.createMediaElementSource(audio);
          const analyser = this.audioCtx.createAnalyser();
          analyser.fftSize = 128;
          source.connect(analyser);
          analyser.connect(this.audioCtx.destination);
          const buf = new Uint8Array(analyser.frequencyBinCount);
          const tick = () => {
            if (mySession !== this.sessionId || audio.paused || audio.ended) return;
            analyser.getByteFrequencyData(buf);
            let sum = 0;
            for (let j = 0; j < buf.length; j++) sum += buf[j];
            onAmplitude(Math.min(1, (sum / (buf.length * 255)) * 2.6));
            this.rafId = requestAnimationFrame(tick);
          };
          audio.onplay = () => tick();
        } catch {
          onAmplitude(0.55);
        }
      }

      audio.onended = () => finish();
      audio.onerror = () => finish(new Error("Audio element playback error"));

      const handlePlayError = (err: unknown) => {
        const name = err instanceof Error ? err.name : "";
        if (name === "NotAllowedError") {
          finish(new Error("AUTOPLAY_BLOCKED"));
        } else {
          finish(err instanceof Error ? err : new Error("Audio playback failed."));
        }
      };
      try {
        void audio.play().catch(handlePlayError);
      } catch (err) {
        handlePlayError(err);
      }
    });
  }

  private async speakViaBrowser(
    chunks: string[],
    fullText: string,
    pace: number,
    mySession: number,
    opts: SpeakRequestOptions
  ): Promise<void> {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      const msg = "No backend TTS key set and browser speechSynthesis is unsupported.";
      opts.onTelemetry?.({
        isPlaying: false,
        engine: "none",
        providerLabel: "Unavailable",
        voiceLabel: "None",
        chunkIndex: 0,
        totalChunks: chunks.length,
        progress: 0,
        autoplayBlocked: false,
        errorMessage: msg,
        lastSpokenText: fullText,
        lastLanguage: opts.language,
      });
      opts.onError?.(msg);
      return;
    }

    const voices = window.speechSynthesis.getVoices();
    const ranked = rankBrowserVoices(voices, opts.language);
    const chosenUri = opts.voiceOverride || opts.prefs.preferredBrowserVoices[opts.language];
    const selectedVoice =
      voices.find((v) => v.voiceURI === chosenUri) || ranked[0]?.voice || null;
    const backendStatus = opts.providers?.speech?.backend_tts?.status;
    const fallbackReason = backendStatus === "key_not_set" ? "backend key not set" : "backend unavailable";

    const voiceLabel = selectedVoice
      ? `${selectedVoice.name} (${selectedVoice.lang})`
      : `OS Default (${getBcp47ForLanguage(opts.language)} · no dedicated ${opts.language.toUpperCase()} voice found)`;

    opts.onStart?.();

    for (let i = 0; i < chunks.length; i++) {
      if (mySession !== this.sessionId) return;

      opts.onTelemetry?.({
        isPlaying: true,
        engine: "browser",
        providerLabel: `Browser Web Speech Fallback (${fallbackReason})`,
        voiceLabel,
        chunkIndex: i + 1,
        totalChunks: chunks.length,
        progress: (i + 1) / chunks.length,
        autoplayBlocked: false,
        errorMessage:
          opts.language === "ta" && !selectedVoice
            ? "No Tamil voice installed in this OS/browser; configure Sarvam TTS or install a Tamil system voice."
            : null,
        lastSpokenText: fullText,
        lastLanguage: opts.language,
      });

      try {
        await new Promise<void>((resolve, reject) => {
          if (mySession !== this.sessionId) {
            resolve();
            return;
          }
          const utter = new SpeechSynthesisUtterance(chunks[i]);
          utter.lang = getBcp47ForLanguage(opts.language);
          if (selectedVoice) utter.voice = selectedVoice;
          utter.rate = Math.max(0.65, Math.min(1.4, pace));
          utter.pitch = 1.0;

          let pulseTimer: ReturnType<typeof setInterval> | null = null;
          let pulsePhase = 0;
          let settled = false;
          const finish = (error?: Error) => {
            if (settled) return;
            settled = true;
            if (pulseTimer) clearInterval(pulseTimer);
            if (this.activePlaybackCancel === cancel) this.activePlaybackCancel = null;
            opts.onAmplitude?.(0);
            if (error) reject(error);
            else resolve();
          };
          const cancel = () => finish();
          this.activePlaybackCancel = cancel;

          utter.onstart = () => {
            opts.onAmplitude?.(0.48);
            pulseTimer = setInterval(() => {
              if (mySession !== this.sessionId) return;
              pulsePhase += 0.7;
              opts.onAmplitude?.(0.32 + Math.abs(Math.sin(pulsePhase)) * 0.4);
            }, 120);
          };
          utter.onboundary = () => {
            if (mySession !== this.sessionId) return;
            opts.onAmplitude?.(0.75);
          };
          utter.onend = () => finish();
          utter.onerror = (event) => {
            if (mySession !== this.sessionId) finish();
            else finish(new Error(`Browser speech failed (${event.error || "unknown error"}).`));
          };

          try {
            window.speechSynthesis.speak(utter);
          } catch {
            finish(new Error("Browser could not start speech playback."));
          }
        });
      } catch (err) {
        const message = err instanceof Error ? err.message : "Browser speech playback failed.";
        opts.onTelemetry?.({
          isPlaying: false,
          engine: "browser",
          providerLabel: `Browser Web Speech Fallback (${fallbackReason})`,
          voiceLabel,
          chunkIndex: i,
          totalChunks: chunks.length,
          progress: i / chunks.length,
          autoplayBlocked: false,
          errorMessage: message,
          lastSpokenText: fullText,
          lastLanguage: opts.language,
        });
        opts.onError?.(message);
        return;
      }

      if (mySession === this.sessionId && i + 1 < chunks.length) {
        await new Promise((r) => setTimeout(r, 85));
      }
    }

    if (mySession === this.sessionId) {
      opts.onAmplitude?.(0);
      opts.onTelemetry?.({
        isPlaying: false,
        engine: "browser",
        providerLabel: "Browser Web Speech Fallback",
        voiceLabel,
        chunkIndex: chunks.length,
        totalChunks: chunks.length,
        progress: 1,
        autoplayBlocked: false,
        errorMessage: null,
        lastSpokenText: fullText,
        lastLanguage: opts.language,
      });
      opts.onComplete?.();
    }
  }
}
