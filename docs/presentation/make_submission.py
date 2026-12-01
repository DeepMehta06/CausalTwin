import copy
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from lxml import etree

D = "C:/Users/Deep/OneDrive/Desktop/SNH/causaltwin/docs/presentation/"
SRC, OUT = D + "CausalTwin-Verified-Final.pptx", D + "CausalTwin-Verified-Submission.pptx"
BG, PANEL, PANEL2, LINE = "0B0D0C", "131715", "1A201D", "2A332E"
GREEN, GREEN_D, TXT, MUTED, AMBER, GREY = "8FC9A5", "2F5A44", "EDEFEA", "9AA59F", "E0B050", "7C8A83"
SANS, MONO = "Segoe UI", "Consolas"
PROJECT_ID_PLACEHOLDER = "[ENTER PROJECT ID]"

def C(h): return RGBColor.from_string(h)

prs = Presentation(SRC)
S = list(prs.slides)

def box(s, x, y, w, h, fill=PANEL, line=LINE, lw=0.75, r=0.06, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE: sh.adjustments[0] = min(0.5, r / max(min(w, h), 0.01))
    if fill is None: sh.fill.background()
    else: sh.fill.solid(); sh.fill.fore_color.rgb = C(fill)
    if line is None: sh.line.fill.background()
    else: sh.line.color.rgb = C(line); sh.line.width = Pt(lw)
    sh.shadow.inherit = False
    return sh

def text(s, x, y, w, h, content, size=10, color=TXT, bold=False, font=SANS, align="l", anchor="t", spacing=None, shape=None, margin=0.0):
    tb = shape if shape is not None else s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(margin); tf.margin_top = tf.margin_bottom = Inches(margin * 0.6)
    tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[anchor]
    paras = content if isinstance(content, list) else [content]
    first = True
    for p_ in paras:
        p = tf.paragraphs[0] if first else tf.add_paragraph(); first = False
        p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[align]
        if spacing: p.space_after = Pt(spacing)
        for r_ in (p_ if isinstance(p_, list) else [p_]):
            if isinstance(r_, str): r_ = {"t": r_}
            run = p.add_run(); run.text = r_["t"]; f = run.font
            f.size = Pt(r_.get("size", size)); f.bold = r_.get("bold", bold); f.name = r_.get("font", font); f.color.rgb = C(r_.get("color", color))
    return tb

def label(s, x, y, w, t, color=GREEN, size=9):
    return text(s, x, y, w, 0.22, t.upper(), size=size, color=color, bold=True)

def arrow(s, x1, y1, x2, y2, color=GREEN, w=1.0):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = C(color); c.line.width = Pt(w)
    e = etree.SubElement(c.line._get_or_add_ln(), qn("a:tailEnd")); e.set("type", "triangle"); e.set("w", "med"); e.set("len", "med")

def find(s, startswith):
    return [sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip().startswith(startswith)]

def set_first_run(sh, t):
    runs = sh.text_frame.paragraphs[0].runs
    runs[0].text = t
    for r in runs[1:]: r.text = ""

def retext(sh, t):
    set_first_run(sh, t)

def delete(sh): sh._element.getparent().remove(sh._element)

def inch(v): return int(Inches(v))

def append_notes(s, t):
    tf = s.notes_slide.notes_text_frame
    tf.text = tf.text + "\n\n" + t

# page counters n / 5 -> n / 6
for i, s in enumerate(S[1:], start=2):
    for sh in find(s, f"{i} / 5"): retext(sh, f"{i} / 6")

# ---------- Slide 1 ----------
s = S[0]
text(s, 0.6, 0.4, 5, 0.22, "01 / BASIC INFORMATION", size=8.5, color=GREY, bold=True, font=MONO)
for t in ("Deep Mehta", "github.com/DeepMehta06"):
    for sh in find(s, t): delete(sh)
rows = [
    [("FULL NAME", "Deep Mehta", TXT), ("TRACK", "AI", TXT)],
    [("PROJECT ID", PROJECT_ID_PLACEHOLDER, AMBER), ("CHALLENGE", "SNH-AI-01", TXT)],
    [("TITLE", "CausalTwin-Verified", TXT), ("COLLEGE", "SPIT Mumbai", TXT)],
]
for ri, row in enumerate(rows):
    for ci, (k, v, c) in enumerate(row):
        text(s, 0.6 + ci * 2.75, 6.62 + ri * 0.215, 2.7, 0.2,
             [[{"t": k + "  ", "size": 7.5, "color": GREY, "bold": True}, {"t": v, "size": 10, "color": c, "bold": True if k != "COLLEGE" else False}]])
text(s, 0.6, 7.27, 5.4, 0.2, "github.com/DeepMehta06/CausalTwin", size=9, color=GREEN, font=MONO)
append_notes(s, "Official SNH'26 format, section 01 Basic information: full name Deep Mehta; track AI; project title CausalTwin-Verified; challenge SNH-AI-01. The assigned Project ID is not available in the repository or research files: replace the amber placeholder on this slide with the ID from the submission portal. Do not confuse it with the challenge ID SNH-AI-01.")

# ---------- Slide 2 ----------
s = S[1]
retext(find(s, "THE PROBLEM · SOLUTION")[0], "02 / PROBLEM & CONTEXT")
heads = ["Prediction is not", "Correlation can point", "Recommendations are never"]
for i, h in enumerate(heads):
    sh = find(s, h)[0]; sh.top = inch(1.45 + i * 0.62)
bars = [sh for sh in s.shapes if sh.shape_type == 1 and abs(sh.left - inch(0.5)) < 5000 and abs(sh.width - inch(0.05)) < 5000]
for i, b in enumerate(sorted(bars, key=lambda b: b.top)):
    b.top = inch(1.47 + i * 0.62); b.height = inch(0.52)
text(s, 0.5, 3.32, 3.5, 1.0, [
    [{"t": "Users  ", "bold": True, "color": GREEN}, {"t": "plant operators, reliability engineers, predictive-maintenance and process-control teams."}],
    [{"t": "Why it matters  ", "bold": True, "color": GREEN}, {"t": "wrong fixes waste maintenance effort, add downtime and unneeded changes; CausalTwin tests targeted fixes before they are applied."}],
    [{"t": "Mapped challenge  ", "bold": True, "color": GREEN}, {"t": "SNH-AI-01 CausalTwin, AI Track."}],
], size=8.5, color=MUTED, spacing=2)
append_notes(s, "Official format, section 02 Problem & context. Problem statement: the left column and the two diagrams. Target users / stakeholders: industrial plant operators, reliability engineers, predictive-maintenance teams, process-control engineers. Business / operational relevance: incorrect corrective actions waste maintenance resources, increase downtime and introduce unnecessary operational changes; CausalTwin aims to help operators identify and test targeted corrective actions before applying them (a motivation, not a measured real-world result). Mapped hackathon challenge: SNH-AI-01, CausalTwin: AI That Discovers Why a System Is Failing (AI track).")

# ---------- Slide 3 ----------
s = S[2]
retext(find(s, "SYSTEM ARCHITECTURE")[0], "03 / SOLUTION OVERVIEW")
box(s, 7.15, 0.2, 4.95, 0.8, fill=PANEL, line=GREEN_D)
label(s, 7.27, 0.24, 4, "Built during SNH'26", size=8)
c1 = ["Simulator: 18 variables, 3 regimes", "PCMCI+ discovery + structural causal model", "Constrained optimizer + verification engine"]
c2 = ["FastAPI backend + Next.js dashboard", "Reproducible evaluation harness", "Dockerized application (Compose)"]
for ci, col in enumerate((c1, c2)):
    text(s, 7.27 + ci * 2.4, 0.46, 2.4, 0.55, [[{"t": "▸ ", "color": GREEN}, {"t": t}] for t in col], size=8, color=TXT, spacing=0)
append_notes(s, "Official format, section 03 Solution overview: architecture / workflow diagram (left two thirds); key technologies (layer headings: Next.js 16, React Flow, Recharts, FastAPI, Tigramite PCMCI+, scikit-learn, SHAP, SQLite, Docker Compose); what was built during the hackathon (the 'Built during SNH'26' box, all items implemented and covered by the 49-test suite and the shipped evaluation). The feasibility spike in spike/ was run before the build and is reported only as a labelled spike study.")

# ---------- Slide 4 ----------
s = S[3]
retext(find(s, "WORKING PRODUCT")[0], "04 / TRACK-SPECIFIC GUIDANCE — AI")
for t in ("PCMCI+ graph with edge", "do() what-if with", "Matched replay vs 4"):
    for sh in find(s, t):
        for x in [sh]: pass
chip_shapes = [sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip() in ("PCMCI+ graph with edge stability", "do() what-if with downstream effects", "Matched replay vs 4 baselines")]
for sh in chip_shapes: delete(sh)
ab = box(s, 0.5, 5.68, 7.0, 0.42, fill="101412", line=GREEN_D, r=0.06)
text(s, 0, 0, 0, 0, [[{"t": "AI APPROACH  ", "bold": True, "color": GREEN, "size": 8}, {"t": "Causal AI · time-series causal discovery · structural causal modelling · probabilistic ML · constrained intervention optimization. No GenAI, RAG or LLM agents.", "size": 8.5, "color": TXT}]], anchor="m", shape=ab, margin=0.1)
new = {
    "87% failure risk": "Calibrated GBM + SHAP: 87% failure risk, observational drivers, 400-future forecast.",
    "26 discovered edges": "PCMCI+ lagged edges (26 found). Confidence diagnostics flag uncertain structure.",
    "Cheapest change": "Intervention optimizer: lowest-cost feasible fix, coolant_flow 71→75, feed_rate 37→35.",
    "Drag the 5 levers": "SCM do(): swaps one mechanism and simulates downstream effects of the 5 levers.",
    "Matched replay vs correlation": "Verification engine: matched replay vs correlation, SHAP, random and oracle.",
}
for k, v in new.items():
    sh = find(s, k)[0]; retext(sh, v)
append_notes(s, "Official format, section 04 Track-specific guidance (AI). AI approach: causal AI / time-series causal discovery / structural causal modelling / probabilistic ML / constrained optimization. The format lists GenAI, RAG, agents, vision, NLP, speech and multimodal only as examples: CausalTwin uses none of them and makes no LLM calls. AI-powered components: (1) PCMCI+ (Tigramite) discovers lagged causal relationships from multivariate observations; (2) the SCM estimates interventional effects and simulates downstream consequences; (3) calibrated gradient-boosted classifier + SHAP estimates failure probability and explains observational feature importance (associations, not effects); (4) the intervention optimizer searches for the lowest-cost feasible corrective action; (5) confidence diagnostics flag potential hidden confounding and uncertain causal structure; (6) the verification engine tests proposed interventions against simulator outcomes.")

# ---------- Slide 5 ----------
s = S[4]
retext(find(s, "RESULTS · IMPACT")[0], "05 / IMPACT & DEMO SUMMARY")
for sh in list(s.shapes):
    if sh.top >= inch(5.25): delete(sh)
for sh in s.shapes:
    if inch(2.2) <= sh.top <= inch(2.8):
        if sh.has_chart: sh.height = inch(2.1)
        elif sh.height >= inch(2.9): sh.height = inch(2.68)
by, bh = 5.0, 2.0
def pbox(x, w, title, fill=PANEL, line=LINE, tcolor=GREEN):
    box(s, x, by, w, bh, fill=fill, line=line); label(s, x + 0.1, by + 0.06, w - 0.2, title, color=tcolor, size=8.5)
def bullets(x, w, items, mark="▸ ", mcolor=GREEN, size=8.5, sp=2):
    text(s, x + 0.1, by + 0.3, w - 0.2, bh - 0.35, [[{"t": mark, "color": mcolor, "bold": True}, {"t": t}] for t in items], size=size, spacing=sp)
pbox(0.5, 3.0, "Methodology")
bullets(0.5, 3.0, ["3 operating regimes; 1 held out (degraded_cooling)", "Fit on nominal + high_load logs only", "Matched simulator noise for every plan", "Fresh-noise evaluation: 100 independent draws", "Ground truth isolated from production code (AST test)", "Wilson 95% CIs, exact McNemar tests, seed 11"])
pbox(3.6, 3.3, "Limitations, stated plainly", fill="15110E", line="4A3A1C", tcolor=AMBER)
bullets(3.6, 3.3, ["Synthetic plant, not validated on real plants", "No matched-run edge over SHAP (31.0% vs 26.0%, p=0.17)", "Weaker on held-out regime: 13.6% matched success", "93 of 200 episodes: no feasible fix at the target", "Hidden-confounding detection is imperfect (15% at 500 obs.)"], mark="! ", mcolor=AMBER, sp=3)
pbox(7.0, 3.0, "Expected impact (hypothesis)", line=GREEN_D)
bullets(7.0, 3.0, ["More targeted corrective actions", "Less reliance on misleading correlations", "Potentially fewer unnecessary interventions and less downtime", "More transparent, better-calibrated recommendations"], sp=2)
text(s, 7.1, by + 1.42, 2.8, 0.55, [[{"t": "Measured on the synthetic benchmark only: ", "bold": True, "color": TXT}, {"t": "13.2-pt mean risk reduction, graph F1 0.965."}]], size=8, color=MUTED)
pbox(10.1, 2.73, "Key differentiators", line=GREEN_D)
bullets(10.1, 2.73, ["Causal reasoning, not correlation-only prediction", "Cost-aware minimal intervention search", "Closed-loop simulator verification", "Explicit uncertainty and identifiability warnings", "Reproducible evaluation vs 4 baselines"], sp=2)
fy = 7.08
label(s, 0.5, fy + 0.01, 1.7, "Demo flow · what to notice", size=7)
steps = ["Failure risk", "Causal graph", "Minimal intervention", "What-if simulation", "Matched-run verification", "Baseline comparison"]
widths = [0.92, 0.98, 1.28, 1.22, 1.5, 1.28]
x = 2.15
for i, (t, w) in enumerate(zip(steps, widths)):
    b = box(s, x, fy, w, 0.3, fill="101412", line=GREEN_D, r=0.15)
    text(s, 0, 0, 0, 0, t, size=8, color=GREEN, align="c", anchor="m", shape=b)
    x += w
    if i < len(steps) - 1:
        arrow(s, x + 0.01, fy + 0.15, x + 0.11, fy + 0.15, GREEN, 1.0); x += 0.12
cb = box(s, 10.1, fy, 2.73, 0.3, fill="0B0D0C", line=GREEN_D, r=0.05)
text(s, 0, 0, 0, 0, "$ docker compose up --build", size=9, color=GREEN, font=MONO, anchor="m", shape=cb, margin=0.08)
text(s, 10.2, by + 1.72, 2.55, 0.2, "github.com/DeepMehta06/CausalTwin", size=7.5, color=GREEN, font=MONO)
append_notes(s, "Official format, section 05 Impact & demo summary. Expected impact is a hypothesis about real deployments (more targeted fixes, less reliance on misleading correlations, possibly fewer unnecessary interventions and less downtime, more transparent recommendations); nothing in it has been measured on a real plant. The measured results are the synthetic-benchmark numbers in the charts. Key differentiators: causal reasoning, cost-aware minimal intervention, closed-loop simulator verification, explicit uncertainty warnings, reproducible multi-baseline evaluation. Demo flow for the jury: failure risk -> causal graph -> minimal intervention -> what-if simulation -> matched-run verification -> baseline comparison. Run: docker compose up --build, then http://localhost:3000. Repo: https://github.com/DeepMehta06/CausalTwin")

# ---------- Slide 6: AI Track checklist ----------
s = prs.slides.add_slide(prs.slide_layouts[6])
s.background.fill.solid(); s.background.fill.fore_color.rgb = C(BG)
label(s, 0.5, 0.28, 8, "AI track checklist")
text(s, 0.5, 0.5, 11.6, 0.55, "Models, data, compute and latency: stated as measured, or marked N/A.", size=24, bold=True)
text(s, 12.2, 0.3, 0.7, 0.25, "6 / 6", size=9, color=GREY, font=MONO, align="r")
ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0.5), Inches(1.05), Inches(12.83), Inches(1.05)); ln.line.color.rgb = C(LINE); ln.line.width = Pt(0.75)
items = [
    ("Models used", "PCMCI+ causal discovery · structural causal model (own code, linear or quadratic mechanisms) · calibrated gradient-boosted classifier (150 trees, depth 3) with SHAP · minimal-intervention optimizer. No LLM or foundation model."),
    ("Model / provider", "Open-source libraries run locally: Tigramite, scikit-learn, SHAP, NumPy, SciPy. No hosted AI provider, no API key."),
    ("Dataset(s)", "No external dataset. Synthetic plant simulator (18 variables, 3 regimes): 6,000 training observations (3,000 nominal + 3,000 high_load), 200 failing evaluation episodes, held-out degraded_cooling regime."),
    ("Fine-tuning", "N/A. No pretrained model is used; every model is fitted from scratch on simulator logs."),
    ("Training time", "PCMCI+ discovery: 3.0 s (18 variables, 6,000 observations). Loading the demo system end to end takes about a minute (README). SCM and classifier fit times were not timed separately."),
    ("Token usage (2–3 scenarios)", "N/A. 0 tokens in every scenario (nominal, high_load, degraded_cooling): no language model is called at any point."),
    ("End-to-end latency", "Recommendation: 2.0 s per episode (~2,500 simulated settings, 1 CPU thread); 5.2 s in the live demo with bootstrap uncertainty. Oracle search 0.7 s. Full 200-episode evaluation: 566 s."),
    ("GPU + VRAM / memory", "No GPU: CPU only, one thread (BLAS and Numba pinned), laptop-class machine. Memory footprint was not profiled."),
    ("Embedding / vector DB", "N/A. None used. State is stored in SQLite plus joblib artifacts."),
    ("RAG / agent / multimodal pipeline", "N/A. No RAG, agents or multimodal input. Pipeline: observe, discover, model, optimize, warn, verify, on multivariate time series."),
]
cw, chh = 6.1, 1.0
for i, (k, v) in enumerate(items):
    col, row = i % 2, i // 2
    x, y = 0.5 + col * 6.23, 1.2 + row * 1.1
    box(s, x, y, cw, chh, fill=PANEL, line=LINE)
    box(s, x, y, 0.05, chh, fill=(AMBER if v.startswith("N/A") else GREEN), line=None, shape=MSO_SHAPE.RECTANGLE)
    label(s, x + 0.2, y + 0.07, 5.7, k, color=(AMBER if v.startswith("N/A") else GREEN), size=8.5)
    text(s, x + 0.2, y + 0.32, cw - 0.35, 0.66, v, size=9.5, color=TXT)
