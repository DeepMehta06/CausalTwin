"""Builds docs/presentation/CausalTwin-Verified.pptx from backend/seed/evaluation_seed.json (editable native shapes and charts)."""
import json
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
R = json.loads((ROOT / "backend" / "seed" / "evaluation_seed.json").read_text())
O, G = R["results"]["overall"], R["graph"]

BG, CARD = RGBColor(0x0D, 0x11, 0x0F), RGBColor(0x13, 0x19, 0x14)
FG, MUTED = RGBColor(0xE3, 0xE9, 0xE4), RGBColor(0x8E, 0x9C, 0x92)
SAGE, AMBER, CORAL, BLUE = RGBColor(0x93, 0xC3, 0xA0), RGBColor(0xE0, 0xB2, 0x52), RGBColor(0xE8, 0x71, 0x5F), RGBColor(0x7A, 0xA6, 0xC9)
FONT = "Calibri"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
blank = prs.slide_layouts[6]


def slide():
    s = prs.slides.add_slide(blank)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = BG
    return s


def text(s, x, y, w, h, content, size=16, color=FG, bold=False, align=PP_ALIGN.LEFT):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    lines = content if isinstance(content, list) else [content]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        r = p.add_run()
        r.text = line
        r.font.size, r.font.bold, r.font.name = Pt(size), bold, FONT
        r.font.color.rgb = color
        p.space_after = Pt(6)
    return tb


def title(s, t, sub=None):
    text(s, 0.7, 0.45, 12, 0.9, t, 32, FG, True)
    if sub:
        text(s, 0.7, 1.25, 11.5, 0.6, sub, 16, MUTED)


def box(s, x, y, w, h, heading, body, accent=SAGE):
    sh = s.shapes.add_shape(1, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = CARD
    sh.line.color.rgb = RGBColor(0x26, 0x31, 0x2A)
    sh.shadow.inherit = False
    text(s, x + 0.2, y + 0.12, w - 0.4, 0.5, heading, 16, accent, True)
    text(s, x + 0.2, y + 0.62, w - 0.4, h - 0.7, body, 13, FG)


def notes(s, t):
    s.notes_slide.notes_text_frame.text = t


pct = lambda v, d=1: f"{v * 100:.{d}f}%"

s = slide()
text(s, 0.9, 2.3, 11.5, 1.6, "Find why it is failing. Prove the fix.", 48, FG, True)
text(s, 0.9, 4.0, 11, 1.0, "CausalTwin-Verified: a causal digital twin that finds the smallest fix and verifies it in a simulator with hidden ground truth", 20, MUTED)
text(s, 0.9, 6.4, 11, 0.5, "SNH'26 AI track, SNH-AI-01", 14, MUTED)
notes(s, "Opening: the one-sentence pitch. Predicting failure is not enough; the operator needs to know what to change and whether it will work.")

s = slide()
title(s, "Correlation points at the wrong lever", "Two ways acting on correlated sensors goes wrong in this plant")
box(s, 0.7, 2.0, 5.9, 2.2, "A decoy that tracks a common cause", ["The exhaust damper follows ambient temperature, so it correlates with failure (r = 0.44 to 0.55).", "Changing it does nothing to the machine."], CORAL)
box(s, 6.8, 2.0, 5.9, 2.2, "A feedback loop flips the sign", ["Hot machines get more coolant, so coolant correlates positively with failure.", "Its causal effect is protective."], AMBER)
box(s, 0.7, 4.5, 12, 1.8, "What a correlation-driven operator does", [f"Picks the most correlated lever. In all 200 evaluation episodes that was the decoy, and it avoided the failure in {pct(O['correlation']['success_rate'], 0)} of them."], CORAL)
notes(s, "Both traps are built into the simulator on purpose and are described in docs/simulator.md. The decoy is an actuatable control channel so that an operator can actually act on it.")

s = slide()
title(s, "The loop", "Discover, estimate, search, warn, verify")
steps = [("Discover", "PCMCI+ lagged causal graph from logs"), ("Model", "Structural causal model with do()"), ("Search", "Cheapest change that meets the risk target"), ("Warn", "Hidden-confounding check, stability"), ("Verify", "Replay in a simulator the model never saw")]
for i, (h, b) in enumerate(steps):
    box(s, 0.5 + i * 2.5, 2.2, 2.3, 2.6, f"{i + 1}. {h}", b, SAGE if i != 3 else AMBER)
text(s, 0.7, 5.4, 12, 1, "Cost = sum of each change as a share of its operating range, weighted by effort, plus 0.02 per changed variable. Candidates are re-simulated with fresh noise before one is accepted.", 14, MUTED)
notes(s, "The sequence here is a true pipeline, which is why the steps are numbered.")

s = slide()
title(s, "Architecture and trust boundary")
box(s, 0.7, 1.9, 4.1, 3.6, "Production modules", ["discovery, SCM, risk model,", "optimizer, confidence, baselines", "", "Never import the simulator or the true graph. Enforced by an AST test."], SAGE)
box(s, 4.95, 1.9, 3.7, 3.6, "Simulator", ["18 variables, 3 regimes", "Equations and true graph private to _truth.py", "Public interface: generate, rollout"], BLUE)
box(s, 8.8, 1.9, 3.8, 3.6, "Evaluation", ["Graph metrics, oracle estimator,", "episode harness, statistics", "", "The only place ground truth is read."], AMBER)
text(s, 0.7, 5.8, 12, 1, "FastAPI service with SQLite persistence and a job runner; Next.js dashboard with React Flow and Recharts; Docker Compose.", 14, MUTED)

s = slide()
title(s, "Result: risk reduction over 100 fresh noise draws", f"{R['config']['n_episodes']} failure episodes, three regimes, target risk {pct(R['config']['target_risk'], 0)}")
cd = CategoryChartData()
names = [("causaltwin", "CausalTwin"), ("correlation", "Correlation"), ("shap", "SHAP"), ("random", "Random"), ("oracle", "Oracle")]
cd.categories = [n for _, n in names]
cd.add_series("Mean risk reduction (points)", [round(O[k]["mean_risk_reduction"] * 100, 1) for k, _ in names])
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.7), Inches(1.9), Inches(7.4), Inches(4.8), cd)
ch = gf.chart
ch.has_legend = False
ch.plots[0].has_data_labels = True
ch.plots[0].data_labels.font.size = Pt(12)
ch.plots[0].data_labels.font.color.rgb = FG
ch.plots[0].series[0].format.fill.solid()
ch.plots[0].series[0].format.fill.fore_color.rgb = SAGE
for ax in (ch.category_axis, ch.value_axis):
    ax.tick_labels.font.size = Pt(12)
    ax.tick_labels.font.color.rgb = MUTED
