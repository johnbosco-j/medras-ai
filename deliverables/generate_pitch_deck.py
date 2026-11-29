#!/usr/bin/env python3
"""
Generate MEDRAS AI Pitch Deck (18-slide Widescreen 16:9 Editorial Consumer Healthcare PDF)
Outputs selectable text (<= 30 pages, <= 10 MB) matching the redesigned Ivory / Electric Blue /
Sun Yellow product identity and verified engineering / epidemiology telemetry.
"""

from dataclasses import dataclass
from pathlib import Path

from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfgen.canvas import Canvas


FONT_NAMES = {
    "helv": "Helvetica",
    "hebo": "Helvetica-Bold",
    "cour": "Courier",
    "cobo": "Courier-Bold",
    "tiit": "Times-Italic",
}


@dataclass(frozen=True, init=False)
class Rect:
    x0: float
    y0: float
    x1: float
    y1: float

    def __init__(self, *coordinates):
        if len(coordinates) == 1:
            source = coordinates[0]
            coordinates = (source.x0, source.y0, source.x1, source.y1) if isinstance(source, Rect) else source
        for name, value in zip(("x0", "y0", "x1", "y1"), coordinates):
            object.__setattr__(self, name, value)

    @property
    def width(self):
        return self.x1 - self.x0

    @property
    def height(self):
        return self.y1 - self.y0


class Page:
    def __init__(self, canvas, height):
        self.canvas = canvas
        self.height = height

    def draw_rect(self, rect, color, fill, width, radius=0):
        c = self.canvas
        c.setStrokeColorRGB(*color)
        c.setFillColorRGB(*fill)
        c.setLineWidth(width)
        c.roundRect(
            rect.x0, self.height - rect.y1, rect.width, rect.height,
            radius * min(rect.width, rect.height), stroke=int(width > 0), fill=1,
        )

    def draw_line(self, a, b, color, width):
        self.canvas.setStrokeColorRGB(*color)
        self.canvas.setLineWidth(width)
        self.canvas.line(a[0], self.height - a[1], b[0], self.height - b[1])

    def insert_text(self, point, text, *, fontname="helv", fontsize=10, color=(0, 0, 0), align="left"):
        c = self.canvas
        c.setFont(FONT_NAMES[fontname], fontsize)
        c.setFillColorRGB(*color)
        draw = {"left": c.drawString, "right": c.drawRightString, "center": c.drawCentredString}[align]
        draw(point[0], self.height - point[1], pdf_safe(text))

    def insert_textbox(self, rect, text, *, fontname="helv", fontsize=10, color=(0, 0, 0), align="left", lineheight=1.2):
        start_x = {"left": rect.x0, "right": rect.x1, "center": (rect.x0 + rect.x1) / 2}[align]
        paragraphs = pdf_safe(text).split("\n")
        size = fontsize
        while True:
            lines = [
                line for paragraph in paragraphs
                for line in (simpleSplit(paragraph, FONT_NAMES[fontname], size, rect.width) or [""])
            ]
            if size + (len(lines) - 1) * size * lineheight <= rect.height or size <= 5:
                break
            size -= 0.25
        for row, line in enumerate(lines):
            if line:
                self.insert_text(
                    (start_x, rect.y0 + size + row * size * lineheight), line,
                    fontname=fontname, fontsize=size, color=color, align=align,
                )

    def insert_image(self, rect, *, filename, keep_proportion):
        self.canvas.drawImage(
            ImageReader(filename), rect.x0, self.height - rect.y1,
            rect.width, rect.height, preserveAspectRatio=keep_proportion, anchor="c", mask="auto",
        )


class Deck:
    def __init__(self, output):
        self.canvas = Canvas(str(output), pageCompression=True, invariant=True)
        self.canvas.setTitle("MEDRAS AI by Riven")
        self.has_page = False

    def new_page(self, *, width, height):
        if self.has_page:
            self.canvas.showPage()
        self.canvas.setPageSize((width, height))
        self.has_page = True
        return Page(self.canvas, height)

    def save(self):
        self.canvas.save()


DELIV_DIR = Path(__file__).resolve().parent
SHOTS_DIR = DELIV_DIR / "screenshots"
CROPS_DIR = SHOTS_DIR
OUT_PDF = DELIV_DIR / "MEDRAS_AI_Pitch_Deck.pdf"

W, H = 960, 540

