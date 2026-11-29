"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { Eye, Layers, Pause, Play, RotateCcw, Table as TableIcon, ZoomIn, ZoomOut } from "lucide-react";
import { GraphData } from "@/lib/api";
import { useReducedMotion } from "@/lib/useMediaPreferences";

interface HealthGraphViewProps {
  graph: GraphData | null;
  force2D?: boolean;
  onSelectDocument?: (docId: string, page?: number) => void;
}

const KIND_COLOR: Record<string, string> = {
  patient: "#0047DF",
  document: "#C4B5FD",
  observation: "#60A5FA",
  medication: "#34D399",
  care_task: "#FFE46B",
  expense: "#FBBF24",
  condition: "#94A3B8",
};

const KIND_SURFACE: Record<string, string> = {
  patient: "#0047DF",
  document: "#EADBF8",
  observation: "#DCE6FF",
  medication: "#D4EDDF",
  care_task: "#FFF6CC",
  expense: "#FBE3C5",
  condition: "#E2E8F0",
};

interface ResolvedEvidence {
  docId: string | null;
  page: number;
}

function resolveNodeEvidence(
  node: GraphData["nodes"][number],
  edges: GraphData["edges"]
): ResolvedEvidence {
  const pageNum = typeof node.meta?.page === "number" ? node.meta.page : 1;
  if (node.kind === "document" && node.id.startsWith("doc:")) {
    return { docId: node.id.replace("doc:", ""), page: 1 };
  }
  const incomingDoc = edges.find(
    (e) => e.target === node.id && e.source.startsWith("doc:")
  );
  if (incomingDoc) {
    return { docId: incomingDoc.source.replace("doc:", ""), page: pageNum };
  }
  return { docId: null, page: pageNum };
}

function formatMetaEntries(meta: Record<string, unknown> | undefined): Array<[string, string]> {
  if (!meta) return [];
  return Object.entries(meta)
    .filter(([, v]) => v !== null && v !== undefined && v !== "")
    .slice(0, 4)
    .map(([k, v]) => [k.replace(/_/g, " "), String(v)]);
}

