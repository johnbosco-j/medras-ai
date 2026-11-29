"use client";

import React, { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { CalendarCheck, FileText, Mic, ShieldCheck } from "lucide-react";
import { useReducedMotion } from "@/lib/useMediaPreferences";

interface DocToIntelligence3DProps {
  force2D?: boolean;
}

/**
 * Editorial 3D Document-to-Intelligence flow:
 * Translucent pastel medical cards stream luminous electric-blue & warm-yellow evidence photons
 * into a smooth pearl comprehension sphere and confirmed care timeline artifacts.
 */
export function DocToIntelligence3D({ force2D = false }: DocToIntelligence3DProps) {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const pointerRef = useRef({ x: 0, y: 0 });
  const [use2D, setUse2D] = useState(force2D);
  const [webglOk, setWebglOk] = useState(true);
  const reducedMotion = useReducedMotion();

  const show2D = force2D || use2D || reducedMotion || !webglOk;

  useEffect(() => {
    if (show2D || !mountRef.current) return;
    const container = mountRef.current;

    let renderer: THREE.WebGLRenderer | null = null;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch {
      queueMicrotask(() => setWebglOk(false));
      return;
    }

    const w = container.clientWidth || 560;
    const h = container.clientHeight || 280;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h);
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(36, w / h, 0.1, 100);
    camera.position.set(0, 0.1, 7.1);

    scene.add(new THREE.AmbientLight(0xffffff, 1.35));
    const dir = new THREE.DirectionalLight(0xffffff, 1.15);
    dir.position.set(4, 6, 5);
    scene.add(dir);

    const root = new THREE.Group();
    scene.add(root);

    // 3 Translucent Medical Document Slabs (Lab, Rx, Discharge)
    const docColors = [0xdce6ff, 0xd4eddf, 0xfbe3c5];
    const docPlanes: THREE.Mesh[] = [];
    const docGeo = new THREE.BoxGeometry(1.12, 1.42, 0.05);
    const disposables: Array<{ dispose: () => void }> = [docGeo];

    docColors.forEach((col, i) => {
      const mat = new THREE.MeshPhysicalMaterial({
        color: col,
        roughness: 0.25,
        metalness: 0.04,
        clearcoat: 0.6,
        transparent: true,
        opacity: 0.94,
      });
      disposables.push(mat);
      const mesh = new THREE.Mesh(docGeo, mat);
      mesh.position.set(-2.15 + i * 0.25, (1 - i) * 0.44, -0.3 + i * 0.28);
      mesh.rotation.y = 0.34;
      mesh.rotation.z = (1 - i) * 0.06;
      root.add(mesh);
      docPlanes.push(mesh);
    });

    // Smooth Luminous Comprehension Core (no faceted polygons or wireframe)
    const coreGeo = new THREE.SphereGeometry(0.72, 48, 48);
    const coreMat = new THREE.MeshPhysicalMaterial({
      color: 0x0047df,
      emissive: 0x1e40af,
      emissiveIntensity: 0.35,
      roughness: 0.18,
      metalness: 0.08,
      clearcoat: 0.9,
      transparent: true,
      opacity: 0.92,
    });
    const core = new THREE.Mesh(coreGeo, coreMat);
    core.position.set(0.02, 0, 0);
    root.add(core);

    const haloGeo = new THREE.TorusGeometry(1.06, 0.014, 16, 84);
    const haloMat = new THREE.MeshBasicMaterial({
      color: 0x087f78,
      transparent: true,
      opacity: 0.55,
    });
    const halo = new THREE.Mesh(haloGeo, haloMat);
    halo.position.copy(core.position);
    halo.rotation.x = 1.15;
    halo.rotation.y = -0.35;
    root.add(halo);

    // Right Cited Evidence + Calendar Outcome Pearls
    const outGeo = new THREE.SphereGeometry(0.36, 32, 32);
    const citeMat = new THREE.MeshPhysicalMaterial({ color: 0x087f78, roughness: 0.22, clearcoat: 0.8 });
    const calMat = new THREE.MeshPhysicalMaterial({ color: 0xffe46b, roughness: 0.24, clearcoat: 0.8 });
    const citeNode = new THREE.Mesh(outGeo, citeMat);
    citeNode.position.set(2.15, 0.54, 0.2);
    const calNode = new THREE.Mesh(outGeo, calMat);
    calNode.position.set(2.15, -0.54, -0.1);
    root.add(citeNode, calNode);

    const particleCount = 36;
    const pGeo = new THREE.SphereGeometry(0.044, 12, 12);
    const pBlue = new THREE.MeshBasicMaterial({ color: 0x0047df });
    const pYellow = new THREE.MeshBasicMaterial({ color: 0xf59e0b });
    const particles: Array<{ mesh: THREE.Mesh; phase: number; lane: number }> = [];
    for (let i = 0; i < particleCount; i++) {
      const m = new THREE.Mesh(pGeo, i % 2 === 0 ? pBlue : pYellow);
      root.add(m);
      particles.push({ mesh: m, phase: (i / particleCount) * Math.PI * 2, lane: i % 3 });
    }
    disposables.push(coreGeo, coreMat, haloGeo, haloMat, outGeo, citeMat, calMat, pGeo, pBlue, pYellow);

    let rafId = 0;
    const clock = new THREE.Clock();

    const animate = () => {
      rafId = requestAnimationFrame(animate);
      const t = clock.getElapsedTime();

      root.rotation.y = THREE.MathUtils.lerp(root.rotation.y, pointerRef.current.x * 0.2, 0.06);
      root.rotation.x = THREE.MathUtils.lerp(root.rotation.x, -pointerRef.current.y * 0.12, 0.06);

      docPlanes.forEach((m, i) => {
        m.position.y = (1 - i) * 0.44 + Math.sin(t * 1.2 + i) * 0.06;
      });

      const breathe = 1 + Math.sin(t * 1.7) * 0.04;
      core.scale.setScalar(breathe);
      halo.rotation.z = t * 0.45;
      citeNode.position.y = 0.54 + Math.sin(t * 1.3) * 0.05;
      calNode.position.y = -0.54 + Math.cos(t * 1.3) * 0.05;

      particles.forEach((p) => {
        const progress = (t * 0.36 + p.phase / (Math.PI * 2)) % 1;
        const x = THREE.MathUtils.lerp(-1.95, 2.05, progress);
        const arc = Math.sin(progress * Math.PI) * 0.38;
        const yTarget = p.lane === 0 ? 0.5 : p.lane === 1 ? 0 : -0.5;
        const y = THREE.MathUtils.lerp(yTarget * (1 - progress), yTarget * progress, progress) + arc * 0.3;
        p.mesh.position.set(x, y, Math.cos(progress * Math.PI * 2 + p.lane) * 0.22);
        const s = 0.55 + Math.sin(progress * Math.PI) * 0.65;
        p.mesh.scale.setScalar(s);
      });

      renderer?.render(scene, camera);
    };

    animate();

    const onResize = () => {
      if (!container || !renderer) return;
      const nw = container.clientWidth || 560;
      const nh = container.clientHeight || 280;
      camera.aspect = nw / nh;
      camera.updateProjectionMatrix();
      renderer.setSize(nw, nh);
    };
    window.addEventListener("resize", onResize);

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("resize", onResize);
      disposables.forEach((d) => d.dispose());
      renderer?.dispose();
    };
  }, [show2D]);

  return (
    <figure className="medras-card relative overflow-hidden bg-surface p-5 sm:p-6">
      <div className="mb-3 flex items-center justify-between gap-2">
        <span className="font-mono text-[11px] font-medium uppercase tracking-widest text-inkMuted">
          Document-to-Intelligence Flow
        </span>
        <button
          type="button"
          onClick={() => setUse2D((v) => !v)}
          className="medras-btn bg-ivory px-3 py-1 text-[11px] font-semibold text-ink"
        >
          {show2D ? "3D Interactive" : "2D Schematic"}
        </button>
      </div>

      {show2D ? (
        <div
          data-testid="doc-pipeline-2d"
          className="editorial-dots flex flex-col items-center justify-between gap-3 rounded-control border border-ink/10 p-5 sm:flex-row"
        >
          <div className="pastel-surface medras-card-sm flex flex-col gap-1.5 bg-powderBlue p-4 text-xs">
            <span className="inline-flex items-center gap-1.5 font-bold">
              <FileText className="h-4 w-4 text-electric" /> 1. Records & Scans
            </span>
            <span className="text-[11px] opacity-80">PyMuPDF · Tesseract OCR · Spans</span>
          </div>
          <span className="font-mono text-xs font-bold text-teal">→</span>
          <div className="pastel-surface medras-card-sm flex flex-col gap-1.5 bg-lilac p-4 text-xs">
            <span className="inline-flex items-center gap-1.5 font-bold">
              <Mic className="h-4 w-4 text-electric" /> 2. Voice & Retrieval
            </span>
            <span className="text-[11px] opacity-80">Tamil / English · BM25 Provenance</span>
          </div>
          <span className="font-mono text-xs font-bold text-teal">→</span>
          <div className="pastel-surface medras-card-sm flex flex-col gap-1.5 bg-mint p-4 text-xs">
            <span className="inline-flex items-center gap-1.5 font-bold">
              <CalendarCheck className="h-4 w-4 text-teal" /> 3. Verified Action
            </span>
            <span className="text-[11px] opacity-80">Teach-Back · Local ICS Calendar</span>
          </div>
        </div>
      ) : (
        <div
          ref={mountRef}
          onPointerMove={(e) => {
            const rect = e.currentTarget.getBoundingClientRect();
            pointerRef.current = {
              x: ((e.clientX - rect.left) / Math.max(rect.width, 1)) * 2 - 1,
              y: ((e.clientY - rect.top) / Math.max(rect.height, 1)) * 2 - 1,
            };
          }}
          className="editorial-dots h-64 w-full rounded-control border border-ink/10"
          data-testid="doc-pipeline-3d"
        />
      )}

      <figcaption className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-inkMuted">
        <span className="inline-flex items-center gap-1.5">
          <ShieldCheck className="h-4 w-4 text-teal" /> Page-level provenance & explicit patient confirmation
        </span>
        <span className="font-mono text-[11px]">PDF / PNG / JPEG → Cited Spoken Care</span>
      </figcaption>
    </figure>
  );
}