# Editorial Consumer Healthcare Palette (normalized RGB)
def hex_rgb(value: str):
    v = value.lstrip("#")
    return tuple(int(v[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

IVORY = hex_rgb("#FAFAE9")
WHITE = hex_rgb("#FFFFFF")
INK = hex_rgb("#11161D")
SLATE = hex_rgb("#4B5563")
MUTED = hex_rgb("#6B7280")
BLUE = hex_rgb("#0047DF")
BLUE_SOFT = hex_rgb("#DCE6FF")
BLUE_LINE = hex_rgb("#B6CAF8")
YELLOW = hex_rgb("#FFE46B")
YELLOW_SOFT = hex_rgb("#FFF6CC")
TEAL = hex_rgb("#087F78")
MINT = hex_rgb("#D4EDDF")
MINT_LINE = hex_rgb("#A6D7BE")
LILAC = hex_rgb("#EADBF8")
LILAC_LINE = hex_rgb("#D2B6EE")
PEACH = hex_rgb("#FCE8D8")
PEACH_LINE = hex_rgb("#F3C4A1")
BORDER = hex_rgb("#E2E4D9")
CORAL = hex_rgb("#C93636")


def pdf_safe(txt: str) -> str:
    """Keep text strictly within standard PDF Latin/Windows-1252 glyphs without '?' fallbacks."""
    return (
        txt.replace("•", "-")
        .replace("—", "-")
        .replace("–", "-")
        .replace("→", "->")
        .replace("₹", "INR ")
        .replace(" (தமிழ்)", "")
        .replace("தமிழ்", "Tamil")
    )


def draw_panel(page, rect, fill=WHITE, stroke=BORDER, stroke_w=0.9, radius=0.05):
    r = Rect(rect)
    page.draw_rect(r, color=stroke, fill=fill, width=stroke_w, radius=radius)
    return r


def draw_pill(page, x, y, w, h, text, fill=YELLOW, fg=INK, size=8.5, font="hebo"):
    r = Rect(x, y, x + w, y + h)
    page.draw_rect(r, color=fill, fill=fill, width=0.5, radius=0.48)
    page.insert_textbox(
        Rect(x + 4, y + (h - size * 1.2) / 2, x + w - 4, y + h),
        pdf_safe(text),
        fontname=font,
        fontsize=size,
        color=fg,
        align="center",
    )


def add_header(page, slide_num: int, eyebrow: str, title: str, subtitle: str = ""):
    page.draw_rect(Rect(0, 0, W, H), color=IVORY, fill=IVORY, width=0)
    # Subtle warm brand bar
    page.draw_rect(Rect(36, 22, 42, 62), color=BLUE, fill=BLUE, width=0, radius=0.3)
    page.insert_text((54, 33), pdf_safe(eyebrow.upper()), fontname="cour", fontsize=8.5, color=BLUE)
    page.insert_text((54, 57), pdf_safe(title), fontname="hebo", fontsize=21, color=INK)
    if subtitle:
        page.insert_text((54, 74), pdf_safe(subtitle), fontname="helv", fontsize=10, color=SLATE)
    # Right editorial badge
    draw_pill(page, W - 156, 25, 120, 22, f"SLIDE {slide_num:02d} / 18", fill=BLUE_SOFT, fg=BLUE, size=8, font="cobo")
    page.draw_line((36, 86), (W - 36, 86), color=BORDER, width=0.9)


def add_footer(page, right_note="Synthetic prototype only - never diagnoses, prescribes, or claims clinical validation"):
    page.draw_line((36, H - 30), (W - 36, H - 30), color=BORDER, width=0.75)
    page.insert_text(
        (36, H - 15),
        pdf_safe("MEDRAS AI · Your Health. Your Language. Your Voice. · Riven"),
        fontname="helv",
        fontsize=8,
        color=MUTED,
    )
    page.insert_textbox(
        Rect(420, H - 23, W - 36, H - 8),
        pdf_safe(right_note),
        fontname="helv",
        fontsize=7.8,
        color=MUTED,
        align="right",
    )


def fit_image(page, img_path: Path, box, pad=6, bg=WHITE, caption=None):
    r = Rect(box)
    draw_panel(page, r, fill=bg, stroke=BORDER, stroke_w=0.9, radius=0.04)
    inner = Rect(
        r.x0 + pad,
        r.y0 + pad,
        r.x1 - pad,
        r.y1 - pad - (18 if caption else 0),
    )
    if img_path.exists():
        page.insert_image(inner, filename=str(img_path), keep_proportion=True)
    else:
        page.insert_textbox(inner, f"[Missing image: {img_path.name}]", fontsize=9, color=CORAL)
    if caption:
        page.insert_textbox(
            Rect(r.x0 + pad + 4, r.y1 - 19, r.x1 - pad - 4, r.y1 - 4),
            pdf_safe(caption),
            fontname="helv",
            fontsize=8,
            color=SLATE,
            align="left",
        )


def pick_crop(name: str, fallback: str) -> Path:
    cp = CROPS_DIR / name
    return cp if cp.exists() else SHOTS_DIR / fallback


def put_bullets(page, x, y, w, h, items, fontsize=9.8, leading=1.35, color=INK, bullet="- "):
    rect = Rect(x, y, x + w, y + h)
    lines = "\n".join(pdf_safe(f"{bullet}{item}") for item in items)
    page.insert_textbox(rect, lines, fontname="helv", fontsize=fontsize, color=color, lineheight=leading)


def card_with_bullets(page, box, title, items, fill=WHITE, badge=None, badge_fill=BLUE_SOFT, badge_fg=BLUE, title_size=11.5, body_size=9.3):
    r = draw_panel(page, box, fill=fill, stroke=BORDER, stroke_w=0.9, radius=0.05)
    top_y = r.y0 + 14
    if badge:
        draw_pill(page, r.x0 + 14, r.y0 + 12, min(len(badge) * 5.8 + 18, r.width - 28), 18, badge, fill=badge_fill, fg=badge_fg, size=7.5)
        top_y += 24
    page.insert_text((r.x0 + 14, top_y + 8), pdf_safe(title), fontname="hebo", fontsize=title_size, color=INK)
    put_bullets(page, r.x0 + 14, top_y + 18, r.width - 28, r.height - (top_y - r.y0) - 24, items, fontsize=body_size, color=SLATE)


def build():
    doc = Deck(OUT_PDF)

    # ── SLIDE 1: TITLE ──────────────────────────────────────────────────────────
    p = doc.new_page(width=W, height=H)
    p.draw_rect(Rect(0, 0, W, H), color=IVORY, fill=IVORY, width=0)
    draw_panel(p, (28, 28, W - 28, H - 28), fill=WHITE, stroke=BORDER, stroke_w=1.0, radius=0.03)
    draw_pill(p, 58, 58, 290, 24, "SCALER × WISPR FLOW · BUILD FOR BHARAT", fill=YELLOW, fg=INK, size=8.2)

    p.insert_text((58, 134), "MEDRAS AI", fontname="hebo", fontsize=38, color=INK)
    p.insert_text((58, 168), "Medical Evidence-driven Document Retrieval & Action Support", fontname="hebo", fontsize=12.5, color=TEAL)
    p.insert_text((58, 206), "Your Health. Your Language. Your Voice.", fontname="tiit", fontsize=22, color=BLUE)

    p.insert_textbox(
        Rect(58, 224, 470, 314),
        "Voice-first healthcare comprehension workspace for patients and caregivers in Tamil, Tanglish, English, and Hindi (Beta). Turns uploaded lab reports and hospital discharge papers into plain-language spoken explanations backed by exact source pages, Teach-Back safety checks, and explicitly confirmed care calendars.",
        fontname="helv",
        fontsize=10.5,
        color=SLATE,
        lineheight=1.42,
    )

    draw_panel(p, (58, 330, 468, 412), fill=BLUE_SOFT, stroke=BLUE_LINE, radius=0.06)
    p.insert_text((74, 353), "Company: Riven  ·  Track: Healthcare Access  ·  Tamil Nadu", fontname="hebo", fontsize=10, color=INK)
    p.insert_text((74, 373), "Keyless core: docker compose up   (Next.js 16 + FastAPI + SQLite)", fontname="cour", fontsize=9, color=BLUE)
    p.insert_text((74, 393), "Boundary: Synthetic prototype only · No clinical validation claimed", fontname="helv", fontsize=9, color=SLATE)

    draw_pill(p, 58, 434, 126, 26, "Source-linked Answers", fill=MINT, fg=TEAL, size=8.2)
    draw_pill(p, 194, 434, 136, 26, "gokul_ta_narration 1.0x", fill=LILAC, fg=INK, size=8.0)
    draw_pill(p, 340, 434, 128, 26, "44/44 UI Tests Pass", fill=YELLOW, fg=INK, size=8.2)

    fit_image(p, DELIV_DIR / "thumbnail.png", (492, 62, W - 56, 468), pad=8, bg=IVORY, caption="Editorial Healthcare Identity · Pearlescent Living Voice Presence")
    add_footer(p, "Submission Deck · Generated 29 Nov 2026")

    # ── SLIDE 2: THE PATIENT ACCESS PROBLEM ────────────────────────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 2, "01 · Accessibility Problem", "Paper instructions fail patients the moment they leave the clinic", "Language, unit shifts, medication schedules, and billing friction create real post-discharge safety gaps.")

    draw_panel(p, (36, 102, 344, 492), fill=LILAC, stroke=LILAC_LINE, radius=0.04)
    p.insert_text((54, 132), "Why passive PDFs fail households", fontname="hebo", fontsize=14.5, color=INK)
    p.insert_textbox(
        Rect(54, 146, 326, 290),
        "Most Indian diagnostic panels and discharge summaries are printed in condensed English tables with clinical abbreviations, reference intervals from differing analyzers, and tiny tabular dosing shorthand.",
        fontname="helv",
        fontsize=10,
        color=SLATE,
        lineheight=1.45,
    )
    draw_panel(p, (54, 286, 326, 470), fill=WHITE, stroke=BORDER, radius=0.05)
    p.insert_text((70, 310), "CLOSED-LOOP REMEDY", fontname="cobo", fontsize=8.5, color=BLUE)
    put_bullets(p, 70, 326, 240, 132, [
        "Scan PDF or bedside camera photo",
        "Speak in Tamil, Tanglish, or English",
        "Inspect source highlight on left page",
        "Verify med timing via Teach-Back",
        "Confirm calendar reminder explicitly",
    ], fontsize=9.5, color=INK)

    cards2 = [
        ("01 · Language & Jargon Gap", "Rural and older adults struggle to parse medical terms like 'Serum Creatinine', 'Blood Urea', or 'OD / BD / HS' in rushed English summaries.", PEACH),
        ("02 · Unit & Range Confusion", "Comparing values over months is error-prone when one lab prints mg/dL and another uses mmol/L or omits intervals.", BLUE_SOFT),
        ("03 · Post-Discharge Dosing Drift", "Missed before-food vs after-breakfast constraints lead to avoidable adverse symptoms between outpatient visits.", MINT),
        ("04 · Opaque Invoices & Fragmentation", "Unfamiliar package charges, duplicates, and unindexed WhatsApp PDFs leave caregivers overwhelmed without audit tools.", YELLOW_SOFT),
    ]
    coords2 = [(362, 102, 636, 288), (652, 102, W - 36, 288), (362, 304, 636, 492), (652, 304, W - 36, 492)]
    for (ct, cb, cf), box in zip(cards2, coords2):
        card_with_bullets(p, box, ct, [cb], fill=cf, title_size=12, body_size=9.8)
    add_footer(p)

    # ── SLIDE 3: SOURCED EPIDEMIOLOGY & INDIA CONTEXT ──────────────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 3, "01 · Sourced Clinical Context", "Published Indian data underscores why mother-tongue clarity matters", "Every clinical figure cited here traces directly to peer-reviewed studies and official MoHFW/WHO disclosures.")

    stat_cards = [
        ("~25%", "Good Post-Discharge Comprehension", "Humphries C et al., PLOS ONE (2020), DOI: 10.1371/journal.pone.0230438 - n = 546 chronic NCD patients across 3 public hospitals in Himachal Pradesh & Kerala.", BLUE_SOFT, BLUE),
        ("101M", "Adults Living with Diabetes", "Anjana RM et al., The Lancet Diabetes & Endocrinology (June 2023), ICMR-INDIAB-17 across 31 Indian states/UTs (11.4% prevalence; 136M prediabetes).", MINT, TEAL),
        ("315M", "Adults with Hypertension", "ICMR-INDIAB-17 national survey (2023) reporting 35.5% hypertension prevalence driving repeated lab monitoring and multidrug regimens.", LILAC, INK),
        ("75M", "WHO / MoHFW 75/25 Target", "India's 75/25 initiative aims to put 75 million adults with hypertension or diabetes under standardized primary care.", YELLOW_SOFT, INK),
    ]
    for idx, (big, lbl, src, cf, tc) in enumerate(stat_cards):
        col, row = idx % 2, idx // 2
        x0 = 36 + col * 452
        y0 = 102 + row * 142
        draw_panel(p, (x0, y0, x0 + 436, y0 + 128), fill=cf, stroke=BORDER, radius=0.05)
        p.insert_text((x0 + 18, y0 + 46), big, fontname="hebo", fontsize=28, color=tc)
        p.insert_text((x0 + 114, y0 + 38), lbl, fontname="hebo", fontsize=12.5, color=INK)
        p.insert_textbox(Rect(x0 + 114, y0 + 48, x0 + 418, y0 + 116), src, fontname="helv", fontsize=9.2, color=SLATE, lineheight=1.35)

    draw_panel(p, (36, 392, W - 36, 492), fill=WHITE, stroke=BLUE_LINE, radius=0.05)
    p.insert_text((54, 417), "Why existing portals fall short for these 75M+ chronic patients", fontname="hebo", fontsize=11.5, color=BLUE)
    p.insert_textbox(
        Rect(54, 428, W - 54, 480),
        "Generic diagnostic portals show static English numbers; general chatbots invent clinical advice without provenance. NIHR & BMJ Open research highlights how hurried handovers break continuity when family caregivers lack mother-tongue medication recall tools. MEDRAS bridges the post-visit comprehension gap safely - never prescribing or diagnosing.",
        fontname="helv",
        fontsize=9.6,
        color=SLATE,
        lineheight=1.38,
    )
    add_footer(p, "Sources: Humphries et al. PLOS ONE 2020; Anjana et al. Lancet D&E 2023; WHO India 75/25")

    # ── SLIDE 4: TARGET USERS & ACCESSIBILITY ──────────────────────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 4, "02 · Target Users & Accessibility", "Built for multilingual patients, seniors, and shared family care", "Calm editorial contrast, zero visual clutter, and hardware-agnostic 2D/3D fallbacks.")

    personas = [
        ("Chronic Care Patients", "Tracking renal, glycemic, or lipid markers across serial clinic visits.", [
            "Ask in Tamil, Tanglish, or Indian English",
            "Inspect exact page & value citation before trusting",
            "Spot trends across visits without unit mix-ups",
        ], BLUE_SOFT),
        ("Elderly Parents at Home", "High readability without dashboard overwhelm or tiny tables.", [
            "Sarvam gokul_ta_narration neural voice (1.0x default)",
            "Adjustable playback rate (0.85x to 1.25x)",
            "Stop / barge-in interrupt & repeat replay buttons",
        ], MINT),
        ("Family Caregivers", "Coordinating parent follow-ups across separate isolated profiles.", [
            "Server-enforced HTTP 403 profile & consent separation",
            "Spoken Teach-Back reveals medication timing drift early",
            "Explicit follow-up confirmation to local .ics calendar",
        ], YELLOW_SOFT),
    ]
    for i, (ptitle, psub, pitems, pfill) in enumerate(personas):
        x0 = 36 + i * 300
        draw_panel(p, (x0, 102, x0 + 286, 356), fill=pfill, stroke=BORDER, radius=0.05)
        p.insert_text((x0 + 16, 128), ptitle, fontname="hebo", fontsize=12.5, color=INK)
        p.insert_textbox(Rect(x0 + 16, 138, x0 + 270, 174), psub, fontname="helv", fontsize=9.2, color=SLATE, lineheight=1.3)
        put_bullets(p, x0 + 16, 184, 254, 158, pitems, fontsize=9.3, color=INK)

    draw_panel(p, (36, 374, W - 36, 492), fill=WHITE, stroke=BORDER, radius=0.05)
    p.insert_text((54, 398), "ACCESSIBILITY & RESPONSIVE ASSURANCE (VERIFIED IN PLAYWRIGHT)", fontname="cobo", fontsize=8.8, color=BLUE)
    acc_cols = [
        ("Languages", "Tamil · English · Tanglish · Hindi (Beta) with per-language neural voice settings."),
        ("2D & Motion Guards", "Auto prefers-reduced-motion support plus instant 2D toggle for Voice Orb & Knowledge Graph."),
        ("Verified Viewports", "0px horizontal overflow across 1440px desktop, 768px tablet, 390px & 360px mobile layouts."),
        ("Day & Night Care", "Warm Ivory editorial light surface + calibrated high-contrast Dark Mode."),
    ]
    for idx, (ak, av) in enumerate(acc_cols):
        ax = 54 + idx * 214
        p.insert_text((ax, 420), ak, fontname="hebo", fontsize=10, color=INK)
        p.insert_textbox(Rect(ax, 428, ax + 198, 480), av, fontname="helv", fontsize=8.8, color=SLATE, lineheight=1.3)
    add_footer(p)

    # ── SLIDE 5: CONSUMER REDESIGN & BEFORE/AFTER ──────────────────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 5, "03 · Consumer Product Redesign", "From engineering dashboard to five serene consumer workspaces", "Removed nested borders, raw UUIDs, and machine clutter in favor of editorial clarity.")

    fit_image(p, pick_crop("landing_hero.png", "01_landing_desktop.png"), (36, 102, 584, 492), pad=6, bg=WHITE, caption="Redesigned Editorial Landing Page (:3000) · Live 4-state GLSL Orb Preview")

    card_with_bullets(p, (600, 102, W - 36, 286), "5 Streamlined Consumer Tabs", [
        "Home: calm overview, recent records & quick prompts",
        "Ask MEDRAS: conversational Q&A + spoken orb stream",
        "Health Vault: gallery upload + split-screen table verifier",
        "My Health: unit-safe lab trends, medications & 3D graph",
        "Care Plan: Teach-Back safety check & .ics schedule",
    ], fill=BLUE_SOFT, badge="CONSUMER WORKSPACE", title_size=11.5, body_size=9.2)

    card_with_bullets(p, (600, 300, W - 36, 492), "Editorial Hygiene Applied", [
        "Raw UUIDs & ISO timestamps scrubbed into IST human dates",
        "Engineering walkthrough moved behind optional Guided Demo toggle",
        "Developer Release Assurance isolated in footer diagnostics link",
        "Hard black box shadows replaced with hairline borders & soft depth",
    ], fill=WHITE, badge="VISUAL TRANSFORMATION", badge_fill=MINT, badge_fg=TEAL, title_size=11.5, body_size=9.1)
    add_footer(p)

    # ── SLIDE 6: VOICE CARE COMPANION & LIMITS ─────────────────────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 6, "04 · Voice Experience", "Natural multilingual voice Q&A with explicit consent & citation", "Organic 96x96 custom GLSL shader sphere + Sarvam Bulbul v4 Flash + traceable answers.")

    fit_image(p, SHOTS_DIR / "02_voice_desk_tamil.png", (36, 102, 472, 344), pad=5, bg=WHITE, caption="Ask MEDRAS Workspace · Pearlescent Living Voice Presence & Voice Studio")
    fit_image(p, pick_crop("blood_urea_qa.png", "12_voice_desk_blood_urea_qa.png"), (488, 102, W - 36, 344), pad=5, bg=WHITE, caption="Grounded Q&A · Blood Urea 34 mg/dL (Ref 15–40) with Inline Source Citation")

    card_with_bullets(p, (36, 358, 472, 492), "Delivered Voice Architecture", [
        "Sarvam Bulbul v4 Flash neural synthesis (gokul_ta_narration at 1.0x default)",
        "Saaras v4 STT + automatic honest fallback banner if keys are absent",
        "Interruptible speech / barge-in control, replay button, Voice Studio tuning",
        "Explicit consent toggle before mic access; spoken confirmation before Care Plan edits",
    ], fill=WHITE, title_size=11, body_size=9.0)

    card_with_bullets(p, (488, 358, W - 36, 492), "Verification Boundary (Honest Disclosure)", [
        "Synthesized audio generation & playback verified against running backend HTTP 200",
        "Physical hardware microphone capture remains NOT TESTED in headless CI",
        "Human native-speaker clinical listening evaluation remains NOT TESTED",
        "Live demo uses synthetic records & curated Tamil/Tanglish voice prompts only",
    ], fill=YELLOW_SOFT, title_size=11, body_size=9.0)
    add_footer(p)

    # ── SLIDE 7: SPLIT-SCREEN DOCUMENT INTELLIGENCE ────────────────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 7, "05 · Health Vault & Split Viewer", "Original source scan beside reconstructed clinical tables", "Patients and reviewers can trace every extracted observation back to page coordinates and verify uncertain rows.")

    fit_image(p, pick_crop("vault_and_viewer.png", "03_source_viewer_modal.png"), (36, 102, 624, 492), pad=6, bg=WHITE, caption="Health Vault & Inline Split Viewer · Reconstructed Lab Table + Page Anchor Highlight")

    card_with_bullets(p, (640, 102, W - 36, 290), "Transparent Extraction UI", [
        "Left panel: Zoomable PDF/PNG page, anchor highlight box, page switcher",
        "Right panel: Reconstructed Lab Table (Measurement, Result & Unit, Ref Interval, Source)",
        "Inline Edit & Verify modal persisting corrections to SQLite via /observations/{id}/verify",
        "Raw OCR text inspection tab + quality suggestions & reprocess action",
    ], fill=WHITE, badge="READER v2.0 PROVENANCE", title_size=11.5, body_size=9.1)

    card_with_bullets(p, (640, 304, W - 36, 492), "Honest Engine Provenance", [
        "Keyless core runs PDFium + pdfplumber + Tesseract (eng+tam)",
        "Quality flags highlight low contrast, skew, or incomplete numeric rows",
        "The source viewer shows reconstructed rows, original pages and review state",
        "Never marks uploads indexed until backend stage completes",
    ], fill=MINT, badge="NO FAKE OCR OR VISION", badge_fill=WHITE, badge_fg=TEAL, title_size=11.5, body_size=9.1)
    add_footer(p)

    # ── SLIDE 8: MY HEALTH TRENDS, 3D GRAPH & TEACH-BACK ───────────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 8, "06 · Longitudinal Health & Safety Gate", "Multi-date range curves, 3D Knowledge Graph, and Teach-Back", "Prevents silent unit mixing across reports and catches medication misunderstanding before scheduling.")

    fit_image(p, pick_crop("labs_trends.png", "05_labs_and_timeline.png"), (36, 102, 472, 344), pad=5, bg=WHITE, caption="My Health · Unit-Safe Lab Comparison (Blood Urea 42 → 34 mg/dL)")
    fit_image(p, SHOTS_DIR / "08_teachback_mismatch.png", (488, 102, W - 36, 344), pad=5, bg=WHITE, caption="Care Plan · Teach-Back Spoken Recall Check + Clinician Review Flag")

    card_with_bullets(p, (36, 358, 472, 492), "Longitudinal Intelligence", [
        "Groups repeated tests only when measurement units match safely (mg/dL, g/dL)",
        "Overlays shaded normal reference intervals & longitudinal trend deltas",
        "Interactive pearlescent 3D Knowledge Graph linking docs -> labs -> meds -> tasks",
    ], fill=BLUE_SOFT, title_size=11, body_size=9.0)

    card_with_bullets(p, (488, 358, W - 36, 492), "Teach-Back & Local Care Calendar", [
        "Patient repeats extracted dosing plan ('Medicine A 500mg after breakfast') in own words",
        "Deterministic rule checks detect 'before food' vs 'after breakfast' mismatch & alert user",
        "Confirming follow-up exports valid Asia/Kolkata .ics calendar event locally",
    ], fill=PEACH, title_size=11, body_size=9.0)
    add_footer(p)

    # ── SLIDE 9: SAFETY ENGINEERING & SECURITY BOUNDARIES ──────────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 9, "07 · Clinical & Security Guardrails", "Strict boundaries across retrieval, prompts, profiles, and actions", "Every claim is backed by server-enforced rules and authenticated proxy boundaries.")

    guardrails = [
        ("No Clinical Scope Creep", [
            "Explicitly states prototype limits in UI & answers",
            "Never emits independent diagnoses or drug changes",
            "Flags red-flag terms to Indian 108 / 112 helplines",
        ], PEACH),
        ("Evidence & Abstention", [
            "Mandatory document + page citations on numeric answers",
            "Distinguishes missing field vs OCR failure vs ambiguity",
            "Quarantines embedded prompt injections inside scans",
        ], BLUE_SOFT),
        ("Tenant Isolation (403 RLS)", [
            "Signed HTTP-only session cookie via /api/proxy/*",
            "X-Profile-ID validated against ConsentGrant records",
            "Cross-profile read/preview attempts blocked with 403",
        ], MINT),
        ("Explicit Confirmation & Privacy", [
            "Zero side-effect calendar writes without spoken/UI confirm",
            "Idempotency keys prevent duplicate task creation",
            "Zero-PHI redacted structured Privacy Audit Logs",
        ], LILAC),
    ]
    for idx, (gt, gitems, gf) in enumerate(guardrails):
        col, row = idx % 2, idx // 2
        bx0 = 36 + col * 452
        by0 = 102 + row * 198
        card_with_bullets(p, (bx0, by0, bx0 + 436, by0 + 184), gt, gitems, fill=gf, title_size=12, body_size=9.6)
    add_footer(p)

    # ── SLIDE 10: SYSTEM ARCHITECTURE ──────────────────────────────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 10, "08 · System Architecture", "Keyless two-container Docker Compose stack with typed SDK core", "Zero external credentials required to launch locally via docker compose up.")

    fit_image(p, DELIV_DIR / "architecture_diagram.png", (36, 102, W - 36, 424), pad=5, bg=WHITE)

    draw_panel(p, (36, 434, W - 36, 492), fill=WHITE, stroke=BORDER, radius=0.05)
    p.insert_textbox(
        Rect(52, 444, W - 52, 486),
        "Startup: cd medras-app && docker compose up · Frontend (:3000) Next.js 16 App Router proxies authenticated requests to FastAPI (:8000) backed by medras_data SQLite volume. Optional Sarvam voice / Google Calendar OAuth activate gracefully without hiding offline/fallback states.",
        fontname="helv",
        fontsize=9.3,
        color=INK,
        lineheight=1.35,
    )
    add_footer(p)

    # ── SLIDE 11: MEDRAS_INTELLIGENCE SDK & OFFLINE BOUNDARY ───────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 11, "09 · Independent Intelligence & Offline Truth", "Modular medras_intelligence v0.2.0 SDK + honest persistence boundary", "Zero runtime dependencies, deterministic safety gates, and transparent browser-memory disclosures.")

    card_with_bullets(p, (36, 102, 514, 310), "medras_intelligence SDK (v0.2.0 · MIT)", [
        "Zero runtime dependencies; wheel built & tested in 0.243s macOS / 0.170s Linux arm64",
        "47/47 unit tests passing + 57/57 dialogue checks (14 presentation, 11 retrieval, 11 teach-back, 21 change-rejection)",
        "7 small supervised stdlib intent/safety classifiers (advisory helpers)",
        "Experimental GGUF Qwen trial scored only 1/12 exact quote match — kept disabled by default in favor of deterministic retrieval",
    ], fill=WHITE, badge="INDEPENDENT PACKAGE", title_size=11.5, body_size=9.1)

    card_with_bullets(p, (36, 324, 514, 492), "Keyless vs Offline Reality Check", [
        "Localhost Docker Compose operates keyless on LAN/machine without paid API keys",
        "Emergency Health Passport & Queued Actions reside in browser page memory only",
        "Explicit UI disclosures warn that offline queue does not persist across page refresh/restart",
        "No fabricated Service Worker full-offline claim made",
    ], fill=YELLOW_SOFT, badge="HONEST BOUNDARY", badge_fill=WHITE, badge_fg=INK, title_size=11.5, body_size=9.0)

    fit_image(p, SHOTS_DIR / "09_care_safety_dark.png", (530, 102, W - 36, 492), pad=6, bg=INK, caption="Dark Theme Ask MEDRAS · High-Contrast Comfort for Evening Caregivers")
    add_footer(p)

    # ── SLIDE 12: REUSE AUDIT & LICENSING BLOCKERS ─────────────────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 12, "10 · Governance & Reuse Hygiene", "Audited engineering provenance and pre-release licensing disclosures", "Following workspace transparency rules: every adapted pattern and open license blocker is documented explicitly.")

    reuses = [
        ("Nijam AI", "Document pipeline structure & claim verification discipline"),
        ("SAFER-PALS", "KDTree regional healthcare reach logic & public helpline cues"),
        ("NNDL Hub", "FastAPI async architecture & SQLite schema patterns"),
        ("Sous", "Conversational timer confirmation & .ics reminder export"),
        ("Clareo", "Split-panel source evidence highlighting interaction"),
        ("LICET ERP", "Role/profile consent isolation & zero-PHI audit logging"),
    ]
    for i, (rname, rdesc) in enumerate(reuses):
        col, row = i % 2, i // 2
        rx0 = 36 + col * 276
        ry0 = 102 + row * 94
        draw_panel(p, (rx0, ry0, rx0 + 262, ry0 + 82), fill=WHITE, stroke=BORDER, radius=0.05)
        p.insert_text((rx0 + 14, ry0 + 26), rname, fontname="hebo", fontsize=11.5, color=BLUE)
        p.insert_textbox(Rect(rx0 + 14, ry0 + 34, rx0 + 248, ry0 + 74), rdesc, fontname="helv", fontsize=9.0, color=SLATE, lineheight=1.3)

    card_with_bullets(p, (592, 102, W - 36, 384), "Open Release Blockers (Must Resolve First)", [
        "The app uses PDFium, pdfplumber and ReportLab. The repository includes upstream notices and approved Riven MIT attribution.",
        "Internal Riven code reuse (docs/REUSE_AUDIT.md) requires explicit owner redistribution authorization prior to public GitHub release.",
        "Independent public deployment requires hosted FastAPI + persistent OCR/PDF volume (Vercel static hosting alone is insufficient).",
    ], fill=PEACH, badge="LEGAL & INFRASTRUCTURE GATE", badge_fill=CORAL, badge_fg=WHITE, title_size=11.5, body_size=9.2)

    draw_panel(p, (592, 396, W - 36, 492), fill=MINT, stroke=MINT_LINE, radius=0.05)
    p.insert_text((608, 420), "Reference Integrity Rule", fontname="hebo", fontsize=11, color=TEAL)
    p.insert_textbox(Rect(608, 430, W - 52, 482), "All changes kept isolated in medras-app/; reference source_projects/ left untouched; secret scans verified zero committed keys outside .env.example placeholders.", fontname="helv", fontsize=9.1, color=INK, lineheight=1.35)
    add_footer(p)

    # ── SLIDE 13: COMPETITIVE LANDSCAPE ────────────────────────────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 13, "11 · Landscape Comparison", "Differentiation anchored in vernacular voice, local control & teach-back", "Factual positioning comparison avoiding unverified claims about third-party commercial capabilities.")

    headers = ["Product / Concept", "Primary Focus", "Vernacular Voice Loop", "Source Provenance", "Teach-Back + Local Deploy"]
    col_w = [148, 200, 178, 174, 188]
    rows = [
        ("MEDRAS AI\n(Prototype by Riven)", "Voice-first patient record clarity & safe action support", "Tamil (Bulbul v4), Tanglish, English, Hindi Beta", "Page scan + bounding anchor + Reader v2 table", "Spoken mismatch check + keyless Docker + .ics"),
        ("Prakrit AI", "Consumer health assistant & symptom Q&A", "Multilingual chat / conversational tools", "General conversational model responses", "No keyless single-user Split Vault + Teach-Back"),
        ("Rx Assist", "Prescription lookup & pill interaction tools", "Primarily English clinician/patient text", "Drug monograph databases", "Not focused on vernacular lab scan comparisons"),
        ("MayaMD / MayaRED", "Clinical triage & structured history intake", "Structured triage flows", "Algorithmic triage logic", "Triage-centric vs post-visit patient document Vault"),
        ("CareLoop", "Remote care coordination & clinic workflows", "Care team notifications & check-ins", "Clinic portal / EHR tasks", "Cloud SaaS portal vs self-hosted household privacy"),
    ]
    tx = 36
    ty = 104
    draw_panel(p, (tx, ty, W - 36, ty + 32), fill=INK, stroke=INK, radius=0.03)
    cx = tx
    for htxt, cw in zip(headers, col_w):
        p.insert_text((cx + 10, ty + 20), htxt, fontname="hebo", fontsize=9.0, color=YELLOW)
        cx += cw

    ry = ty + 36
    for idx, rdata in enumerate(rows):
        rh = 60 if idx == 0 else 54
        fill = BLUE_SOFT if idx == 0 else (WHITE if idx % 2 == 1 else IVORY)
        draw_panel(p, (tx, ry, W - 36, ry + rh), fill=fill, stroke=BORDER, radius=0.03)
        cx = tx
        for cidx, (val, cw) in enumerate(zip(rdata, col_w)):
            p.insert_textbox(
                Rect(cx + 10, ry + 8, cx + cw - 8, ry + rh - 6),
                pdf_safe(val),
                fontname="hebo" if (idx == 0 or cidx == 0) else "helv",
                fontsize=8.6,
                color=INK if (idx == 0 or cidx == 0) else SLATE,
                lineheight=1.28,
            )
            cx += cw
        ry += rh + 6

    draw_panel(p, (36, 448, W - 36, 492), fill=WHITE, stroke=BORDER, radius=0.04)
    p.insert_text((52, 474), "Honest Positioning Note:", fontname="hebo", fontsize=9.5, color=BLUE)
    p.insert_text((188, 474), "MEDRAS AI is currently an unvalidated functional hackathon prototype; peers above represent active or published market entrants.", fontname="helv", fontsize=9.2, color=SLATE)
    add_footer(p)

    # ── SLIDE 14: ADDRESSABLE MARKET (TAM/SAM/SOM HYPOTHESES) ──────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 14, "12 · Addressable Market (Hypotheses)", "Top-down chronic care prevalence paired with zero fake traction", "Explicit sizing assumptions anchored in ICMR-INDIAB-17 (2023) & WHO/MoHFW 75/25.")

    tiers = [
        ("TAM Hypothesis", "101M+ India Chronic Care Adults", "101M adults with diabetes & 315M with hypertension nationally (ICMR-INDIAB-17, Lancet D&E 2023) needing longitudinal record clarity.", BLUE_SOFT, BLUE),
        ("SAM Hypothesis", "~15M-25M Smartphone Bilingual Households", "Estimated chronic patients & family caregivers in Tamil Nadu + South/Urban India receiving digital diagnostic PDFs and outpatient summaries.", MINT, TEAL),
        ("SOM Hypothesis", "100 Patients -> 5,000 Paid Households (Yr 1 Target)", "Unvalidated early goal: 100-patient 3-clinic pilot following IRB/ethical validation, scaling only after extraction accuracy & listening tests pass.", YELLOW_SOFT, INK),
    ]
    for i, (t1, t2, t3, tf, tc) in enumerate(tiers):
        y0 = 104 + i * 96
        draw_panel(p, (36, y0, 620, y0 + 84), fill=tf, stroke=BORDER, radius=0.05)
        p.insert_text((54, y0 + 26), t1, fontname="cobo", fontsize=9.0, color=tc)
        p.insert_text((170, y0 + 26), t2, fontname="hebo", fontsize=12.5, color=INK)
        p.insert_textbox(Rect(54, y0 + 36, 602, y0 + 78), t3, fontname="helv", fontsize=9.1, color=SLATE, lineheight=1.32)

    card_with_bullets(p, (636, 104, W - 36, 380), "Traction Reality Disclosure", [
        "0 commercial customers today",
        "0 signed hospital/clinic LOIs or partners",
        "0 live clinical trials completed",
        "All user workflows tested strictly on synthetic PDFs and simulated profiles",
        "Willingness-to-pay tiers remain untested hypotheses",
    ], fill=WHITE, badge="NO EXAGGERATED TRACTION", badge_fill=LILAC, badge_fg=INK, title_size=11.5, body_size=9.2)

    draw_panel(p, (636, 392, W - 36, 492), fill=INK, stroke=INK, radius=0.05)
    p.insert_text((654, 418), "Why Tamil Nadu First?", fontname="hebo", fontsize=11.5, color=YELLOW)
    p.insert_textbox(Rect(654, 428, W - 52, 482), "High diagnostic lab utilization, strong smartphone penetration among caregivers, and underserved Tamil/Tanglish lab explanation workflows.", fontname="helv", fontsize=9.0, color=IVORY, lineheight=1.35)
    add_footer(p)

    # ── SLIDE 15: LAUNCH PLAN & SUSTAINABILITY MODEL ───────────────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 15, "13 · Roadmap & Business Model Hypotheses", "Validation-first rollout before any clinical or commercial launch", "Pricing tiers represent unvalidated sustainability hypotheses conditioned on accuracy remediation.")

    phases = [
        ("Days 1-30 · Discovery", "Expand independent table validation, conduct 20+ structured caregiver & nurse comprehension interviews.", BLUE_SOFT),
        ("Days 31-90 · Controlled Pilot", "Seek formal clinical advisor oversight for a synthetic + consented 100-patient usability trial across 3 community clinics.", MINT),
        ("Months 4-12 · Interop", "Prepare ABDM / ABHA & FHIR DiagnosticReport bundle import once consent & security audits clear external review.", LILAC),
    ]
    for i, (pt, pd, pf) in enumerate(phases):
        x0 = 36 + i * 300
        card_with_bullets(p, (x0, 104, x0 + 286, 254), pt, [pd], fill=pf, title_size=11.5, body_size=9.4)

    tiers15 = [
        ("Free Local", "INR 0 / mo", "Self-hosted keyless core, single profile, browser TTS + .ics calendar.", WHITE),
        ("Family Care", "INR 99 / mo", "Optional hypothesis: Managed cloud Sarvam Tamil neural voice + multi-report tracking.", YELLOW_SOFT),
        ("Multi-Profile+", "INR 249 / mo", "Optional hypothesis: Up to 4 family profiles, long-term trend alerts & shared caregiver access.", BLUE_SOFT),
        ("Clinic Desk", "INR 1,999+ / mo", "Optional hypothesis: Printed regional discharge explainers & post-visit Teach-Back links.", MINT),
    ]
    for i, (tn, tp, td, tf) in enumerate(tiers15):
        x0 = 36 + i * 224
        draw_panel(p, (x0, 274, x0 + 212, 434), fill=tf, stroke=BORDER, radius=0.05)
        p.insert_text((x0 + 14, 298), tn, fontname="hebo", fontsize=11.5, color=INK)
        p.insert_text((x0 + 14, 326), tp, fontname="hebo", fontsize=17, color=BLUE)
        p.insert_text((x0 + 14, 342), "UNVALIDATED HYPOTHESIS", fontname="cobo", fontsize=7.0, color=MUTED)
        p.insert_textbox(Rect(x0 + 14, 354, x0 + 198, 424), td, fontname="helv", fontsize=8.8, color=SLATE, lineheight=1.32)

    draw_panel(p, (36, 446, W - 36, 492), fill=WHITE, stroke=BORDER, radius=0.04)
    p.insert_text((52, 472), "Note: Pricing figures exclude taxes/GST and have zero tested unit economics or customer willingness-to-pay data today.", fontname="helv", fontsize=9.2, color=INK)
    add_footer(p)

    # ── SLIDE 16: DEPENDENCIES, COSTS & RISKS ──────────────────────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 16, "14 · Infrastructure, Costs & Risk Mitigation", "Transparent runtime economics ($0 local core) and engineering risk log", "Optional paid speech APIs never block local deployment or privacy.")

    cost_items = [
        "Local Document Parsing & BM25 Retrieval: $0 / call (PDFium + pdfplumber + Tesseract eng+tam + medras_intelligence SDK)",
        "Care Calendar Export (.ics) & Web Speech Fallback: $0 / call",
        "Optional Sarvam AI Bulbul v4 Flash (configured): estimated ~₹20 / 10,000 chars (~₹0.06 per 29-char clip, pre-GST; verify current tariff)",
        "Optional Sarvam AI Saaras v4 STT (configured): estimated ~₹0.49 / min",
        "Optional Google Calendar OAuth: free consumer API quota (credentials omitted by default)",
    ]
    card_with_bullets(p, (36, 102, 500, 316), "Cost & Dependency Profile", cost_items, fill=WHITE, badge="UNIT ECONOMICS TRANSPARENCY", title_size=11.5, body_size=9.1)

    card_with_bullets(p, (36, 330, 500, 492), "Voice Failure Resilience", [
        "Missing keys -> automatic honest key_not_set notification + browser voice option",
        "Timeout/network error -> text answer + source citations remain readable immediately",
        "Voice Studio lets caregiver inspect exact active provider at any time",
    ], fill=BLUE_SOFT, title_size=11, body_size=9.1)

    risks = [
        ("Table Extraction Errors", "Scans can obscure decimal points and units.", "Mark unresolved cells and link users to their source page."),
        ("OCR Noise on Photos", "Skewed/dim camera photos drop units or decimal points.", "Page quality flags + confidence badges + explicit abstention if unreadable."),
        ("Public Release Licenses", "Review each redistributed component.", "Record licenses, attribution and excluded assets."),
        ("Human Mic Unverified", "Headless probes cannot prove real background noise resilience.", "Conduct real Tamil speaker mic trials before pilot."),
    ]
    ry0 = 102
    for rt, rs, rm in risks:
        draw_panel(p, (518, ry0, W - 36, ry0 + 89), fill=WHITE, stroke=BORDER, radius=0.05)
        p.insert_text((534, ry0 + 22), rt, fontname="hebo", fontsize=10.5, color=CORAL)
        p.insert_textbox(Rect(534, ry0 + 28, W - 50, ry0 + 50), f"Risk: {rs}", fontname="helv", fontsize=8.6, color=INK, lineheight=1.25)
        p.insert_textbox(Rect(534, ry0 + 52, W - 50, ry0 + 84), f"Mitigation: {rm}", fontname="helv", fontsize=8.6, color=TEAL, lineheight=1.25)
        ry0 += 99
    add_footer(p)

    # ── SLIDE 17: VERIFIED TEST RESULTS & CORPUS BASELINE ──────────────────────
    p = doc.new_page(width=W, height=H)
    add_header(p, 17, "15 · Verified Verification & Limitations", "Measured release verification (29 November 2026)", "Read the synthetic test results alongside the remaining review gates.")

    card_with_bullets(p, (36, 102, 578, 286), "Automated Engineering Suites (Verified)", [
        "Frontend UI (Redesigned): tsc --noEmit PASS · npm run lint PASS (0 errors, 0 warnings) · 44/44 Vitest (9 files) · npm run build PASS",
        "Live Browser E2E + browser.mjs: 0 console/page errors · 0px horizontal overflow (1440 / 768 / 390 / 360) · Upload -> Split Viewer -> Blood Urea QA -> Teach-Back -> .ics verified",
        "Python suites: 105 checks passed across backend, SDK, Vision and fixture tests. The separate independent tests passed 19/19.",
    ], fill=MINT, badge="VERIFIED PASSING SUITES", badge_fill=WHITE, badge_fg=TEAL, title_size=11.5, body_size=8.8)

    card_with_bullets(p, (36, 298, 578, 492), "Honest Failures, Skips & Untested Areas", [
        "Release Assurance: 29 passed, 0 failed, 1 blocked in the runner, 2 skipped, 3 not tested. Date-specific lab queries and their exact citations matched 28/28.",
        "Integrated Vision via FastAPI: 23/24 complete fields across four synthetic layouts, zero incorrect measured values and zero reference-range substitutions.",
        "MEDRAS Vision uses the local spatial reader and supervised column-role model in keyless Docker.",
    ], fill=PEACH, badge="CORPUS & ASSURANCE REALITY", badge_fill=WHITE, badge_fg=CORAL, title_size=11.5, body_size=8.6)

    fit_image(p, SHOTS_DIR / "10_mobile_voice_desk.png", (592, 102, 742, 492), pad=5, bg=WHITE, caption="390px Mobile App")
    fit_image(p, pick_crop("assurance_top.png", "13_assurance_dashboard.png"), (754, 102, W - 36, 286), pad=5, bg=WHITE, caption="Developer Assurance Telemetry")
    card_with_bullets(p, (754, 298, W - 36, 492), "Release Readiness Gate", [
        "One scanned field withheld for review",
        "Oversized upload returned HTTP 413",
        "Human microphone and Tamil listening tests remain pending",
    ], fill=WHITE, title_size=10.5, body_size=8.6)
    add_footer(p, "Sources: live Vitest/Playwright runs + docs/TEST_REPORT.md + assurance/reports/")

    # ── SLIDE 18: VISION & SUBMISSION STATUS ───────────────────────────────────
    p = doc.new_page(width=W, height=H)
    p.draw_rect(Rect(0, 0, W, H), color=INK, fill=INK, width=0)
    draw_panel(p, (28, 28, W - 28, H - 28), fill=INK, stroke=BLUE, stroke_w=1.2, radius=0.03)

    draw_pill(p, 56, 56, 210, 24, "MEDRAS AI · BY RIVEN · VISION", fill=YELLOW, fg=INK, size=8.2)
    p.insert_text((56, 128), "Healthcare comprehension", fontname="hebo", fontsize=30, color=IVORY)
    p.insert_text((56, 166), "in the language you speak.", fontname="tiit", fontsize=32, color=YELLOW)
    p.insert_textbox(
        Rect(56, 186, 540, 260),
        "Every chronic patient deserves medical clarity without guessing dosages, struggling through unfamiliar units, or surrendering household privacy to opaque cloud bots.",
        fontname="helv",
        fontsize=10.5,
        color=BLUE_SOFT,
        lineheight=1.45,
    )

    draw_panel(p, (56, 270, 544, 444), fill=hex_rgb("#18202B"), stroke=TEAL, stroke_w=0.9, radius=0.05)
    p.insert_text((74, 296), "CURRENT SUBMISSION PACKAGE STATUS (29 NOV 2026)", fontname="cobo", fontsize=8.8, color=MINT)
    put_bullets(p, 74, 312, 454, 120, [
        "READY LOCALLY: Redesigned Frontend + Keyless Docker Compose + Split Viewer + Sarvam Voice",
        "READY LOCALLY: This 18-slide PDF Pitch Deck + 70-second product walkthrough (MEDRAS_AI_Demo.mp4)",
        "SUBMISSION: Public GitHub repository, unlisted YouTube walkthrough and final portal review.",
    ], fontsize=9.2, color=IVORY)

    fit_image(p, DELIV_DIR / "thumbnail.png", (570, 62, W - 56, 392), pad=6, bg=IVORY, caption="Launch Demo Visual · Scaler × Wispr Flow Build for Bharat")
    p.insert_text((570, 422), "Startup Command:", fontname="cobo", fontsize=9, color=YELLOW)
    p.insert_text((570, 440), "cd medras-app && docker compose up", fontname="cobo", fontsize=11.5, color=MINT)

    p.insert_text((56, H - 46), "MEDRAS AI · Synthetic Healthcare Access Prototype · Riven · Tamil Nadu", fontname="helv", fontsize=8.5, color=MUTED)
    p.insert_text((W - 220, H - 46), "Your Health. Your Language. Your Voice.", fontname="tiit", fontsize=10, color=YELLOW)

    doc.save()
    print(f"Generated {OUT_PDF} ({OUT_PDF.stat().st_size:,} bytes, 18 slides)")


if __name__ == "__main__":
    build()
