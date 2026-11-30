"use client";

import React, { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { useReducedMotion } from "@/lib/useMediaPreferences";

export type VoiceState =
  | "IDLE"
  | "REQUESTING_MICROPHONE"
  | "LISTENING"
  | "TRANSCRIBING"
  | "THINKING"
  | "INTERPRETING"
  | "RETRIEVING"
  | "SPEAKING"
  | "CONFIRMING"
  | "CLARIFYING"
  | "EXECUTING"
  | "COMPLETE"
  | "ERROR"
  | "OFFLINE";

interface VoiceOrb3DProps {
  state: VoiceState;
  amplitude: number; // 0..1 measured microphone or TTS energy
  force2D?: boolean;
  onToggle?: () => void;
  ariaLabel?: string;
  compact?: boolean;
}

export const VOICE_STATE_PALETTES: Record<
  VoiceState,
  {
    core: string;
    halo: string;
    ring: string;
    mid: string;
    label: string;
    hint: string;
    stageKey: string;
  }
> = {
  IDLE: {
    core: "#E4EBFF",
    mid: "#C7B8F5",
    halo: "#D4EDDF",
    ring: "#0047DF",
    label: "Ready · Tap to Speak",
    hint: "Speak naturally in Tamil, English, or code-mixed Tanglish",
    stageKey: "Ready",
  },
  REQUESTING_MICROPHONE: {
    core: "#DCE6FF",
    mid: "#93C5FD",
    halo: "#0047DF",
    ring: "#0047DF",
    label: "Allow Microphone",
    hint: "Approve browser audio capture to begin speaking",
    stageKey: "Listening",
  },
  LISTENING: {
    core: "#0047DF",
    mid: "#14B8A6",
    halo: "#D4EDDF",
    ring: "#0047DF",
    label: "Listening",
    hint: "Live voice wave active — speak comfortably",
    stageKey: "Listening",
  },
  TRANSCRIBING: {
    core: "#3B82F6",
    mid: "#EADBF8",
    halo: "#FFE46B",
    ring: "#0047DF",
    label: "Understanding",
    hint: "Transcribing speech & detecting language",
    stageKey: "Understanding",
  },
  THINKING: {
    core: "#4F46E5",
    mid: "#EADBF8",
    halo: "#FFE46B",
    ring: "#4F46E5",
    label: "Understanding",
    hint: "Interpreting medical question safely",
    stageKey: "Understanding",
  },
  INTERPRETING: {
    core: "#6366F1",
    mid: "#DCE6FF",
    halo: "#FFE46B",
    ring: "#0047DF",
    label: "Understanding",
    hint: "Routing safely to your personal health vault",
    stageKey: "Understanding",
  },
  RETRIEVING: {
    core: "#FFE46B",
    mid: "#087F78",
    halo: "#DCE6FF",
    ring: "#087F78",
    label: "Searching documents",
    hint: "Matching verified observations and source pages",
    stageKey: "Searching documents",
  },
  SPEAKING: {
    core: "#087F78",
    mid: "#0047DF",
    halo: "#D4EDDF",
    ring: "#087F78",
    label: "Speaking",
    hint: "Reading cited plain-language summary aloud",
    stageKey: "Speaking",
  },
  CONFIRMING: {
    core: "#FFE46B",
    mid: "#F59E0B",
    halo: "#D4EDDF",
    ring: "#087F78",
    label: "Awaiting confirmation",
    hint: "Review the date or instruction before saving",
    stageKey: "Awaiting confirmation",
  },
  CLARIFYING: {
    core: "#FBE3C5",
    mid: "#F59E0B",
    halo: "#DCE6FF",
    ring: "#B45309",
    label: "Clarification required",
    hint: "Please check exact measurement, time, or medicine",
    stageKey: "Clarification required",
  },
  EXECUTING: {
    core: "#087F78",
    mid: "#34D399",
    halo: "#FFE46B",
    ring: "#087F78",
    label: "Awaiting confirmation",
    hint: "Saving confirmed entry locally",
    stageKey: "Awaiting confirmation",
  },
  COMPLETE: {
    core: "#D4EDDF",
    mid: "#34D399",
    halo: "#DCE6FF",
    ring: "#087F78",
    label: "Ready · Answer Verified",
    hint: "Ask a follow-up or inspect source pages",
    stageKey: "Ready",
  },
  ERROR: {
    core: "#FECACA",
    mid: "#EF4444",
    halo: "#FBE3C5",
    ring: "#B91C1C",
    label: "Error · Retry Ready",
    hint: "Check audio permissions or edit question directly",
    stageKey: "Error",
  },
  OFFLINE: {
    core: "#E2E8F0",
    mid: "#94A3B8",
    halo: "#DCE6FF",
    ring: "#475569",
    label: "Offline · Local Mode",
    hint: "Network offline; pinned safety summary available",
    stageKey: "Offline",
  },
};

const ORB_VERTEX_SHADER = `
  uniform float uTime;
  uniform float uAmplitude;
  uniform float uFlowSpeed;
  uniform float uDisplacementScale;

  varying vec3 vNormal;
  varying vec3 vWorldPos;
  varying float vDisplacement;

  float harmonicField(vec3 p, float t) {
    float w1 = sin(p.x * 2.4 + t * 1.15) * cos(p.y * 2.1 - t * 0.9) * sin(p.z * 2.3 + t * 0.75);
    float w2 = sin(p.y * 4.2 + p.z * 3.1 - t * 1.8) * 0.45;
    float w3 = cos(p.x * 5.6 - p.z * 4.4 + t * 2.2) * 0.2;
    return (w1 + w2 + w3) * 0.55;
  }

  vec3 displacedPoint(vec3 base) {
    float field = harmonicField(normalize(base), uTime * uFlowSpeed);
    float pulse = (uDisplacementScale + uAmplitude * 0.24) * field;
    float breathe = sin(uTime * 1.4) * 0.018 + uAmplitude * 0.055;
    return base * (1.0 + pulse + breathe);
  }

  void main() {
    vec3 p = displacedPoint(position);
    float eps = 0.03;
    vec3 tangent1 = normalize(abs(normal.y) < 0.9 ? cross(normal, vec3(0.0, 1.0, 0.0)) : cross(normal, vec3(1.0, 0.0, 0.0)));
    vec3 tangent2 = normalize(cross(normal, tangent1));
    vec3 p1 = displacedPoint(position + tangent1 * eps);
    vec3 p2 = displacedPoint(position + tangent2 * eps);
    vec3 perturbedNormal = normalize(cross(p1 - p, p2 - p));

    vDisplacement = length(p) - length(position);
    vNormal = normalize(normalMatrix * (dot(perturbedNormal, normal) < 0.0 ? -perturbedNormal : perturbedNormal));
    vec4 worldPos = modelMatrix * vec4(p, 1.0);
    vWorldPos = worldPos.xyz;
    gl_Position = projectionMatrix * viewMatrix * worldPos;
  }
`;

const ORB_FRAGMENT_SHADER = `
  uniform float uTime;
  uniform float uAmplitude;
  uniform vec3 uCoreColor;
  uniform vec3 uMidColor;
  uniform vec3 uHaloColor;

  varying vec3 vNormal;
  varying vec3 vWorldPos;
  varying float vDisplacement;

  void main() {
    vec3 viewDir = normalize(cameraPosition - vWorldPos);
    float fresnel = pow(1.0 - max(dot(normalize(vNormal), viewDir), 0.0), 2.35);

    float waveMix = smoothstep(-0.14, 0.18, vDisplacement + sin(vWorldPos.y * 2.2 + uTime * 1.1) * 0.08);
    vec3 interior = mix(uCoreColor, uMidColor, waveMix);

    float sheen = pow(max(dot(normalize(vNormal), normalize(vec3(0.45, 0.72, 0.55))), 0.0), 5.0);
    vec3 color = mix(interior, uHaloColor, clamp(fresnel * 0.85 + 0.08, 0.0, 1.0));
    color += vec3(1.0, 0.99, 0.94) * (sheen * 0.24 + uAmplitude * fresnel * 0.3);

    float alpha = clamp(0.84 + fresnel * 0.16, 0.0, 0.98);
    gl_FragColor = vec4(color, alpha);
  }
`;

const AURA_VERTEX_SHADER = `
  varying vec3 vNormal;
  varying vec3 vWorldPos;
  void main() {
    vNormal = normalize(normalMatrix * normal);
    vec4 wp = modelMatrix * vec4(position, 1.0);
    vWorldPos = wp.xyz;
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;

const AURA_FRAGMENT_SHADER = `
  uniform vec3 uHaloColor;
  uniform float uAmplitude;
  varying vec3 vNormal;
  varying vec3 vWorldPos;
  void main() {
    vec3 viewDir = normalize(cameraPosition - vWorldPos);
    float rim = pow(clamp(0.62 - dot(normalize(vNormal), viewDir), 0.0, 1.0), 2.4);
    gl_FragColor = vec4(uHaloColor, rim * (0.45 + uAmplitude * 0.38));
  }
`;

export function VoiceOrb3D({
  state,
  amplitude,
  force2D = false,
  onToggle,
  ariaLabel = "MEDRAS Voice Intelligence Presence",
  compact = false,
}: VoiceOrb3DProps) {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const stateRef = useRef(state);
  const ampRef = useRef(amplitude);
  const smoothAmpRef = useRef(amplitude);
  const [webglOk, setWebglOk] = useState(true);
  const reducedMotion = useReducedMotion();

  useEffect(() => {
    stateRef.current = state;
    ampRef.current = amplitude;
  }, [state, amplitude]);

  useEffect(() => {
    if (force2D || reducedMotion || !mountRef.current) return;
    const container = mountRef.current;

    let renderer: THREE.WebGLRenderer | null = null;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: "high-performance",
      });
    } catch {
      queueMicrotask(() => setWebglOk(false));
      return;
    }

    const fallbackSize = compact ? 188 : 264;
    const width = container.clientWidth || fallbackSize;
    const height = container.clientHeight || fallbackSize;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height);
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(36, width / height, 0.1, 100);
    camera.position.z = 4.3;

    const orbGeo = new THREE.SphereGeometry(1.06, 96, 96);
    const orbUniforms = {
      uTime: { value: 0 },
      uAmplitude: { value: 0 },
      uFlowSpeed: { value: 0.9 },
      uDisplacementScale: { value: 0.05 },
      uCoreColor: { value: new THREE.Color(VOICE_STATE_PALETTES.IDLE.core) },
      uMidColor: { value: new THREE.Color(VOICE_STATE_PALETTES.IDLE.mid) },
      uHaloColor: { value: new THREE.Color(VOICE_STATE_PALETTES.IDLE.halo) },
    };
    const orbMat = new THREE.ShaderMaterial({
      uniforms: orbUniforms,
      vertexShader: ORB_VERTEX_SHADER,
      fragmentShader: ORB_FRAGMENT_SHADER,
      transparent: true,
    });
    const orbMesh = new THREE.Mesh(orbGeo, orbMat);
    scene.add(orbMesh);

    // Translucent soft outer atmospheric resonance veil (non-polygonal organic glow)
    const auraGeo = new THREE.SphereGeometry(1.36, 48, 48);
    const auraUniforms = {
      uHaloColor: { value: new THREE.Color(VOICE_STATE_PALETTES.IDLE.ring) },
      uAmplitude: { value: 0 },
    };
    const auraMat = new THREE.ShaderMaterial({
      uniforms: auraUniforms,
      vertexShader: AURA_VERTEX_SHADER,
      fragmentShader: AURA_FRAGMENT_SHADER,
      side: THREE.BackSide,
      transparent: true,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const auraMesh = new THREE.Mesh(auraGeo, auraMat);
    scene.add(auraMesh);

    // Soft floating acoustic filaments around the orb
    const pointCount = 72;
    const ptsPos = new Float32Array(pointCount * 3);
    for (let i = 0; i < pointCount; i++) {
      const phi = Math.acos(1 - (2 * (i + 0.5)) / pointCount);
      const theta = Math.PI * (1 + Math.sqrt(5)) * i;
      const r = 1.42 + (i % 3) * 0.08;
      ptsPos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      ptsPos[i * 3 + 1] = r * Math.cos(phi);
      ptsPos[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);
    }
    const particleGeo = new THREE.BufferGeometry();
    particleGeo.setAttribute("position", new THREE.BufferAttribute(ptsPos, 3));
    const particleMat = new THREE.PointsMaterial({
      color: new THREE.Color("#0047DF"),
      size: 0.036,
      transparent: true,
      opacity: 0.35,
    });
    const particleCloud = new THREE.Points(particleGeo, particleMat);
    scene.add(particleCloud);

    let rafId = 0;
    const clock = new THREE.Clock();

    const animate = () => {
      rafId = requestAnimationFrame(animate);
      const t = clock.getElapsedTime();
      const activeState = stateRef.current;
      const targetAmp = Math.min(1, Math.max(0, ampRef.current));
      smoothAmpRef.current = THREE.MathUtils.lerp(smoothAmpRef.current, targetAmp, 0.16);
      const amp = smoothAmpRef.current;

      const pal = VOICE_STATE_PALETTES[activeState] || VOICE_STATE_PALETTES.IDLE;

      orbUniforms.uTime.value = t;
      orbUniforms.uAmplitude.value = amp;
      orbUniforms.uCoreColor.value.lerp(new THREE.Color(pal.core), 0.08);
      orbUniforms.uMidColor.value.lerp(new THREE.Color(pal.mid), 0.08);
      orbUniforms.uHaloColor.value.lerp(new THREE.Color(pal.halo), 0.08);
      auraUniforms.uHaloColor.value.lerp(new THREE.Color(pal.ring), 0.1);
      auraUniforms.uAmplitude.value = amp;
      particleMat.color.lerp(new THREE.Color(pal.ring), 0.1);

      const isActiveVoice = activeState === "LISTENING" || activeState === "SPEAKING";
      const isProcessing =
        activeState === "REQUESTING_MICROPHONE" ||
        activeState === "RETRIEVING" ||
        activeState === "TRANSCRIBING" ||
        activeState === "THINKING" ||
        activeState === "INTERPRETING";

      orbUniforms.uFlowSpeed.value = THREE.MathUtils.lerp(
        orbUniforms.uFlowSpeed.value,
        isActiveVoice ? 1.5 + amp * 1.4 : isProcessing ? 1.8 : 0.72,
        0.08
      );
      orbUniforms.uDisplacementScale.value = THREE.MathUtils.lerp(
        orbUniforms.uDisplacementScale.value,
        isActiveVoice ? 0.085 : isProcessing ? 0.07 : 0.038,
        0.08
      );

      particleMat.opacity = isProcessing ? 0.62 : isActiveVoice ? 0.45 + amp * 0.35 : 0.2;
      particleCloud.rotation.y = t * (isProcessing ? 0.55 : isActiveVoice ? 0.3 : 0.1);
      particleCloud.rotation.x = Math.sin(t * 0.4) * 0.15;
      particleCloud.scale.setScalar(1 + (isActiveVoice ? amp * 0.14 : 0));

      orbMesh.rotation.y = t * 0.16;

      renderer?.render(scene, camera);
    };

    animate();

    const handleResize = () => {
      if (!container || !renderer) return;
      const w = container.clientWidth || fallbackSize;
      const h = container.clientHeight || fallbackSize;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    window.addEventListener("resize", handleResize);

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("resize", handleResize);
      orbGeo.dispose();
      orbMat.dispose();
      auraGeo.dispose();
      auraMat.dispose();
      particleGeo.dispose();
      particleMat.dispose();
      renderer?.dispose();
    };
  }, [compact, force2D, reducedMotion]);

  const pal = VOICE_STATE_PALETTES[state] || VOICE_STATE_PALETTES.IDLE;
  const show2D = force2D || reducedMotion || !webglOk;
  const bars = [0.42, 0.78, 1.0, 0.72, 0.88, 0.48];
  const dimClass = compact ? "h-44 w-44" : "h-44 w-44 sm:h-64 sm:w-64";

  return (
    <button
      type="button"
      onClick={onToggle}
      aria-label={`${ariaLabel} — ${pal.label}`}
      className="group relative mx-auto flex flex-col items-center justify-center rounded-3xl p-2 focus:outline-none focus-visible:ring-4 focus-visible:ring-electric/40"
    >
      {show2D ? (
        <div
          data-testid="voice-orb-2d"
          className={`orb-halo-breathe relative flex ${compact ? "h-44 w-44" : "h-44 w-44 sm:h-56 sm:w-56"} items-center justify-center rounded-full transition-all duration-300`}
          style={{
            background: `radial-gradient(circle at 32% 28%, ${pal.halo}, ${pal.core} 58%, ${pal.mid} 100%)`,
            boxShadow: `0 18px 42px -12px ${pal.ring}55, inset 0 2px 14px rgba(255,255,255,0.65)`,
          }}
        >
          <svg viewBox="0 0 180 180" className="h-4/5 w-4/5" aria-hidden="true">
            <circle
              cx="90"
              cy="90"
              r="76"
              fill="none"
              stroke={pal.ring}
              strokeOpacity="0.24"
              strokeWidth="1.5"
            />
            <circle
              cx="90"
              cy="90"
              r="62"
              fill="none"
              stroke={pal.ring}
              strokeOpacity="0.38"
              strokeWidth="1.5"
              strokeDasharray="6 6"
            />
            {bars.map((b, idx) => {
              const h = Math.max(12, Math.round(b * 34 + amplitude * 36));
              const x = 60 + idx * 11;
              const y = 90 - h / 2;
              return (
                <rect
                  key={idx}
                  x={x}
                  y={y}
                  width="6"
                  height={h}
                  rx="3"
                  fill="#17191F"
                  fillOpacity="0.82"
                />
              );
            })}
          </svg>
        </div>
      ) : (
        <div className="relative flex items-center justify-center">
          <div
            aria-hidden="true"
            className="orb-halo-breathe pointer-events-none absolute inset-4 rounded-full blur-2xl"
            style={{
              background: `radial-gradient(circle, ${pal.core}66 0%, ${pal.mid}33 55%, transparent 78%)`,
            }}
          />
          <div ref={mountRef} className={`relative z-10 ${dimClass}`} data-testid="voice-orb-3d" />
        </div>
      )}
      <span className="medras-card-sm pastel-surface mt-3 inline-flex items-center gap-2 bg-[#FAFAE9]/95 px-4 py-1.5 text-xs font-bold tracking-wide text-[#17191F]">
        <span
          className="h-2.5 w-2.5 rounded-full"
          style={{
            backgroundColor: pal.ring,
            boxShadow: `0 0 0 3px ${pal.core}88`,
          }}
        />
        {pal.label}
        {state === "LISTENING" ? ` · ${Math.round(amplitude * 100)}%` : ""}
      </span>
      <span className="mt-1.5 max-w-[260px] text-center text-xs text-inkMuted">{pal.hint}</span>
    </button>
  );
}
