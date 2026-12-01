# =================== SLIDE 3 ===================
s = new_slide()
header(s, "System architecture · technical methodology", "An end-to-end causal intelligence engine.", 3)

def band(y, h, title, color=LINE, fill="101412", dash=False, tcolor=MUTED):
    box(s, 0.4, y, 8.35, h, fill=fill, line=color, lw=1.0, r=0.07, dash=dash)
    text(s, 0.52, y + 0.03, 6, 0.2, title.upper(), size=8, bold=True, color=tcolor)

# Presentation
band(1.2, 0.75, "Presentation layer · Next.js 16 · TypeScript · Tailwind v4 · shadcn/ui")
for i, (n_, sub) in enumerate([("Next.js dashboard", "8 views: data to limits"),
                               ("React Flow", "causal graph, path highlighting, truth overlay"),
                               ("Recharts", "forecast bands, traces, calibration, success bars")]):
    node(s, 0.55 + i * 2.75, 1.44, 2.55, 0.45, n_, sub, mono=False, size=9.5)
arrow(s, 4.57, 1.95, 4.57, 2.25, GREEN, both=True)
text(s, 4.68, 1.99, 3.5, 0.22, "JSON over HTTP · CORS-restricted", size=8, color=MUTED)

# Application
band(2.25, 0.9, "Application layer · FastAPI · Pydantic · Uvicorn")
app_nodes = [("FastAPI api/main.py", "typed requests, validation, errors"),
             ("REST endpoints", "/datasets /discovery /graph /risk /whatif /recommend /verify /evaluation"),
             ("Job runner", "single worker; long jobs return id; client polls"),
             ("Experiment mgmt", "service.py Workspace; store.py; seeded runs")]
for i, (n_, sub) in enumerate(app_nodes):
    node(s, 0.55 + i * 2.05, 2.5, 1.9, 0.57, n_, sub, mono=False, size=9)
arrow(s, 5.62, 3.15, 5.62, 3.45, GREEN)
text(s, 5.72, 3.19, 3.0, 0.22, "fit twin · what-if · recommend", size=8, color=MUTED)

# Causal intelligence (production)
band(3.45, 1.4, "Causal intelligence layer · production modules · no ground-truth access", color=GREEN_D, fill="0F1511", dash=True, tcolor=GREEN)
ci = [("Data ingestion", "data.py · CSV, regimes, schema"),
      ("PCMCI+ discovery", "discovery.py · Tigramite, τ≤3"),
      ("Structural causal model", "scm.py · do(), CF, bootstrap"),
      ("Intervention optimizer", "optimizer.py · min-cost, ≤2 vars"),
      ("Failure-risk estimation", "risk.py · calibrated GBM + SHAP"),
      ("Confidence diagnostics", "confidence.py · 5 statuses")]
for i, (n_, sub) in enumerate(ci):
    node(s, 0.55 + i * 1.36, 3.72, 1.25, 0.82, n_, sub, mono=False, size=9, line=GREEN)
for i in range(3):
    arrow(s, 0.55 + i * 1.36 + 1.25, 4.13, 0.55 + (i + 1) * 1.36, 4.13, GREEN, w=1.5)

# Boundary
bl = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0.3), Inches(5.02), Inches(8.85), Inches(5.02))
bl.line.color.rgb = C(RED); bl.line.width = Pt(2.25); bl.line.dash_style = 4
pill = box(s, 3.0, 4.9, 3.6, 0.24, fill="1A0F0D", line=RED, lw=1, r=0.12)
text(s, 0, 0, 0, 0, "GROUND-TRUTH ISOLATION BOUNDARY · AST-tested", size=8, bold=True, color=RED, align="c", anchor="m", shape=pill)

# Verification & evaluation
band(5.15, 1.22, "Verification & evaluation layer · simulator (18 vars, 3 regimes) · evaluation may read truth")
vv = [("Simulator interface", "engine.py · generate, rollout", BLUE, MONO), ("Matched rollouts", "verification.py · CRN, 100 draws", GREEN, MONO),
      ("Baselines", "observed data only; same cost", GREEN, MONO), ("Evaluation harness", "200 episodes · Wilson · McNemar", AMBER, MONO),
      ("Oracle", "same optimizer, true model", AMBER, MONO), ("_truth.py", "private equations + true graph", RED, MONO)]