ch.value_axis.major_gridlines.format.line.color.rgb = RGBColor(0x26, 0x31, 0x2A)
box(s, 8.4, 1.9, 4.4, 4.8, "Reading it", [
    f"CausalTwin {O['causaltwin']['mean_risk_reduction'] * 100:.1f} pts equals the oracle's {O['oracle']['mean_risk_reduction'] * 100:.1f}.",
    f"SHAP {O['shap']['mean_risk_reduction'] * 100:.1f} pts: it points at genuine causal levers here.",
    "Correlation and random: about zero.",
    "Matched-run success: CausalTwin 26%, SHAP 31% (p = 0.17), correlation 0%."], SAGE)
notes(s, "Source: backend/seed/evaluation_seed.json, produced by backend/scripts/run_evaluation.py. Do not claim CausalTwin beats SHAP on matched-run success; it does not.")

s = slide()
title(s, "Result: where it works and where it does not")
rows = [("Regime", "n", "CausalTwin", "Correlation", "SHAP", "Random", "Oracle")]
for reg in ("nominal", "high_load", "degraded_cooling"):
    b = R["results"]["by_regime"][reg]
    rows.append((reg + (" (held out)" if reg == "degraded_cooling" else ""), str(b["n"])) + tuple(pct(b[k]["success_rate"]) for k, _ in names))
tbl = s.shapes.add_table(len(rows), 7, Inches(0.7), Inches(1.7), Inches(12), Inches(2.4)).table
for i, row in enumerate(rows):
    for j, v in enumerate(row):
        c = tbl.cell(i, j)
        c.text = v
        c.fill.solid()
        c.fill.fore_color.rgb = CARD if i else RGBColor(0x1B, 0x24, 0x1E)
        for p in c.text_frame.paragraphs:
            for r in p.runs:
                r.font.size, r.font.name, r.font.color.rgb, r.font.bold = Pt(14), FONT, FG, i == 0
text(s, 0.7, 4.4, 12, 2.4, [
    "Failure avoided in the matched run (the episode's own noise stream).",
    f"Graph recovery vs hidden truth: precision {pct(G['precision'])}, recall {pct(G['recall'], 0)}, F1 {G['f1']:.3f}, SHD {G['shd']}; decoy not linked.",
    f"No feasible fix at the target for CausalTwin in {O['causaltwin_infeasible']} of {O['n']} episodes.",
    "Held-out regime: CausalTwin 13.6% vs random 21.2%. The model was fitted without degraded cooling.",
], 15, FG)

s = slide()
title(s, "Honest findings")
box(s, 0.7, 1.8, 3.9, 4.3, "Holds up", ["Recovers the lagged graph (F1 0.965).", "Avoids both traps that defeat correlation.", "Matches the oracle's risk reduction.", "Calibrated risk estimates (AUROC 0.84, ECE 0.05)."], SAGE)
box(s, 4.75, 1.8, 3.9, 4.3, "Does not hold up", ["No advantage over SHAP on matched success.", "Weaker on the held-out regime.", "Almost half of failures have no feasible fix.", "Hidden confounders defeat discovery; the check only catches them with long histories."], CORAL)
box(s, 8.8, 1.8, 3.9, 4.3, "Why you can trust the numbers", ["Ground truth isolated by an automated test.", "Held-out regime and matched baselines.", "Wilson intervals and exact paired tests.", "Everything reproducible from a seed."], BLUE)

s = slide()
title(s, "Limits", "Stated up front")
text(s, 0.7, 1.9, 12, 4.8, [
    "Synthetic plant written by the same author as the estimators: results show the method works on systems with these properties, not on real plants.",
    "Discovered edges are hypotheses that assume no unobserved common causes.",
    "Hidden-confounding check (spike study, different system): detects 15% / 25% / 70% / 100% at 500 / 1,000 / 2,000 / 5,000 observations. A quiet warning is not proof of safety.",
    "Same-step effects excluded by assumption; horizon fixed at 15 steps; at most two variables changed.",
    "The demonstration scenario is selected by search; the Evaluation view shows unselected results.",
], 17, FG)

s = slide()
title(s, "Next steps")
text(s, 0.7, 1.9, 12, 4.8, [
    "Real plant data and engineer-set actuation costs.",
    "Operators who react to failure signals: the setting where causal reasoning should separate from SHAP.",
    "Propagate graph uncertainty into recommendations; more held-out regimes.",
    "Stronger identification checks for weak and nonlinear confounding.",
    "",
    "docker compose up --build   then   http://localhost:3000",
], 18, FG)

out = ROOT / "docs" / "presentation" / "CausalTwin-Verified.pptx"
prs.save(out)
print("wrote", out)