export function HealthGraphView({
  graph,
  force2D = false,
  onSelectDocument,
}: HealthGraphViewProps) {
  const [viewMode, setViewMode] = useState<"3d" | "spatial" | "table">(
    force2D ? "spatial" : "3d"
  );
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [webglOk, setWebglOk] = useState(true);
  const [autoRotate, setAutoRotate] = useState(true);
  const reducedMotion = useReducedMotion();

  const mountRef = useRef<HTMLDivElement | null>(null);
  const camDistRef = useRef(8.5);
  const rotRef = useRef({ x: 0.22, y: 0.35 });
  const autoRotateRef = useRef(true);
  const dragRef = useRef<{ active: boolean; lastX: number; lastY: number }>({
    active: false,
    lastX: 0,
    lastY: 0,
  });

  useEffect(() => {
    autoRotateRef.current = autoRotate;
  }, [autoRotate]);

  const effectiveMode =
    viewMode === "3d" && (force2D || reducedMotion || !webglOk) ? "spatial" : viewMode;

  const positioned = useMemo(() => {
    if (!graph || graph.nodes.length === 0) return [];
    const cx = 360;
    const cy = 220;
    const rings: Record<string, number> = {
      patient: 0,
      condition: 82,
      document: 122,
      observation: 185,
      medication: 185,
      care_task: 195,
      expense: 205,
    };
    const grouped: Record<string, typeof graph.nodes> = {};
    for (const n of graph.nodes) {
      grouped[n.kind] = grouped[n.kind] || [];
      grouped[n.kind].push(n);
    }

    const out: Array<
      (typeof graph.nodes)[number] & {
        x: number;
        y: number;
        x3: number;
        y3: number;
        z3: number;
      }
    > = [];
    const entries = Object.entries(grouped);
    entries.forEach(([kind, nodes], groupIdx) => {
      const r = rings[kind] ?? 160;
      nodes.forEach((n, idx) => {
        if (r === 0) {
          out.push({ ...n, x: cx, y: cy, x3: 0, y3: 0, z3: 0 });
        } else {
          const baseAngle = (groupIdx / Math.max(entries.length, 1)) * Math.PI * 2;
          const spread = (idx / Math.max(nodes.length, 1)) * (Math.PI * 1.4) - Math.PI * 0.7;
          const angle = baseAngle + spread * 0.68;
          const r3 = r / 48;
          const y3 = ((idx % 3) - 1) * 0.9 + (groupIdx % 2 === 0 ? 0.32 : -0.32);
          out.push({
            ...n,
            x: cx + Math.cos(angle) * r * 1.38,
            y: cy + Math.sin(angle) * r * 0.92,
            x3: Math.cos(angle) * r3,
            y3,
            z3: Math.sin(angle) * r3,
          });
        }
      });
    });
    return out;
  }, [graph]);

  const posMap = useMemo(() => new Map(positioned.map((n) => [n.id, n])), [positioned]);
  const selectedNode = selectedId ? posMap.get(selectedId) : null;
  const selectedEvidence = useMemo(() => {
    if (!selectedNode || !graph) return { docId: null, page: 1 };
    return resolveNodeEvidence(selectedNode, graph.edges);
  }, [graph, selectedNode]);

  useEffect(() => {
    if (effectiveMode !== "3d" || !mountRef.current || !graph || positioned.length === 0) {
      return;
    }
    const container = mountRef.current;

    let renderer: THREE.WebGLRenderer | null = null;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch {
      queueMicrotask(() => setWebglOk(false));
      return;
    }

    const w = container.clientWidth || 640;
    const h = container.clientHeight || 380;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h);
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(44, w / h, 0.1, 100);
    camera.position.set(0, 0.45, camDistRef.current);

    scene.add(new THREE.AmbientLight(0xffffff, 1.35));
    const dir = new THREE.DirectionalLight(0xffffff, 1.15);
    dir.position.set(5, 8, 6);
    scene.add(dir);

    const group = new THREE.Group();
    scene.add(group);

    // Smooth luminous pearlescent nodes (zero black wireframe)
    const nodeGeo = new THREE.SphereGeometry(0.24, 28, 28);
    const patientGeo = new THREE.SphereGeometry(0.38, 36, 36);
    const haloGeo = new THREE.RingGeometry(0.32, 0.37, 32);

    const pickables: THREE.Mesh[] = [];
    const disposables: Array<{ dispose: () => void }> = [nodeGeo, patientGeo, haloGeo];

    positioned.forEach((n) => {
      const col = KIND_COLOR[n.kind] || "#0047DF";
      const isPatient = n.kind === "patient";
      const isSelected = n.id === selectedId;
      const mat = new THREE.MeshPhysicalMaterial({
        color: new THREE.Color(col),
        emissive: new THREE.Color(isSelected ? "#0047DF" : col),
        emissiveIntensity: isSelected ? 0.45 : isPatient ? 0.25 : 0.12,
        roughness: 0.22,
        metalness: 0.06,
        clearcoat: 0.85,
      });
      disposables.push(mat);
      const mesh = new THREE.Mesh(isPatient ? patientGeo : nodeGeo, mat);
      mesh.position.set(n.x3, n.y3, n.z3);
      mesh.userData = { nodeId: n.id };
      if (isSelected) {
        mesh.scale.setScalar(1.36);
        const haloMat = new THREE.MeshBasicMaterial({
          color: 0x0047df,
          side: THREE.DoubleSide,
          transparent: true,
          opacity: 0.7,
        });
        disposables.push(haloMat);
        const halo = new THREE.Mesh(haloGeo, haloMat);
        halo.lookAt(camera.position);
        mesh.add(halo);
      }
      group.add(mesh);
      pickables.push(mesh);
    });

    graph.edges.forEach((e) => {
      const s = posMap.get(e.source);
      const t = posMap.get(e.target);
      if (!s || !t) return;
      const pts = [new THREE.Vector3(s.x3, s.y3, s.z3), new THREE.Vector3(t.x3, t.y3, t.z3)];
      const lineGeo = new THREE.BufferGeometry().setFromPoints(pts);
      const isConflict = e.relation === "conflicts_with";
      const isSelectedEdge = selectedId === e.source || selectedId === e.target;
      const lineMat = new THREE.LineBasicMaterial({
        color: isConflict ? 0xb91c1c : isSelectedEdge ? 0x0047df : 0x64748b,
        transparent: true,
        opacity: isConflict ? 0.95 : isSelectedEdge ? 0.9 : 0.26,
      });
      disposables.push(lineGeo, lineMat);
      group.add(new THREE.Line(lineGeo, lineMat));
    });

    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();

    const handleClick = (ev: MouseEvent) => {
      const rect = renderer!.domElement.getBoundingClientRect();
      pointer.x = ((ev.clientX - rect.left) / Math.max(rect.width, 1)) * 2 - 1;
      pointer.y = -((ev.clientY - rect.top) / Math.max(rect.height, 1)) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects(pickables, false);
      if (hits.length > 0) {
        const hitId = hits[0].object.userData?.nodeId as string | undefined;
        if (hitId) {
          setSelectedId(hitId);
        }
      }
    };
    renderer.domElement.addEventListener("click", handleClick);

    let rafId = 0;
    const animate = () => {
      rafId = requestAnimationFrame(animate);
      if (!dragRef.current.active && autoRotateRef.current) {
        rotRef.current.y += 0.0012;
      }
      group.rotation.x = THREE.MathUtils.lerp(group.rotation.x, rotRef.current.x, 0.12);
      group.rotation.y = THREE.MathUtils.lerp(group.rotation.y, rotRef.current.y, 0.12);
      camera.position.z = THREE.MathUtils.lerp(camera.position.z, camDistRef.current, 0.12);
      renderer?.render(scene, camera);
    };
    animate();

    const onResize = () => {
      if (!container || !renderer) return;
      const nw = container.clientWidth || 640;
      const nh = container.clientHeight || 380;
      camera.aspect = nw / nh;
      camera.updateProjectionMatrix();
      renderer.setSize(nw, nh);
    };
    window.addEventListener("resize", onResize);

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("resize", onResize);
      renderer?.domElement.removeEventListener("click", handleClick);
      disposables.forEach((d) => d.dispose());
      renderer?.dispose();
    };
  }, [effectiveMode, graph, posMap, positioned, selectedId]);

  if (!graph || graph.nodes.length === 0) {
    return (
      <div className="medras-card bg-surface p-6 text-sm text-inkMuted">
        Upload a medical report in Health Vault to generate your linked Personal Health Knowledge Graph.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex flex-wrap gap-1.5 text-xs">
          {Object.entries(KIND_SURFACE).map(([k, color]) => (
            <span
              key={k}
              className="inline-flex items-center gap-1.5 rounded-full border border-ink/10 px-2.5 py-0.5 text-[11px] font-semibold capitalize"
              style={{ backgroundColor: color, color: k === "patient" ? "#FFFFFF" : "#17191F" }}
            >
              {k.replace("_", " ")}
            </span>
          ))}
        </div>

        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Knowledge Graph view mode">
          <button
            type="button"
            disabled={force2D || reducedMotion || !webglOk}
            onClick={() => setViewMode("3d")}
            className={`medras-btn inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold ${
              effectiveMode === "3d" ? "bg-electric text-white border-electric" : "bg-surface text-ink"
            } disabled:opacity-45`}
          >
            <Layers className="h-3.5 w-3.5" aria-hidden="true" /> 3D Graph
          </button>
          <button
            type="button"
            onClick={() => setViewMode("spatial")}
            className={`medras-btn px-3 py-1.5 text-xs font-semibold ${
              effectiveMode === "spatial" ? "bg-electric text-white border-electric" : "bg-surface text-ink"
            }`}
          >
            2D Spatial
          </button>
          <button
            type="button"
            onClick={() => setViewMode("table")}
            className={`medras-btn inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold ${
              effectiveMode === "table" ? "bg-electric text-white border-electric" : "bg-surface text-ink"
            }`}
          >
            <TableIcon className="h-3.5 w-3.5" aria-hidden="true" /> Accessible 2D Table
          </button>
        </div>
      </div>

      {effectiveMode === "3d" && (
        <div className="medras-card relative overflow-hidden bg-surface p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-xs text-inkMuted">
            <span>Drag to explore · Click any glowing sphere or pill to trace originating source evidence</span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                aria-label={autoRotate ? "Pause 3D orbit rotation" : "Resume 3D orbit rotation"}
                onClick={() => setAutoRotate((v) => !v)}
                className="medras-btn inline-flex items-center gap-1 bg-ivory px-2.5 py-1 text-[11px] font-semibold text-ink"
              >
                {autoRotate ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3" />}
                {autoRotate ? "Pause" : "Orbit"}
              </button>
              <button
                type="button"
                aria-label="Zoom in knowledge graph"
                onClick={() => {
                  camDistRef.current = Math.max(4.5, camDistRef.current - 1.2);
                }}
                className="medras-btn bg-ivory p-1.5 text-ink"
              >
                <ZoomIn className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                aria-label="Zoom out knowledge graph"
                onClick={() => {
                  camDistRef.current = Math.min(13, camDistRef.current + 1.2);
                }}
                className="medras-btn bg-ivory p-1.5 text-ink"
              >
                <ZoomOut className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                aria-label="Reset knowledge graph camera"
                onClick={() => {
                  camDistRef.current = 8.5;
                  rotRef.current = { x: 0.22, y: 0.35 };
                }}
                className="medras-btn bg-ivory p-1.5 text-ink"
              >
                <RotateCcw className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          <div
            ref={mountRef}
            data-testid="health-graph-3d"
            className="editorial-dots h-[360px] w-full cursor-grab rounded-control border border-ink/10 active:cursor-grabbing"
            onPointerDown={(e) => {
              dragRef.current = { active: true, lastX: e.clientX, lastY: e.clientY };
            }}
            onPointerMove={(e) => {
              if (!dragRef.current.active) return;
              const dx = e.clientX - dragRef.current.lastX;
              const dy = e.clientY - dragRef.current.lastY;
              rotRef.current.y += dx * 0.008;
              rotRef.current.x = Math.max(-1.1, Math.min(1.1, rotRef.current.x + dy * 0.008));
              dragRef.current.lastX = e.clientX;
              dragRef.current.lastY = e.clientY;
            }}
            onPointerUp={() => {
              dragRef.current.active = false;
            }}
            onPointerLeave={() => {
              dragRef.current.active = false;
            }}
          />

          <div className="mt-3 flex flex-wrap gap-1.5">
            {graph.nodes.map((n) => (
              <button
                key={n.id}
                type="button"
                onClick={() => setSelectedId(n.id)}
                className={`rounded-full border px-2.5 py-1 text-[11px] font-medium transition-colors ${
                  n.id === selectedId
                    ? "border-electric bg-electric text-white"
                    : "border-ink/15 bg-ivory text-ink hover:border-electric/50"
                }`}
              >
                {n.label.slice(0, 28)}
              </button>
            ))}
          </div>
        </div>
      )}

      {effectiveMode === "spatial" && (
        <div className="medras-card overflow-hidden bg-surface p-4">
          <svg
            viewBox="0 0 720 440"
            className="editorial-dots h-[360px] w-full select-none rounded-control border border-ink/10"
            role="img"
            aria-label="2D Personal Health Knowledge Graph"
          >
            {graph.edges.map((e, idx) => {
              const s = posMap.get(e.source);
              const t = posMap.get(e.target);
              if (!s || !t) return null;
              const isConflict = e.relation === "conflicts_with";
              return (
                <line
                  key={idx}
                  x1={s.x}
                  y1={s.y}
                  x2={t.x}
                  y2={t.y}
                  stroke={isConflict ? "#B91C1C" : "#64748B"}
                  strokeOpacity={isConflict ? 0.9 : 0.35}
                  strokeWidth={isConflict ? 2.5 : 1.5}
                  strokeDasharray={isConflict ? "5 4" : undefined}
                />
              );
            })}
            {positioned.map((n) => {
              const isSelected = n.id === selectedId;
              const bg = KIND_SURFACE[n.kind] || "#FAFAE9";
              const isPatient = n.kind === "patient";
              return (
                <g
                  key={n.id}
                  transform={`translate(${n.x}, ${n.y})`}
                  onClick={() => setSelectedId(n.id)}
                  onKeyDown={(ev) => {
                    if (ev.key === "Enter" || ev.key === " ") {
                      ev.preventDefault();
                      setSelectedId(n.id);
                    }
                  }}
                  tabIndex={0}
                  role="button"
                  aria-label={`${n.kind}: ${n.label}`}
                  className="cursor-pointer focus:outline-none"
                >
                  <rect
                    x={-70}
                    y={-18}
                    width={140}
                    height={36}
                    rx={14}
                    fill={bg}
                    stroke={isSelected ? "#0047DF" : "rgba(23,25,31,0.18)"}
                    strokeWidth={isSelected ? 2.5 : 1}
                  />
                  <text
                    textAnchor="middle"
                    y={4}
                    fontSize={10.5}
                    fontWeight={600}
                    fill={isPatient ? "#FFFFFF" : "#17191F"}
                  >
                    {n.label.length > 20 ? `${n.label.slice(0, 19)}…` : n.label}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      )}

      {effectiveMode === "table" && (
        <div className="medras-card overflow-x-auto bg-surface p-5">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-ink/15 text-[11px] uppercase tracking-wider text-inkMuted">
                <th className="py-2.5 pr-3 font-semibold">Category</th>
                <th className="py-2.5 pr-3 font-semibold">Item</th>
                <th className="py-2.5 pr-3 font-semibold">Details</th>
                <th className="py-2.5 font-semibold">Source Evidence</th>
              </tr>
            </thead>
            <tbody>
              {graph.nodes.map((n) => {
                const ev = resolveNodeEvidence(n, graph.edges);
                const entries = formatMetaEntries(n.meta as Record<string, unknown> | undefined);
                return (
                  <tr key={n.id} className="border-b border-ink/10 last:border-b-0">
                    <td className="py-2.5 pr-3 font-mono text-[11px] uppercase text-inkMuted">
                      {n.kind.replace("_", " ")}
                    </td>
                    <td className="py-2.5 pr-3 font-semibold">{n.label}</td>
                    <td className="py-2.5 pr-3 text-[11px] text-inkMuted">
                      {entries.length > 0
                        ? entries.map(([k, v]) => `${k}: ${v}`).join(" · ")
                        : "—"}
                    </td>
                    <td className="py-2.5">
                      {ev.docId && onSelectDocument ? (
                        <button
                          type="button"
                          onClick={() => onSelectDocument(ev.docId!, ev.page)}
                          className="medras-btn pastel-surface inline-flex items-center gap-1 bg-lilac px-3 py-1 text-[11px] font-semibold"
                        >
                          <Eye className="h-3 w-3" /> Page {ev.page}
                        </button>
                      ) : (
                        <span className="text-[11px] text-inkMuted">Profile record</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {selectedNode && (
        <div className="medras-card-sm pastel-surface flex flex-wrap items-center justify-between gap-3 bg-powderBlue p-4 text-xs">
          <div>
            <div className="text-sm font-bold text-[#17191F]">
              {selectedNode.label}
              <span className="ml-2 rounded-full bg-white/80 px-2 py-0.5 font-mono text-[10px] uppercase text-[#0047DF]">
                {selectedNode.kind.replace("_", " ")}
              </span>
            </div>
            <div className="mt-1.5 flex flex-wrap gap-2 text-[11px] text-[#17191F]/80">
              {formatMetaEntries(selectedNode.meta as Record<string, unknown> | undefined).map(([k, v]) => (
                <span key={k} className="rounded-md bg-white/60 px-2 py-0.5">
                  {k}: <strong>{v}</strong>
                </span>
              ))}
            </div>
          </div>
          {selectedEvidence.docId && onSelectDocument && (
            <button
              type="button"
              onClick={() => onSelectDocument(selectedEvidence.docId!, selectedEvidence.page)}
              className="medras-btn-primary inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold"
            >
              <Eye className="h-3.5 w-3.5" /> Inspect Source (Page {selectedEvidence.page})
            </button>
          )}
        </div>
      )}
    </div>
  );
}