for i, (n_, sub, c_, f_) in enumerate(vv):
    node(s, 0.55 + i * 1.36, 5.43, 1.25, 0.82, n_, sub, mono=False, size=9, line=c_, fill=("1A0F0D" if c_ == RED else PANEL2))
# flows
arrow(s, 1.17, 5.43, 1.17, 4.54, BLUE, w=1.5)
text(s, 1.24, 4.82, 1.2, 0.2, "logs + public schema", size=7.5, color=BLUE)
elbow(s, [(5.255, 4.54), (5.255, 4.78), (2.535, 4.78), (2.535, 5.43)], GREEN, 1.5)
text(s, 2.75, 4.58, 2.4, 0.2, "recommended plans", size=7.5, color=GREEN)
elbow(s, [(2.535, 6.25), (2.535, 6.31), (1.17, 6.31), (1.17, 6.25)], GREEN, 1.5)
text(s, 1.3, 6.37 - 0.0, 1.5, 0.0, "", size=6)
elbow(s, [(7.97, 6.25), (7.97, 6.31), (6.6, 6.31), (6.6, 6.25)], AMBER, 1.5)
elbow(s, [(6.6, 6.25), (6.6, 6.31), (5.24, 6.31), (5.24, 6.25)], AMBER, 1.5)
arrow(s, 7.9, 4.54, 7.9, 5.43, RED, w=1.5, dash=True)
xb = box(s, 7.75, 4.8, 0.3, 0.3, fill=BG, line=RED, lw=1.5, shape=MSO_SHAPE.OVAL)
text(s, 0, 0, 0, 0, "×", size=12, bold=True, color=RED, align="c", anchor="m", shape=xb)
text(s, 5.9, 4.58, 1.95, 0.2, "no import / no read", size=7.5, color=RED, align="r")

# Infrastructure
band(6.6, 0.65, "Infrastructure")
for i, (n_, sub) in enumerate([("Docker Compose", "backend py3.11 · frontend node22"), ("SQLite", "experiments, jobs, workspace"),
                               ("Experiment artifacts", "joblib twins + datasets"), ("Seed evaluation", "evaluation_seed.json")]):
    node(s, 0.55 + i * 2.05, 6.85, 1.9, 0.33, f"{n_}", None, mono=False, size=9)
elbow(s, [(8.6 - 0.0, 2.78), (8.82, 2.78), (8.82, 7.02), (8.6, 7.02)], GREY, 1.0, dash=True)

# right panel
panel = [
    ("PCMCI+ lagged causal discovery", "Conditional-independence graph over lags, tested with ParCorr; PC-stage pruning, then MCI test.",
     "X_{t−τ} → Y_t  iff  ¬( X_{t−τ} ⊥ Y_t | S ),  S ⊆ parents,  τ ≤ 3,  α = 0.01"),
    ("SCM do-intervention semantics", "Mechanism per variable, BIC-chosen linear or quadratic, residual-pool noise. do(·) swaps one mechanism for a constant over H = 15 steps.",
     "X_{j,t} = f_j(Pa_j) + ε_j ;  do(X_i = x) ⇒ f_i ≔ x ;  R(x) = P( max_t FI_t > 32 )"),
    ("Intervention optimization objective", "Actuatable variables only; ~2,500 screened settings, shrink-refinement, accepted only if fresh-noise risk (1,000 paths) ≤ τ.",
     "min Σ w_i|x_i−s_i|/(hi_i−lo_i) + 0.02·|{x_i≠s_i}|   s.t.  R(do(x)) ≤ τ,  ≤ 2 changes"),
    ("Hidden-confounding diagnostics", "Residual cross-correlation at lags 0–3 after fitting the graph (Bonferroni, 5%). Silence is never reported as safety.",
     "no_confounding · potential_hidden · insufficient_obs (<2,000) · uncertain_structure · not_identifiable"),
    ("Ground-truth isolation test", "test_isolation.py parses every production module and fails on imports of the simulator, evaluation or _truth, or on symbols TRUE_LINKS, DECOY, true_edge_set.",
     None),
]
py = 1.2
for i, (h, b, f) in enumerate(panel):
    hh = 1.17
    box(s, 8.98, py, 3.95, hh, fill=PANEL, line=LINE)
    badge(s, 9.06, py + 0.09, i + 1, size=9, d=0.24)
    text(s, 9.38, py + 0.07, 3.5, 0.25, h, size=10, bold=True, color=TXT)
    text(s, 9.08, py + 0.36, 3.75, 0.5, b, size=8.5, color=MUTED)
    if f:
        fb = box(s, 9.08, py + 0.83, 3.75, 0.28, fill="0B0D0C", line=None, r=0.03)
        text(s, 0, 0, 0, 0, f, size=7.5, color=GREEN, font=MATH, anchor="m", shape=fb, margin=0.05)
    py += hh + 0.045
