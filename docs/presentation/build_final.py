import json, copy
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.oxml.ns import qn
from lxml import etree

ROOT = "C:/Users/Deep/OneDrive/Desktop/SNH/causaltwin/"
A = ROOT + "docs/presentation/assets/"
OUT = ROOT + "docs/presentation/CausalTwin-Verified-Final.pptx"
seed = json.load(open(ROOT + "backend/seed/evaluation_seed.json"))
RES = seed["results"]

def C(h): return RGBColor.from_string(h)
BG, PANEL, PANEL2, LINE = "0B0D0C", "131715", "1A201D", "2A332E"
GREEN, GREEN_D, TXT, MUTED = "8FC9A5", "2F5A44", "EDEFEA", "9AA59F"
AMBER, RED, BLUE, GREY = "E0B050", "E5604F", "7BA7D0", "7C8A83"
SANS, MONO, MATH = "Segoe UI", "Consolas", "Cambria Math"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
blank = prs.slide_layouts[6]

def new_slide():
    s = prs.slides.add_slide(blank)
    s.background.fill.solid(); s.background.fill.fore_color.rgb = C(BG)
    return s

def box(s, x, y, w, h, fill=PANEL, line=LINE, lw=0.75, shape=MSO_SHAPE.ROUNDED_RECTANGLE, r=0.06, dash=False):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE: sh.adjustments[0] = min(0.5, r / max(min(w, h), 0.01))
    if fill is None: sh.fill.background()
    else: sh.fill.solid(); sh.fill.fore_color.rgb = C(fill)
    if line is None: sh.line.fill.background()
    else:
        sh.line.color.rgb = C(line); sh.line.width = Pt(lw)
        if dash: sh.line.dash_style = 4
    sh.shadow.inherit = False
    sh.text_frame.text = ""
    return sh

def text(s, x, y, w, h, content, size=11, color=TXT, bold=False, font=SANS, align="l", anchor="t", spacing=None, shape=None, margin=0.0):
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
        runs = p_ if isinstance(p_, list) else [p_]
        for r_ in runs:
            if isinstance(r_, str): r_ = {"t": r_}
            run = p.add_run(); run.text = r_["t"]
            f = run.font; f.size = Pt(r_.get("size", size)); f.bold = r_.get("bold", bold)
            f.name = r_.get("font", font); f.color.rgb = C(r_.get("color", color)); f.italic = r_.get("italic", False)
    return tb

def label(s, x, y, w, t, color=GREEN, size=9):
    return text(s, x, y, w, 0.22, t.upper(), size=size, color=color, bold=True, font=SANS)

def arrow(s, x1, y1, x2, y2, color=GREEN, w=1.25, dash=False, head=True, both=False):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = C(color); c.line.width = Pt(w)
    if dash: c.line.dash_style = 4
    ln = c.line._get_or_add_ln()
    if head:
        e = etree.SubElement(ln, qn("a:tailEnd")); e.set("type", "triangle"); e.set("w", "med"); e.set("len", "med")
    if both:
        e = etree.SubElement(ln, qn("a:headEnd")); e.set("type", "triangle"); e.set("w", "med"); e.set("len", "med")
    return c

def elbow(s, pts, color=GREEN, w=1.25, dash=False):
    for i in range(len(pts) - 1):
        arrow(s, *pts[i], *pts[i + 1], color=color, w=w, dash=dash, head=(i == len(pts) - 2))

def pic(s, path, x, y, w=None, h=None, border=LINE):
    p = s.shapes.add_picture(path, Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)
    if border: p.line.color.rgb = C(border); p.line.width = Pt(0.75)
    return p

def badge(s, x, y, n, color=GREEN, d=0.3, fg=BG, size=11):
    o = box(s, x, y, d, d, fill=color, line=BG, lw=1.5, shape=MSO_SHAPE.OVAL)
    text(s, 0, 0, 0, 0, str(n), size=size, color=fg, bold=True, align="c", anchor="m", shape=o)
    return o

def node(s, x, y, w, h, name, sub=None, fill=PANEL2, line=GREEN, mono=True, size=9, color=TXT, lw=1.0, dash=False):
    b = box(s, x, y, w, h, fill=fill, line=line, lw=lw, r=0.05, dash=dash)
    paras = [[{"t": name, "bold": True, "font": MONO if mono else SANS, "size": size, "color": color}]]
    if sub: paras.append([{"t": sub, "size": size - 1.5, "color": MUTED}])
    text(s, 0, 0, 0, 0, paras, align="c", anchor="m", shape=b, margin=0.03)
    return b

