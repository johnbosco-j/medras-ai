"use client";

import React, { useState } from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  ArrowRight,
  CalendarCheck,
  CheckCircle2,
  Cpu,
  FileSearch,
  FileText,
  Lock,
  Mic,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";
import { DocToIntelligence3D } from "@/components/DocToIntelligence3D";
import { MedrasLogo } from "@/components/MedrasLogo";
import { ThemeToggle } from "@/components/ThemeProvider";
import { VoiceOrb3D, VoiceState } from "@/components/VoiceOrb3D";

const EDITORIAL_PILLARS = [
  {
    id: "01",
    tabLabel: "01 · Access Gap",
    title: "The Discharge Comprehension Gap",
    subtitle: "Why clinic papers fail patients once they reach home",
    unlocks: "Cited plain-language answers in Tamil, English, and Tanglish",
    bg: "bg-lilac/65",
    summary:
      "In a 2020 PLOS ONE study across three public hospitals in India (Humphries et al., n = 546 chronic NCD patients), only roughly a quarter demonstrated good understanding of key post-discharge instructions. Fragmented paper files and medical English leave families unsure what to take and when to return.",
    bullets: [
      "Records remain locked behind clinical shorthand unless explained in the patient's everyday language.",
      "Older adults and caregivers need clear side-by-side comparisons across dates without unit confusion.",
    ],
  },
  {
    id: "02",
    tabLabel: "02 · Voice Care OS",
    title: "Voice-First Multilingual Companion",
    subtitle: "Ask MEDRAS in Tamil, Tanglish, or Indian English",
    unlocks: "Hands-free questioning, Sarvam neural audio, and natural turn-taking",
    bg: "bg-powderBlue/70",
    summary:
      "Speaking is the primary entry point. Powered by Sarvam Bulbul v4 Flash (gokul_ta_narration at 1.0x pace) and Saaras v4 transcription when configured, MEDRAS interrupts cleanly on barge-in, avoids reading raw timestamps or internal codes, and keeps exact numbers grounded.",
    bullets: [
      "Preserves exact drug names, values, units, and reference intervals inside regional speech.",
      "Microphone suspends while MEDRAS speaks so the assistant never hears its own reply.",
    ],
  },
  {
    id: "03",
    tabLabel: "03 · Verified Safety",
    title: "Teach-Back & Explicit Confirmation",
    subtitle: "Verification before any care task enters your schedule",
    unlocks: "Zero fabricated calendar entries or silent instruction mismatches",
    bg: "bg-mint/70",
    summary:
      "After hearing an instruction, patients restate medicine timing (such as after breakfast vs before breakfast). MEDRAS flags mismatches for clinician review and reads back follow-up dates in IST before creating local calendar reminders and .ics downloads.",
    bullets: [
      "Never diagnoses disease, alters prescriptions, or invents missing appointment times.",
      "Compares historical lab metrics only when units match cleanly across reports.",
    ],
  },
  {
    id: "04",
    tabLabel: "04 · Patient Privacy",
    title: "Accessible by Design, Isolated by Default",
    subtitle: "2D fallbacks, mobile bottom navigation, and strict session isolation",
    unlocks: "Safe Care Circle sharing with server-enforced consent boundaries",
    bg: "bg-peach/70",
    summary:
      "Every 3D presence has an accessible 2D and tabular alternative. Patient records remain separated server-side via signed session cookies and consent checks, while untrusted strings inside uploaded documents are screened against prompt injection.",
    bullets: [
      "Cross-profile reads without explicit consent are blocked with HTTP 403 server-side.",
      "Raw UUID profile identifiers are kept out of everyday consumer screens.",
    ],
  },
  {
    id: "05",
    tabLabel: "05 · Open Stack",
    title: "Independent MEDRAS SDK & Keyless Core",
    subtitle: "Starts with docker compose up and zero required cloud secrets",
    unlocks: "Audited medras_intelligence Python SDK with deterministic safety gates",
    bg: "bg-lilac/65",
    summary:
      "Our independent MIT-licensed medras_intelligence v0.2.0 Python package passes 47/47 unit tests and 57/57 synthetic dialogue expectations with zero runtime dependencies. Local PDFium, pdfplumber, MEDRAS Vision spatial table reconstruction, and Tesseract extraction operate without external keys.",
    bullets: [
      "Optional cloud keys (Sarvam voice, Google Calendar OAuth) enhance features cleanly and surface honest 'key not set' states when absent.",
      "Designed for future consent-based ABDM / FHIR interoperability without implying current regulatory approval.",
    ],
  },
];