notes(s, """Architecture reflects the implemented code (docs/architecture.md, backend/causaltwin/), not the original proposal.
Layers: Next.js 16 + React Flow (@xyflow/react) + Recharts talk JSON over HTTP to FastAPI (api/main.py). service.py holds a single-user Workspace (active dataset, fitted Twin, scenario) and a single-thread job pool; long operations (discovery, bootstrap, evaluation) return a job id and the client polls /api/jobs/{id}. Persistence: SQLite (experiments, jobs, key/value) plus joblib artifacts in /data (a Docker volume). On first start the API imports backend/seed/evaluation_seed.json as an experiment labelled as shipped.
Production modules (data, discovery, scm, risk, optimizer, confidence, baselines, twin) receive only observation logs plus the public schema (variable names, ranges, actuatable flags, failure definition). tests/test_isolation.py parses their source and fails on imports of the simulator, the evaluation package or _truth, and on references to symbols such as true_edge_set, TRUE_LINKS, DECOY. The service layer sits outside the boundary because it orchestrates both sides. verification.py uses only the simulator's public rollout interface; the oracle (evaluation/ground_truth.py) and harness are the only code that reads truth.
Discovery: Tigramite run_pcmciplus, tau_min 0, tau_max 3, pc_alpha 0.01, ParCorr; each regime is a separate segment (analysis_mode 'multiple'); edge stability from 6 reruns on 70% block subsamples. Same-step links are excluded from the SCM.
SCM: mechanism per variable regressed on discovered parents plus own lag 1; linear or linear+squared chosen by BIC with margin 2; empirical residual pool resampled jointly. do(X=x) replaces X's mechanism by a constant for the horizon. Bootstrap interval captures parameter and noise uncertainty, not graph uncertainty.
Optimizer: cost C(x)=sum_i w_i|x_i-s_i|/(hi_i-lo_i)+lambda*#changed with lambda 0.02; 41-point single grids and 15x15 pair grids (~2,500 candidates, 64 common-random-number paths); top candidates re-evaluated at 8 shrink factors (400 paths); first candidate whose fresh-noise risk (1,000 paths) is at or below target is returned. Same code with the true simulator as estimator gives the oracle.
Confidence: ported from the spike; ~900-1,000 residual tests, Bonferroni 5%.""")

# =================== SLIDE 4 ===================
s = new_slide()
header(s, "Working product · core functionality", "From system failure to actionable intervention.", 4)
PX, PY, PW = 0.5, 1.2, 7.0
PH = PW / 1.6
pic(s, A + "p_graph.jpg", PX, PY, w=PW)
# highlights on primary (scale = PW/2000)
k = PW / 2000
def hl(x, y, w, h, color=GREEN):
    box(s, PX + x * k, PY + y * k, w * k, h * k, fill=None, line=color, lw=1.75, r=0.04)
hl(675, 8, 215, 38, RED); badge(s, PX + 640 * k - 0.15, PY + 27 * k - 0.15, 1, color=RED, fg=TXT)
hl(1795, 12, 170, 30, AMBER); badge(s, PX + 1770 * k - 0.3, PY + 27 * k - 0.15, "!", color=AMBER)
hl(365, 263, 1140, 700, GREEN); badge(s, PX + 365 * k + 0.05, PY + 263 * k + 0.05, 2)
# right tiles
RX, RW = 7.8, 5.0
tiles = [("c_risk.jpg", RX, 1.2, RW, None, "1"), ("c_rec.jpg", RX, None, 2.38, None, "3"), ("c_whatif.jpg", RX + 2.47, None, 2.38, None, "4"),
         ("c_verify.jpg", RX, None, RW, None, "5"), ("c_conf.jpg", RX, None, RW, None, "!")]