def header(s, kicker, title, n):
    label(s, 0.5, 0.28, 8, kicker)
    text(s, 0.5, 0.5, 11.6, 0.55, title, size=24, bold=True, color=TXT)
    text(s, 12.2, 0.3, 0.7, 0.25, f"{n} / 5", size=9, color=GREY, font=MONO, align="r")
    ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0.5), Inches(1.05), Inches(12.83), Inches(1.05))
    ln.line.color.rgb = C(LINE); ln.line.width = Pt(0.75)

def notes(s, t): s.notes_slide.notes_text_frame.text = t

# =================== SLIDE 1 ===================
s = new_slide()
s.shapes.add_picture(A + "bg_cover.jpg", 0, 0, prs.slide_width, prs.slide_height)
label(s, 0.6, 0.7, 6, "SNH'26  ·  AI TRACK  ·  SNH-AI-01")
text(s, 0.6, 1.25, 5.9, 1.9, [[{"t": "CausalTwin", "size": 48, "bold": True}], [{"t": "-Verified", "size": 48, "bold": True, "color": GREEN}]], spacing=0)
text(s, 0.6, 3.05, 5.7, 0.9, [[{"t": "Find why it is failing.", "size": 24, "color": TXT}], [{"t": "Prove the fix.", "size": 24, "color": GREEN, "bold": True}]], spacing=0)
text(s, 0.6, 4.05, 5.2, 1.0, "A causal digital twin that discovers minimal corrective interventions and verifies them through ground-truth simulation.", size=13, color=MUTED)
stats = [("0.965", "graph recovery F1"), ("13.2 pts", "mean risk reduction"), ("200", "failure episodes")]
for i, (v, l) in enumerate(stats):
    x = 0.6 + i * 1.75
    box(s, x, 5.25, 1.62, 0.85, fill="101412", line=LINE)
    text(s, x + 0.1, 5.3, 1.5, 0.42, v, size=18, bold=True, color=GREEN, font=MONO)
    text(s, x + 0.1, 5.72, 1.5, 0.3, l, size=9, color=MUTED)
ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0.6), Inches(6.55), Inches(5.9), Inches(6.55)); ln.line.color.rgb = C(LINE)
text(s, 0.6, 6.65, 5.4, 0.3, [[{"t": "Deep Mehta", "bold": True, "size": 11}, {"t": "   ·   SPIT Mumbai", "size": 11, "color": MUTED}]])
text(s, 0.6, 6.95, 5.4, 0.3, "github.com/DeepMehta06/CausalTwin", size=10, color=GREEN, font=MONO)

# monitor
mx, my, mw = 6.45, 0.95, 6.5
sw = mw - 0.36; sh_ = sw / 1.6
bez_h = sh_ + 0.36
box(s, mx + 0.1, my + 0.1, mw, bez_h, fill="050606", line=None, r=0.2)
box(s, mx, my, mw, bez_h, fill="1B1F1D", line="3A443F", lw=1.5, r=0.18)
box(s, mx + 0.1, my + 0.1, mw - 0.2, bez_h - 0.2, fill="0A0C0B", line=None, r=0.1)
pic(s, A + "p_risk.jpg", mx + 0.18, my + 0.18, w=sw, border=None)
disp_bottom = my + 0.18 + sh_
box(s, mx + 0.1, my + bez_h - 0.2, mw - 0.2, 0.1, fill="1B1F1D", line=None, r=0.02)
text(s, mx + mw / 2 - 0.5, my + bez_h - 0.22, 1, 0.12, "", size=5)
neck_y = my + bez_h
box(s, mx + mw / 2 - 0.45, neck_y, 0.9, 0.55, fill="22282A", line="3A443F", r=0.02, shape=MSO_SHAPE.RECTANGLE)
box(s, mx + mw / 2 - 1.3, neck_y + 0.55, 2.6, 0.1, fill="2C3335", line="3A443F", r=0.05)
text(s, mx, neck_y + 0.78, mw, 0.3, "Live capture of the running application: failure-risk view with SHAP drivers and no-action forecast", size=9, color=GREY, align="c")
chips = [("PCMCI+ lagged graph", 0.0), ("do() interventions", 1.65), ("Matched-run verification", 3.3)]
for t_, dx in chips:
    b = box(s, mx + 0.1 + dx, 6.85, 1.55 if dx < 3 else 1.9, 0.3, fill="101412", line=GREEN_D, r=0.15)
    text(s, 0, 0, 0, 0, t_, size=9, color=GREEN, align="c", anchor="m", shape=b)