const HERO_DEMO_STATES: Array<{
  state: VoiceState;
  label: string;
  amp: number;
  prompt: string;
  reply: string;
}> = [
  {
    state: "IDLE",
    label: "Ready",
    amp: 0.14,
    prompt: "“Ennoda latest blood report-la Blood Urea evlo irukku?”",
    reply: "Ready to answer using page-cited measurements from your uploaded lab files.",
  },
  {
    state: "LISTENING",
    label: "Listening",
    amp: 0.72,
    prompt: "Listening in Tamil + English…",
    reply: "Capturing real voice energy via MediaRecorder or browser Web Speech.",
  },
  {
    state: "RETRIEVING",
    label: "Searching documents",
    amp: 0.48,
    prompt: "Matching Renal Lab Panel · Page 1…",
    reply: "Blood Urea 34 mg/dL · Reference 15 – 40 · Exact line verified in source scan.",
  },
  {
    state: "SPEAKING",
    label: "Speaking",
    amp: 0.65,
    prompt: "Sarvam Bulbul v4 Flash · gokul_ta_narration (1.0x)",
    reply: "“உங்கள் Blood Urea அளவு 34 mg/dL ஆக உள்ளது. இது சாதாரண அளவிற்குள் உள்ளது.”",
  },
];

export default function LandingPage() {
  const [activePillar, setActivePillar] = useState(0);
  const [heroIdx, setHeroIdx] = useState(0);
  const current = EDITORIAL_PILLARS[activePillar];
  const heroSample = HERO_DEMO_STATES[heroIdx];

  return (
    <div className="min-h-screen bg-ivory text-ink">
      {/* Editorial Top Bar */}
      <header className="sticky top-0 z-40 border-b border-ink/10 bg-ivory/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-2 px-4 py-3 sm:gap-4 sm:px-8 sm:py-3.5">
          <MedrasLogo />
          <nav aria-label="Landing navigation" className="hidden items-center gap-7 text-xs font-semibold text-inkMuted md:flex">
            <a href="#problem" className="transition-colors hover:text-electric">
              Accessibility Problem
            </a>
            <a href="#experience" className="transition-colors hover:text-electric">
              Product Experience
            </a>
            <a href="#pillars" className="transition-colors hover:text-electric">
              Intelligence &amp; Safety
            </a>
            <a href="#architecture" className="transition-colors hover:text-electric">
              Local Stack &amp; SDK
            </a>
          </nav>
          <div className="flex shrink-0 items-center gap-2 sm:gap-2.5">
            <ThemeToggle />
            <Link
              href="/app?demo=1"
              className="medras-btn hidden whitespace-nowrap bg-sunYellow px-4 py-2 text-xs font-bold text-[#17191F] sm:inline-flex"
            >
              Guided Demo
            </Link>
            <Link
              href="/app"
              className="medras-btn-primary inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap px-3.5 py-2 text-xs font-bold sm:px-5 sm:text-sm"
            >
              Try MEDRAS <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </header>

      <main id="main-content" className="mx-auto max-w-6xl px-5 pb-24 pt-10 sm:px-8 sm:pt-14">
        {/* Hero Section */}
        <section className="grid items-center gap-10 lg:grid-cols-12">
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35 }}
            className="lg:col-span-7"
          >
            <div className="pastel-surface mb-5 inline-flex items-center gap-2 rounded-full bg-sunYellow/85 px-4 py-1.5 text-xs font-bold text-[#17191F]">
              <Sparkles className="h-3.5 w-3.5 text-electric" aria-hidden="true" />
              Healthcare Access · Tamil · English · Hindi (Beta)
            </div>

            <h1 className="text-4xl font-extrabold leading-[1.05] tracking-tight sm:text-6xl">
              Your medical records{" "}
              <span className="editorial-italic font-normal text-electric">have a voice.</span>
            </h1>

            <p className="mt-4 font-mono text-xs font-semibold uppercase tracking-widest text-teal">
              Your Health. Your Language. Your Voice.
            </p>

            <p className="mt-4 max-w-xl text-base leading-relaxed text-inkMuted sm:text-lg">
              Understand lab reports, hospital discharge summaries, and medicine timings simply by
              speaking. Every answer traces back to an original document page and asks your explicit
              confirmation before saving care tasks.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3.5">
              <Link
                href="/app"
                className="medras-btn-primary inline-flex items-center gap-2 px-7 py-3.5 text-base font-bold"
              >
                Try MEDRAS <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                href="/app?demo=1"
                className="medras-btn pastel-surface inline-flex items-center gap-2 bg-sunYellow px-6 py-3.5 text-sm font-bold text-[#17191F]"
              >
                <Mic className="h-4 w-4 text-electric" aria-hidden="true" /> Guided Demo
              </Link>
              <Link
                href="/app?tab=vault"
                className="medras-btn inline-flex items-center gap-2 bg-surface px-5 py-3.5 text-sm font-semibold text-ink"
              >
                <FileText className="h-4 w-4 text-teal" aria-hidden="true" /> Health Vault
              </Link>
            </div>

            <p className="mt-5 text-xs leading-relaxed text-inkMuted">
              Built by Riven for the Scaler × Wispr Flow Build for Bharat hackathon. Explains
              uploaded documents cleanly — never diagnoses conditions, prescribes, or replaces clinical advice.
            </p>
          </motion.div>

          {/* Interactive Organic Living 3D Presence Showcase */}
          <div className="lg:col-span-5">
            <div className="medras-card overflow-hidden bg-surface p-6 text-center">
              <div className="flex flex-wrap items-center justify-center gap-1.5" role="group" aria-label="Preview voice states">
                {HERO_DEMO_STATES.map((item, idx) => (
                  <button
                    key={item.state}
                    type="button"
                    onClick={() => setHeroIdx(idx)}
                    className={`rounded-full px-3 py-1 text-[11px] font-semibold transition-colors ${
                      heroIdx === idx
                        ? "bg-electric text-white"
                        : "bg-ivory text-inkMuted hover:text-ink"
                    }`}
                  >
                    {item.label}
                  </button>
                ))}
              </div>

              <div className="my-2">
                <VoiceOrb3D
                  state={heroSample.state}
                  amplitude={heroSample.amp}
                  compact
                  onToggle={() => setHeroIdx((v) => (v + 1) % HERO_DEMO_STATES.length)}
                />
              </div>

              <div className="rounded-control border border-ink/10 bg-ivory p-3.5 text-left">
                <p className="font-mono text-[11px] font-semibold text-electric">{heroSample.prompt}</p>
                <p className="mt-1 text-xs leading-relaxed text-ink">{heroSample.reply}</p>
              </div>
            </div>
          </div>
        </section>

        {/* The Problem & Document-to-Intelligence Flow */}
        <section id="problem" className="mt-16 grid gap-6 lg:grid-cols-12">
          <div className="medras-card pastel-surface flex flex-col justify-between bg-lilac/55 p-6 sm:p-7 lg:col-span-5">
            <div>
              <span className="inline-flex rounded-full bg-white px-3 py-1 font-mono text-[11px] font-bold uppercase tracking-wider text-electric">
                The Healthcare Access Gap
              </span>
              <h2 className="mt-4 text-2xl font-bold tracking-tight sm:text-3xl">
                Millions leave clinics holding records they cannot comfortably act on.
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-[#17191F]/85">
                A 2020 <span className="font-semibold">PLOS ONE</span> study across three Indian public hospitals (Humphries et
                al., <span className="font-semibold">n = 546</span> chronic NCD patients) found only roughly one quarter showed good
                comprehension of critical post-discharge details. Regional-language households and
                older parents face lab jargon, unit shifts, and dosing confusion alone at home.
              </p>
            </div>
            <div className="mt-5 rounded-control bg-white/85 p-3.5 text-xs text-[#17191F]">
              <p className="font-semibold">MEDRAS turns passive PDFs &amp; scans into grounded action:</p>
              <p className="mt-1 font-mono text-[11px] text-teal">
                Scan → Speak → Cite Source → Teach-Back → Confirmed Local Schedule
              </p>
            </div>
          </div>

          <div className="lg:col-span-7">
            <DocToIntelligence3D />
          </div>
        </section>

        {/* Live Product Preview Showcase */}
        <section id="experience" className="mt-16">
          <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="font-mono text-xs font-semibold uppercase tracking-widest text-electric">
                Designed for Calm Household Care
              </p>
              <h2 className="mt-1.5 text-3xl font-bold tracking-tight sm:text-4xl">
                Five clear workspaces, <span className="editorial-italic font-normal text-teal">zero chart clutter</span>.
              </h2>
            </div>
            <Link
              href="/app"
              className="medras-btn inline-flex items-center gap-1.5 bg-surface px-4 py-2 text-xs font-bold text-ink"
            >
              Launch Workspace <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="grid gap-5 md:grid-cols-3">
            {[
              {
                badge: "Ask MEDRAS",
                tint: "bg-powderBlue/60",
                title: "Conversational Voice Companion",
                desc: "Living 3D audio-reactive orb, Sarvam Bulbul v4 Flash Tamil narration (gokul_ta_narration 1.0x), barge-in interruption, and clickable evidence cards inside the stream.",
                href: "/app",
              },
              {
                badge: "Health Vault",
                tint: "bg-mint/60",
                title: "Split-Screen Document Intelligence",
                desc: "Original PDF or scanned page on the left; reconstructed lab table, observations, medications, confidence scores, and review controls on the right.",
                href: "/app?tab=vault",
              },
              {
                badge: "My Health & Care Plan",
                tint: "bg-sunYellow/55",
                title: "Trends, Graph, Teach-Back & Calendar",
                desc: "Unit-safe lab range charts, Knowledge Graph citations, spoken medication teach-back checks, Emergency Passport, and verified local .ics calendar scheduling.",
                href: "/app?tab=health",
              },
            ].map((card) => (
              <Link
                key={card.badge}
                href={card.href}
                className="medras-card group flex flex-col justify-between bg-surface p-6 transition-transform hover:-translate-y-0.5"
              >
                <div>
                  <span className={`pastel-surface inline-flex rounded-full px-3 py-1 font-mono text-[11px] font-bold ${card.tint}`}>
                    {card.badge}
                  </span>
                  <h3 className="mt-4 text-lg font-bold group-hover:text-electric">{card.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-inkMuted">{card.desc}</p>
                </div>
                <span className="mt-5 inline-flex items-center gap-1 text-xs font-bold text-electric">
                  Explore <ArrowRight className="h-3.5 w-3.5" />
                </span>
              </Link>
            ))}
          </div>
        </section>

        {/* Interactive 01-05 Architecture & Safety Pillars */}
        <section id="pillars" className="mt-16">
          <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="font-mono text-xs font-semibold uppercase tracking-widest text-teal">
                Closed-Loop Architecture
              </p>
              <h2 className="mt-1.5 text-3xl font-bold tracking-tight sm:text-4xl">
                Built for <span className="editorial-italic font-normal text-electric">verified comprehension</span>, not generic chat.
              </h2>
            </div>
            <div className="flex flex-wrap gap-2" role="tablist" aria-label="MEDRAS pillars">
              {EDITORIAL_PILLARS.map((p, idx) => (
                <button
                  key={p.id}
                  type="button"
                  role="tab"
                  aria-selected={activePillar === idx}
                  onClick={() => setActivePillar(idx)}
                  className={`medras-btn px-3.5 py-2 font-mono text-xs font-semibold ${
                    activePillar === idx
                      ? "border-electric bg-electric text-white"
                      : "bg-surface text-ink"
                  }`}
                >
                  {p.tabLabel}
                </button>
              ))}
            </div>
          </div>

          <div className="grid gap-5 lg:grid-cols-12">
            <div className={`medras-card pastel-surface ${current.bg} p-7 lg:col-span-7`}>
              <div className="flex items-center justify-between">
                <span className="rounded-full bg-white px-3 py-1 font-mono text-xs font-bold text-electric">
                  {current.id}
                </span>
                <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#17191F]/70">
                  Patient Safety Architecture
                </span>
              </div>
              <h3 className="mt-5 text-2xl font-bold text-[#17191F] sm:text-3xl">{current.title}</h3>
              <p className="mt-1 editorial-italic text-lg text-[#087F78]">{current.subtitle}</p>
              <p className="mt-3 text-sm leading-relaxed text-[#17191F]/90">{current.summary}</p>
              <div className="mt-6 rounded-control bg-white/90 p-4 text-[#17191F]">
                <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-electric">
                  What This Unlocks
                </p>
                <p className="mt-1 text-sm font-semibold">{current.unlocks}</p>
              </div>
            </div>

            <div className="grid gap-4 lg:col-span-5">
              <div className="medras-card bg-surface p-6">
                <h4 className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-inkMuted">
                  <CheckCircle2 className="h-4 w-4 text-teal" aria-hidden="true" /> Engineering &amp; Clinical Boundaries
                </h4>
                <ul className="mt-3.5 space-y-3 text-sm leading-relaxed text-ink">
                  {current.bullets.map((b, i) => (
                    <li key={i} className="flex items-start gap-2.5">
                      <span className="mt-2 h-2 w-2 shrink-0 rounded-full bg-electric" />
                      <span>{b}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="grid grid-cols-3 gap-3">
                <Link
                  href="/app?tab=vault"
                  className="medras-card-sm pastel-surface bg-lilac/80 p-4 text-xs transition-transform hover:-translate-y-0.5"
                >
                  <FileSearch className="h-4 w-4 text-electric" aria-hidden="true" />
                  <p className="mt-2 font-bold">Vault OCR</p>
                  <p className="mt-0.5 text-[11px] opacity-80">Split Viewer</p>
                </Link>
                <Link
                  href="/app?tab=care"
                  className="medras-card-sm pastel-surface bg-powderBlue/80 p-4 text-xs transition-transform hover:-translate-y-0.5"
                >
                  <CalendarCheck className="h-4 w-4 text-electric" aria-hidden="true" />
                  <p className="mt-2 font-bold">Care Plan</p>
                  <p className="mt-0.5 text-[11px] opacity-80">Verified ICS</p>
                </Link>
                <Link
                  href="/app?tab=care"
                  className="medras-card-sm pastel-surface bg-mint/80 p-4 text-xs transition-transform hover:-translate-y-0.5"
                >
                  <Users className="h-4 w-4 text-teal" aria-hidden="true" />
                  <p className="mt-2 font-bold">Care Circle</p>
                  <p className="mt-0.5 text-[11px] opacity-80">403 Isolation</p>
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* Privacy, Local Operation, and Independent SDK */}
        <section id="architecture" className="mt-16 grid gap-5 md:grid-cols-3">
          <div className="medras-card bg-surface p-6">
            <div className="inline-flex rounded-xl bg-electricTint p-2.5 text-electric">
              <Lock className="h-5 w-5" aria-hidden="true" />
            </div>
            <h3 className="mt-4 text-lg font-bold">Privacy &amp; Strict Isolation</h3>
            <p className="mt-2 text-xs leading-relaxed text-inkMuted">
              Every query and preview endpoint is authenticated server-side through signed HTTP-only
              session cookies and consent checks. Prompt-injection content inside documents is
              quarantined cleanly and never drives calendar actions.
            </p>
          </div>
          <div className="medras-card bg-surface p-6">
            <div className="inline-flex rounded-xl bg-mint p-2.5 text-teal">
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <h3 className="mt-4 text-lg font-bold">Keyless Docker Core</h3>
            <p className="mt-2 text-xs leading-relaxed text-inkMuted">
              Starts cleanly with <code>docker compose up</code> and zero committed credentials using
              PDFium, pdfplumber, MEDRAS Vision spatial table reconstruction, Tesseract (eng+tam), BM25 provenance, and local ICS export.
              Optional Sarvam voice or Google OAuth always displays honest configuration status.
            </p>
          </div>
          <div className="medras-card bg-surface p-6">
            <div className="inline-flex rounded-xl bg-sunYellow/70 p-2.5 text-[#17191F]">
              <Cpu className="h-5 w-5" aria-hidden="true" />
            </div>
            <h3 className="mt-4 text-lg font-bold">Independent MEDRAS SDK</h3>
            <p className="mt-2 text-xs leading-relaxed text-inkMuted">
              Riven&apos;s MIT-licensed <code>medras_intelligence</code> v0.2.0 package routes Tamil,
              Tanglish, English, and Hindi intent safely (47/47 unit tests, 57/57 dialogue checks)
              and leaves optional experimental GGUF disabled in favor of deterministic retrieval.
            </p>
          </div>
        </section>

        {/* Bottom Honest Footer & Developer Assurance Link */}
        <section className="mt-14 flex flex-wrap items-center justify-between gap-4 rounded-card bg-[#11161D] px-6 py-5 text-[#FAFAE9]">
          <div className="flex items-center gap-3 text-xs sm:text-sm">
            <ShieldCheck className="h-5 w-5 shrink-0 text-mint" aria-hidden="true" />
            <span>
              MEDRAS AI by Riven · Healthcare Access prototype using synthetic data only · No
              clinical validation or unverified partnerships claimed.
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              href="/app?tab=assurance"
              className="rounded-full border border-white/20 px-4 py-1.5 text-xs font-semibold text-[#FAFAE9] hover:bg-white/10"
            >
              Assurance Telemetry →
            </Link>
            <Link
              href="/app"
              className="rounded-full bg-sunYellow px-4 py-1.5 text-xs font-bold text-[#17191F]"
            >
              Try MEDRAS →
            </Link>
          </div>
        </section>
      </main>
    </div>
  );
}