y = 1.2
im = pic(s, A + "c_risk.jpg", RX, y, w=RW); badge(s, RX - 0.13, y - 0.13, 1, color=RED, fg=TXT, d=0.26, size=10); y += im.height / 914400 + 0.08
h2 = 1.32
p1 = pic(s, A + "c_rec.jpg", RX, y, w=2.45); p2 = pic(s, A + "c_whatif.jpg", RX + 2.55, y, w=2.45)
badge(s, RX - 0.13, y - 0.13, 3, d=0.26, size=10); badge(s, RX + 2.55 - 0.13, y - 0.13, 4, d=0.26, size=10)
y += max(p1.height, p2.height) / 914400 + 0.08
p3 = pic(s, A + "c_verify.jpg", RX, y, w=RW); badge(s, RX - 0.13, y - 0.13, 5, d=0.26, size=10); y += p3.height / 914400 + 0.08
p4 = pic(s, A + "c_conf.jpg", RX, y, w=RW); badge(s, RX - 0.13, y - 0.13, "!", color=AMBER, d=0.26, size=10)
right_end = y + p4.height / 914400

# workflow strip
sy = 6.2
label(s, 0.5, sy - 0.05, 6, "Workflow shown in the app")
for i_, t_ in enumerate(["PCMCI+ graph with edge stability", "do() what-if with downstream effects", "Matched replay vs 4 baselines"]):
    cb_ = box(s, 0.5 + i_ * 2.35, PY + PH + 0.12, 2.25, 0.32, fill="101412", line=GREEN_D, r=0.15)
    text(s, 0, 0, 0, 0, t_, size=8.5, color=GREEN, align="c", anchor="m", shape=cb_)
wf = [("1", RED, "Inspect health", "87% failure risk, SHAP drivers and a no-action forecast of 400 simulated futures."),
      ("2", GREEN, "Explore causes", "26 discovered edges; dashed = seen in <60% of reruns. Edges are hypotheses."),
      ("3", GREEN, "Find the smallest fix", "Cheapest change at ≤25% target: coolant_flow 71→75, feed_rate 37→35."),
      ("4", GREEN, "Simulate effects", "Drag the 5 levers; do() replaces the mechanism, downstream effects update."),
      ("5", GREEN, "Verify and compare", "Matched replay vs correlation, SHAP, random, oracle; failure rate over 100 draws.")]
for i, (n_, c_, h, d_) in enumerate(wf):
    x = 0.5 + i * 2.49
    box(s, x, sy + 0.2, 2.4, 0.9, fill=PANEL, line=LINE)
    badge(s, x + 0.08, sy + 0.28, n_, color=c_, fg=(TXT if c_ == RED else BG), d=0.26, size=10)
    text(s, x + 0.42, sy + 0.27, 1.95, 0.25, h, size=10, bold=True)
    text(s, x + 0.1, sy + 0.55, 2.22, 0.62, d_, size=8.5, color=MUTED)
text(s, 7.0, sy - 0.04, 5.85, 0.25, "Curated demo scenario selected by search so a fix exists; unselected results: slide 5.", size=8, color=AMBER, align="r")
notes(s, """All images are real captures of the running application (Playwright + Chromium, 1600x1000 viewport at 2x device pixel ratio) from the shipped demo state; none are mocked. The demo scenario is a nominal-regime episode (seed 4221) curated by search so that the baseline fails, classifier risk is 87% and CausalTwin's fix is verified; the app discloses this ('Curated by search... Candidates examined: 7'), and unselected results are in the Evaluation view (slide 5).
Numbers visible in the screenshots: 6,000 observations, 26 cross-variable edges discovered in 3.9 s, 2 of 26 edges appeared in fewer than 60% of bootstrap rediscoveries (status 'uncertain causal structure'). Risk: classifier 87%, causal-model simulation 70%. Recommendation: coolant_flow 71.0->75.0 L/min (+4.0, 5.7% of range) and feed_rate 37.0->35.0 kg/min (-2.0, 5.1% of range); risk 70% -> 25% (90% bootstrap interval 22% to 27%), cost 0.158, 2,499 settings simulated in 5.2 s.
Verification (matched noise, this one scenario): no action fails; CausalTwin and oracle avoid the failure (24% fresh-noise failure rate, +31 points); correlation chose exhaust_damper=63.0 (fails, 55%), SHAP chose valve_position=45.1 (fails, 48%), random chose exhaust_damper=63.0 (fails). One realisation is anecdotal; the 200-episode evaluation carries the weight.
The warning tile is the Limits and confidence view: the live hidden-confounding status plus the spike-study detection table.""")