notes(s, """CausalTwin-Verified - SNH'26 AI track, SNH-AI-01.
One-line pitch: failure predictors say that something will fail; CausalTwin says which operator-settable variable to change, by how much, and then replays that change in a simulator whose causal structure the model never saw.
The monitor shows the real application (Next.js dashboard on a live FastAPI backend), captured with Playwright at 2x device pixel ratio on the shipped demo state (nominal regime, 6,000 observations, 26 discovered cross-variable edges). The 87% risk shown is the classifier's estimate for the curated demo scenario; the causal model's own simulation gives 70% from the same state.
Headline numbers (200 seeded failure episodes, seed 11, target risk 25%): graph recovery F1 0.965 (precision 93.2%, recall 100%, SHD 3), mean risk reduction 13.2 points equal to the oracle's. All measured on a synthetic plant written by the same author as the estimators - the limitations are on slide 5.
Run it: docker compose up --build, then open http://localhost:3000.""")

# =================== SLIDE 2 ===================
s = new_slide()
header(s, "The problem · solution · innovation", "Beyond prediction: from failure probability to verified corrective action.", 2)

# problem column
label(s, 0.5, 1.2, 3.5, "The problem")
probs = [("Prediction is not prescription.", "A failure-probability model says that a plant will fail, not what an operator should change."),
         ("Correlation can point at the wrong lever.", "The most failure-correlated control may track a common cause, or carry the wrong sign."),
         ("Recommendations are never verified.", "Conventional advice is not replayed against ground truth before anyone acts on it.")]
for i, (h, b) in enumerate(probs):
    y = 1.5 + i * 0.93
    box(s, 0.5, y, 0.05, 0.8, fill=AMBER, line=None, shape=MSO_SHAPE.RECTANGLE)
    text(s, 0.68, y - 0.02, 3.3, 0.85, [[{"t": h, "bold": True, "size": 11.5}], [{"t": b, "size": 9.5, "color": MUTED}]], spacing=1)
# stat
b = box(s, 0.5, 4.35, 3.5, 0.62, fill="1A1210", line="5A2E27")
text(s, 0.6, 4.37, 1.3, 0.58, "200 / 200", size=17, bold=True, color=RED, font=MONO, anchor="m")
text(s, 1.95, 4.37, 2.0, 0.58, "episodes: correlation baseline chose the decoy; avoided failure in 0", size=8.5, color=MUTED, anchor="m")

# diagram A: decoy
def diag(x, title, sub):
    box(s, x, 1.2, 4.3, 3.77, fill=PANEL, line=LINE)
    label(s, x + 0.15, 1.28, 4, title, color=GREEN)
    text(s, x + 0.15, 1.5, 4.0, 0.3, sub, size=9, color=MUTED)

diag(4.2, "Why correlation fails  ·  Confounded decoy", "A lever that tracks a hidden driver, not the failure")
x0 = 4.2
node(s, x0 + 1.45, 1.95, 1.4, 0.5, "ambient_temp", "common cause", line=AMBER)
node(s, x0 + 0.15, 3.05, 1.4, 0.5, "exhaust_damper", "decoy lever", line=BLUE)
node(s, x0 + 2.75, 3.05, 1.4, 0.5, "machine_temp", "mediator")
node(s, x0 + 1.45, 4.1, 1.4, 0.5, "failure_index", "fails if > 32", line=RED)
arrow(s, x0 + 1.7, 2.45, x0 + 0.85, 3.05, AMBER); text(s, x0 + 0.1, 2.35, 1.3, 0.3, "gain 1.0, lag 1", size=8, color=AMBER)
arrow(s, x0 + 2.6, 2.45, x0 + 3.2, 3.05, AMBER)
arrow(s, x0 + 3.2, 3.55, x0 + 2.6, 4.1)
arrow(s, x0 + 2.15, 2.45, x0 + 2.15, 4.1, AMBER); text(s, x0 + 2.22, 2.65, 0.9, 0.3, "direct, lag 2", size=8, color=AMBER)
arrow(s, x0 + 0.85, 3.55, x0 + 1.7, 4.1, BLUE, dash=True)
text(s, x0 + 0.2, 3.9, 1.3, 0.5, "r = 0.44 to 0.55", size=8.5, color=BLUE, bold=True)
x_ = box(s, x0 + 1.2, 3.68, 0.3, 0.3, fill=BG, line=RED, shape=MSO_SHAPE.OVAL)
text(s, 0, 0, 0, 0, "×", size=12, color=RED, bold=True, align="c", anchor="m", shape=x_)
text(s, x0 + 0.15, 4.65, 4.0, 0.3, "Association: strongest actuatable correlate.  do(damper): no effect.", size=8.5, color=TXT, bold=False)