text(s, 0.5, 6.78, 12.3, 0.4, "Sources: backend/seed/evaluation_seed.json runtime block, docs/evaluation.md, docs/algorithms.md. N/A means the item does not apply to a causal-AI system without generative or retrieval components; nothing here is estimated.", size=8.5, color=MUTED)
s.notes_slide.notes_text_frame.text = ("Official AI-track checklist from https://snh.hiringspectov.com/submission/format/ : models used; model/provider; datasets; fine-tuning; training time; token usage for 2-3 scenarios; end-to-end latency; GPU + VRAM/memory; embedding / vector DB; RAG / agent / multimodal pipeline details.\n"
    "Sources for numbers: discovery_s 2.98 s, causaltwin_mean_s 1.99 s per episode, oracle_mean_s 0.73 s, total_s 566 s (evaluation_seed.json runtime). The 5.2 s live-demo recommendation (2,499 settings, bootstrap uncertainty on) is from the app's Recommendation view. Classifier: GradientBoostingClassifier(n_estimators=150, max_depth=3, learning_rate=0.08, subsample=0.8) with isotonic calibration; chronological split 3,582 / 1,194 / 1,194 (train / calibration / test). Not measured: classifier and SCM fit time on their own, and memory/VRAM.")

prs.save(OUT)
print("saved", OUT)