# =================== SLIDE 5 ===================
s = new_slide()
header(s, "Results · impact · scientific validation", "Measured performance. Transparent limitations. Reproducible results.", 5)
ov = RES["overall"]; reg = RES["by_regime"]
g = seed["graph"]; cal = seed["calibration"]
f1 = g["f1"]; auroc = cal["classifier"]["auroc"] if "auroc" in cal["classifier"] else None
print("F1", f1, "AUROC", cal["classifier"])
metrics = [(f"{f1:.3f}", "Graph recovery F1", "precision 93.2% · recall 100% · SHD 3"),
           ("0.84", "Risk model AUROC", "classifier, 300 random states, ECE 0.046"),
           (f"{ov['causaltwin']['mean_risk_reduction']*100:.1f} pts", "Mean risk reduction", "over 100 fresh noise draws; = oracle"),
           ("200", "Failure episodes", "3 regimes · seed 11 · target risk 25%")]
for i, (v, l, sub) in enumerate(metrics):
    x = 0.5 + i * 3.1
    box(s, x, 1.2, 3.0, 0.88, fill=PANEL, line=LINE)
    box(s, x, 1.2, 0.05, 0.88, fill=GREEN, line=None, shape=MSO_SHAPE.RECTANGLE)
    text(s, x + 0.2, 1.22, 1.55, 0.6, v, size=22, bold=True, color=GREEN, font=MONO, anchor="m")
    text(s, x + 1.75, 1.27, 1.2, 0.5, l, size=9.5, bold=True, anchor="m")
    text(s, x + 0.2, 1.78, 2.8, 0.25, sub, size=8, color=MUTED)

def style_chart(ch, title, legend=False, size=9):
    ch.has_title = False
    ch.font.size = Pt(size); ch.font.color.rgb = C(MUTED); ch.font.name = SANS
    ch.has_legend = legend
    if legend:
        ch.legend.position = XL_LEGEND_POSITION.BOTTOM; ch.legend.include_in_layout = False
        ch.legend.font.size = Pt(8); ch.legend.font.color.rgb = C(MUTED)
    va = ch.value_axis; va.major_gridlines.format.line.color.rgb = C(LINE); va.format.line.fill.background()
    va.tick_labels.font.size = Pt(8); va.tick_labels.font.color.rgb = C(MUTED)
    ca = ch.category_axis; ca.format.line.color.rgb = C(LINE); ca.tick_labels.font.size = Pt(8.5); ca.tick_labels.font.color.rgb = C(MUTED)
    ca.has_major_gridlines = False

def panel_title(x, w, t, sub):
    box(s, x, 2.22, w, 2.95, fill=PANEL, line=LINE)
    text(s, x + 0.12, 2.26, w - 0.2, 0.25, t, size=10, bold=True)
    text(s, x + 0.12, 2.5, w - 0.2, 0.28, sub, size=8, color=MUTED)

METH = ["CausalTwin", "Correlation", "SHAP", "Random", "Oracle"]
MKEY = ["causaltwin", "correlation", "shap", "random", "oracle"]
MCOL = [GREEN, RED, BLUE, GREY, AMBER]