diag(8.65, "Why correlation fails  ·  Coolant feedback", "A controller flips the sign of the observed association")
x1 = 8.65
node(s, x1 + 0.15, 2.4, 1.4, 0.5, "machine_temp", "mediator")
node(s, x1 + 2.75, 2.4, 1.4, 0.5, "coolant_flow", "lever + controller", line=GREEN)
node(s, x1 + 0.15, 3.65, 1.4, 0.5, "bearing_wear", "slow state")
node(s, x1 + 2.75, 3.65, 1.4, 0.5, "failure_index", "fails if > 32", line=RED)
arrow(s, x1 + 1.55, 2.5, x1 + 2.75, 2.5, AMBER); text(s, x1 + 1.5, 2.12, 1.3, 0.3, "feedback  +  lag 1", size=8, color=AMBER, align="c")
arrow(s, x1 + 2.75, 2.8, x1 + 1.55, 2.8, GREEN); text(s, x1 + 1.55, 2.84, 1.3, 0.3, "cooling  −", size=8, color=GREEN, align="c")
arrow(s, x1 + 0.85, 2.9, x1 + 0.85, 3.65)
arrow(s, x1 + 1.55, 3.9, x1 + 2.75, 3.9)
text(s, x1 + 3.52, 3.15, 0.7, 0.3, "corr > 0", size=8.5, color=RED, bold=True)
arrow(s, x1 + 3.3, 2.9, x1 + 3.3, 3.65, RED, dash=True)
text(s, x1 + 0.15, 4.35, 4.0, 0.55, "Hot machines get more coolant, so coolant correlates positively with failure. Its causal effect is protective.", size=8.5, color=TXT)

# workflow
label(s, 0.5, 5.12, 6, "Our solution: a closed-loop workflow")
steps = [("Observe", "Logs + public schema; no ground truth"), ("Discover", "PCMCI+ lagged causal graph"), ("Model", "SCM with do() and rollouts"),
         ("Optimize", "Cheapest change meeting a risk target"), ("Warn", "Hidden-confounding diagnostics"), ("Verify", "Matched replay vs baselines and oracle")]
sw_ = 2.0
for i, (h, d_) in enumerate(steps):
    x = 0.5 + i * 2.07
    sh = s.shapes.add_shape(MSO_SHAPE.CHEVRON if i else MSO_SHAPE.PENTAGON, Inches(x), Inches(5.38), Inches(sw_), Inches(0.42))
    sh.fill.solid(); sh.fill.fore_color.rgb = C(GREEN if i == 5 else GREEN_D); sh.line.fill.background(); sh.shadow.inherit = False
    text(s, 0, 0, 0, 0, f"{i+1}  {h}", size=11, bold=True, color=(BG if i == 5 else TXT), align="c", anchor="m", shape=sh)
    text(s, x + 0.15, 5.84, sw_ - 0.2, 0.45, d_, size=9, color=MUTED)

# innovation banner
box(s, 0.5, 6.35, 12.33, 0.95, fill=PANEL, line=GREEN_D)
s.shapes.add_picture(A + "ill_wide.jpg", Inches(0.55), Inches(6.4), Inches(3.4), Inches(0.85))
label(s, 4.15, 6.42, 4, "Key innovation")
text(s, 4.15, 6.65, 8.55, 0.62, "One closed loop that integrates causal discovery, a structural causal model, constrained minimal-intervention optimization and simulator verification. Every recommendation is replayed with identical noise against the plant's true mechanisms, and compared with correlation, SHAP, random and oracle plans.", size=10, color=TXT)
notes(s, """Problem framing. A classifier reaches AUROC 0.84 on random states but is purely observational: it cannot answer 'what if we change X'.
Two traps built into the simulator (backend/causaltwin/simulator/_truth.py, documented in docs/simulator.md):
1) Confounded decoy: exhaust_damper auto-tracks ambient_temp(t-1) with gain 1.0 and has NO causal effect on anything. ambient_temp does affect failure_index (directly at lag 2 and through machine_temp). The damper is the top-correlated actuatable variable with failure in every tested seed (r = 0.44 to 0.55).
2) Coolant feedback: machine_temp(t-1) -> coolant_flow(t) (hot machines get more coolant), while coolant_flow -> machine_temp is negative. Coolant therefore correlates positively with failure even though its causal effect is protective.
Measured evidence: the correlation baseline picked exhaust_damper in all 200 evaluation episodes and avoided the failure in 0 of 200 (95% Wilson CI 0 to 1.9%). Source: docs/evaluation.md and backend/seed/evaluation_seed.json.
Workflow modules: data.py -> discovery.py (PCMCI+, tau_max 3) -> scm.py -> risk.py / optimizer.py -> confidence.py -> verification.py. The cover illustration on this slide is an original schematic, not a photograph.""")

exec(open(ROOT + "docs/presentation/build_part2.py",encoding="utf-8").read())
prs.save(OUT)
print("saved", OUT)