# chart 1
panel_title(0.5, 4.0, "Mean risk reduction by approach", "percentage points, 100 fresh noise draws / episode, n = 200")
cd = CategoryChartData(); cd.categories = METH
cd.add_series("Risk reduction (pts)", [round(ov[k]["mean_risk_reduction"] * 100, 1) for k in MKEY])
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.55), Inches(2.78), Inches(3.9), Inches(2.35), cd); ch = gf.chart
style_chart(ch, "")
pl = ch.plots[0]; pl.gap_width = 55; pl.vary_by_categories = False
pl.has_data_labels = True; dl = pl.data_labels; dl.font.size = Pt(9); dl.font.bold = True; dl.font.color.rgb = C(TXT); dl.number_format = '0.0'; dl.number_format_is_linked = False; dl.position = XL_LABEL_POSITION.OUTSIDE_END
for i, pt_ in enumerate(MCOL):
    p = pl.series[0].points[i]; p.format.fill.solid(); p.format.fill.fore_color.rgb = C(pt_)
ch.value_axis.maximum_scale = 16; ch.value_axis.minimum_scale = 0; ch.value_axis.major_unit = 4
ch.value_axis.has_title = False

# chart 2
panel_title(4.6, 4.6, "Matched-run success by operating regime", "% failures avoided on episode's own noise · degraded_cooling held out")
cd = CategoryChartData(); cd.categories = ["nominal (n=68)", "high_load (n=66)", "degraded_cooling\nheld out (n=66)"]
for m, k in zip(METH, MKEY):
    cd.add_series(m, [round(reg[r][k]["success_rate"] * 100, 1) for r in ("nominal", "high_load", "degraded_cooling")])
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(4.65), Inches(2.78), Inches(4.5), Inches(2.37), cd); ch = gf.chart
style_chart(ch, "", legend=True)
pl = ch.plots[0]; pl.gap_width = 60; pl.overlap = -5
for i, ser in enumerate(pl.series):
    ser.format.fill.solid(); ser.format.fill.fore_color.rgb = C(MCOL[i])
ch.value_axis.maximum_scale = 50; ch.value_axis.minimum_scale = 0; ch.value_axis.major_unit = 10
pl.series[0].data_labels.show_value = True
ds = pl.series[0].data_labels; ds.font.size = Pt(8); ds.font.color.rgb = C(GREEN); ds.font.bold = True; ds.number_format = '0.0'; ds.number_format_is_linked = False; ds.position = XL_LABEL_POSITION.OUTSIDE_END

# chart 3
panel_title(9.3, 3.55, "Hidden-confounder detection vs history", "SEPARATE synthetic spike experiment · 20 seeds · strong confounder")
cd = CategoryChartData(); cd.categories = ["500", "1,000", "2,000", "5,000"]
cd.add_series("Detected (%)", [15, 25, 70, 100])
gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(9.35), Inches(2.78), Inches(3.45), Inches(2.35), cd); ch = gf.chart
style_chart(ch, "")
ser = ch.plots[0].series[0]; ser.format.line.color.rgb = C(AMBER); ser.format.line.width = Pt(2.25); ser.smooth = False
ser.marker.style = 8; ser.marker.size = 8; ser.marker.format.fill.solid(); ser.marker.format.fill.fore_color.rgb = C(AMBER); ser.marker.format.line.color.rgb = C(BG)
ch.plots[0].has_data_labels = True; d3 = ch.plots[0].data_labels; d3.font.size = Pt(9); d3.font.bold = True; d3.font.color.rgb = C(TXT); d3.position = XL_LABEL_POSITION.ABOVE; d3.number_format = '0"%"'; d3.number_format_is_linked = False
ch.value_axis.maximum_scale = 115; ch.value_axis.minimum_scale = 0; ch.value_axis.major_unit = 25
ch.category_axis.has_title = True; ch.category_axis.axis_title.text_frame.text = "observations"
ch.category_axis.axis_title.text_frame.paragraphs[0].runs[0].font.size = Pt(8); ch.category_axis.axis_title.text_frame.paragraphs[0].runs[0].font.color.rgb = C(MUTED)

# bottom row
by = 5.3; bh = 1.95
box(s, 0.5, by, 4.0, bh, fill=PANEL, line=LINE)
label(s, 0.62, by + 0.06, 3.5, "Methodology")
meth = ["3 operating regimes; 1 held out (degraded_cooling)", "Fit on nominal + high_load logs only",
        "Matched simulator noise: same stream for every plan", "Fresh-noise evaluation: 100 independent draws",
        "Ground truth isolated from production code (AST test)", "Wilson 95% CIs, exact McNemar tests, fixed seed 11"]
text(s, 0.62, by + 0.3, 3.8, 1.6, [[{"t": "▸ ", "color": GREEN}, {"t": m}] for m in meth], size=10, spacing=3)

box(s, 4.6, by, 4.2, bh, fill="15110E", line="4A3A1C")
label(s, 4.72, by + 0.06, 3.8, "Limitations, stated plainly", color=AMBER)
lim = ["Synthetic plant, not validated on real plants", "No matched-run edge over SHAP (31.0% vs 26.0%, p=0.17)",
       "Weaker on held-out regime: 13.6% matched success", "93 of 200 episodes: no feasible fix at the target",
       "Hidden-confounding detection is imperfect (15% at 500 obs.)"]
text(s, 4.72, by + 0.3, 4.0, 1.6, [[{"t": "! ", "color": AMBER, "bold": True}, {"t": m}] for m in lim], size=10, spacing=4)

box(s, 8.9, by, 3.93, bh, fill=PANEL, line=GREEN_D)
label(s, 9.02, by + 0.06, 3.6, "Practical impact")
text(s, 9.02, by + 0.3, 3.7, 0.75, "Turns passive failure predictions into testable corrective recommendations: which lever, how far, and a verified replay.", size=9.5)
cb = box(s, 9.02, by + 1.12, 3.7, 0.3, fill="0B0D0C", line=GREEN_D, r=0.04)
text(s, 0, 0, 0, 0, "$ docker compose up --build", size=10, color=GREEN, font=MONO, anchor="m", shape=cb, margin=0.1)
text(s, 9.02, by + 1.5, 3.7, 0.25, "github.com/DeepMehta06/CausalTwin", size=9.5, color=GREEN, font=MONO)
text(s, 9.02, by + 1.72, 3.7, 0.22, "Open http://localhost:3000 · fully offline, CPU only", size=8, color=MUTED)
notes(s, """Source: backend/seed/evaluation_seed.json (seed 11, 200 failing episodes: 68 nominal, 66 high_load, 66 degraded_cooling held out; 566 s on one CPU thread) and docs/evaluation.md. All chart values are read from that file by the build script.
Chart 1 - mean risk reduction over 100 fresh noise draws: CausalTwin 13.2, Correlation 0.0, SHAP 9.2, Random 0.1, Oracle 13.2 points. Chart 2 - matched-run failure avoided (95% Wilson CIs in the file): nominal CausalTwin 33.8%, SHAP 44.1%, random 17.6%, oracle 13.2%; high_load 30.3 / 28.8 / 7.6 / 33.3; held-out degraded_cooling 13.6 / 19.7 / 21.2 / 16.7; correlation 0% everywhere. Overall: CausalTwin 26.0% (20-32), Correlation 0.0% (0-2), SHAP 31.0% (25-38), Random 15.5% (11-21), Oracle 21.0% (16-27). The oracle is NOT an upper bound on matched-run success: both it and CausalTwin stop at the cheapest setting predicted to reach the 25% target, and episodes are selected as adverse noise draws. Compare methods on risk reduction.
Chart 3 is a different experiment: the feasibility spike on a 15-variable linear-Gaussian system (spike/ directory), 20 seeds, strong confounder, residual-check detection 15/25/70/100% at 500/1,000/2,000/5,000 observations; no false alarms in 80 fully observed runs. It was not measured on the final plant, where only a unit test hiding ambient_temp exists.
Graph recovery vs hidden truth: 41 true / 44 found edges, precision 93.2%, recall 100%, F1 0.965, SHD 3 (two same-step links into failure_index and valve_position->pressure at lag 2); the decoy was not linked to failure. AUROC 0.844 / Brier 0.149 / ECE 0.046 for the classifier on 300 random states (held-out regime AUROC 0.822, ECE 0.098); chronological hold-out AUROC on training logs is 0.763.
Limitations: synthetic author-written plant; SHAP not worse on matched success (p = 0.174); held-out regime weaker (risk reduction 9.5 vs oracle 10.3 pts); CausalTwin found no feasible fix in 93/200 episodes (oracle 91) and judged 42 acceptable; selection effect of failure-conditioned episodes.
Reproduce: python backend/scripts/run_evaluation.py --episodes 200 --seed 11 --target 0.25.""")
