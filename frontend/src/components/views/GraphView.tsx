"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Background, Controls, Handle, MarkerType, Position, ReactFlow, type Edge as RFEdge, type Node as RFNode, type NodeProps } from "@xyflow/react";
import gsap from "gsap";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { Panel, ViewHeader, Notice, RequiresTwin, fmt } from "@/components/common";
import { useWorkspace } from "@/lib/workspace";
import { ancestorsOf, layoutGraph } from "@/lib/graphLayout";
import { cn } from "@/lib/utils";
import { pct } from "@/lib/types";

interface VarNodeData extends Record<string, unknown> {
  name: string;
  unit: string;
  lever: boolean;
  failure: boolean;
  decoy: boolean;
  onPath: boolean;
  dim: boolean;
  value?: number;
}

function VarNode({ data, selected }: NodeProps<RFNode<VarNodeData>>) {
  return (
    <div
      className={cn(
        "w-[196px] rounded-md border bg-raised px-3 py-2 transition-opacity",
        data.failure ? "border-fail/70" : data.decoy ? "border-lilac/70" : data.onPath ? "border-primary/50" : "border-border",
        selected && "ring-2 ring-primary",
        data.dim && "opacity-40",
      )}
    >
      <Handle type="target" position={Position.Left} className="!size-1.5 !border-0 !bg-muted-foreground" />
      <div className="flex items-center justify-between gap-2">
        <span className="ident truncate text-[0.8rem] text-foreground">{data.name}</span>
        <span className="flex shrink-0 gap-1">
          {data.lever ? <span className="rounded bg-primary/15 px-1.5 text-[0.65rem] font-medium text-primary">lever</span> : null}
          {data.failure ? <span className="rounded bg-fail/15 px-1.5 text-[0.65rem] font-medium text-fail">failure</span> : null}
          {data.decoy ? <span className="rounded bg-lilac/15 px-1.5 text-[0.65rem] font-medium text-lilac">decoy</span> : null}
        </span>
      </div>
      <div className="num mt-0.5 text-xs text-muted-foreground">{data.value != null ? `${fmt(data.value, 1)} ${data.unit}` : data.unit}</div>
      <Handle type="source" position={Position.Right} className="!size-1.5 !border-0 !bg-muted-foreground" />
    </div>
  );
}

const nodeTypes = { var: VarNode };

export function GraphView() {
  const { graph, schema, status, revealGraph, setRevealGraph, scenario, setView, loadDemo } = useWorkspace();
  const [selected, setSelected] = useState<string | null>(null);
  const [focusPath, setFocusPath] = useState(true);
  const stage = useRef<HTMLDivElement>(null);
  const played = useRef(false);

  const failureVar = schema?.failure_variable ?? "failure_index";
  const layout = useMemo(() => (graph ? layoutGraph(graph.variables.map((v) => v.name), graph.edges, failureVar) : null), [graph, failureVar]);
  const ancestors = useMemo(() => (graph ? ancestorsOf(failureVar, graph.edges) : new Set<string>()), [graph, failureVar]);
  const decoy = graph?.ground_truth?.decoy;
  const truthSet = useMemo(() => {
    const s = new Map<string, boolean>();
    graph?.ground_truth?.edges.forEach((e) => s.set(`${e.source}>${e.target}@${e.lag}`, e.in_truth));
    return s;
  }, [graph]);

  const { nodes, edges } = useMemo(() => {
    if (!graph || !layout) return { nodes: [] as RFNode<VarNodeData>[], edges: [] as RFEdge[] };
    const ns: RFNode<VarNodeData>[] = graph.variables.map((v) => {
      const onPath = v.name === failureVar || ancestors.has(v.name);
      return {
        id: v.name,
        type: "var",
        position: layout.pos.get(v.name) ?? { x: 0, y: 0 },
        data: { name: v.name, unit: v.unit, lever: v.actuatable, failure: v.name === failureVar, decoy: revealGraph && v.name === decoy, onPath, dim: focusPath && !onPath, value: scenario?.values[v.name] },
      };
    });
    const grouped = new Map<string, { source: string; target: string; lags: number[]; strength: number; stability: number | null; pvalue: number; wrong: boolean }>();
    graph.edges
      .filter((e) => e.source !== e.target)
      .forEach((e) => {
        const key = `${e.source}>${e.target}`;
        const cur = grouped.get(key);
        const wrong = revealGraph && truthSet.get(`${e.source}>${e.target}@${e.lag}`) === false;
        if (!cur) grouped.set(key, { source: e.source, target: e.target, lags: [e.lag], strength: e.strength, stability: e.stability, pvalue: e.pvalue, wrong });
        else {
          cur.lags.push(e.lag);
          if (Math.abs(e.strength) > Math.abs(cur.strength)) cur.strength = e.strength;
          cur.wrong = cur.wrong || wrong;
        }
      });
    const es: RFEdge[] = [...grouped.values()].map((g) => {
      const onPath = g.target === failureVar || ancestors.has(g.target);
      const incident = selected && (g.source === selected || g.target === selected);
      const dim = focusPath && !onPath && !incident;
      const unstable = g.stability !== null && g.stability < 0.6;
      const color = g.wrong ? "#e8715f" : incident ? "#e3e9e4" : onPath ? "#93c3a0" : "#56635a";
      return {
        id: `${g.source}>${g.target}`,
        source: g.source,
        target: g.target,
        label: incident || (onPath && g.target === failureVar) ? g.lags.map((l) => `t-${l}`).join(", ") : undefined,
        labelStyle: { fill: "#8e9c92", fontSize: 11 },
        labelBgStyle: { fill: "#0d110f" },
        style: { stroke: color, strokeWidth: 1 + Math.min(2.6, Math.abs(g.strength) * 4), opacity: dim ? 0.18 : 0.95, strokeDasharray: g.wrong || unstable ? "5 4" : undefined },
        markerEnd: { type: MarkerType.ArrowClosed, color, width: 14, height: 14 },
      };
    });
    return { nodes: ns, edges: es };
  }, [graph, layout, ancestors, focusPath, revealGraph, decoy, truthSet, selected, scenario, failureVar]);

  useEffect(() => {
    if (!nodes.length || played.current || !stage.current) return;
    played.current = true;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const t = setTimeout(() => {
      const vp = stage.current?.querySelector<HTMLElement>(".react-flow__viewport");
      if (vp) gsap.fromTo(vp, { clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0% 0 0)", duration: 1.5, ease: "power3.out", clearProps: "clipPath" });
    }, 120);
    return () => clearTimeout(t);
  }, [nodes.length]);

  const sel = selected ? graph?.variables.find((v) => v.name === selected) : null;
  const parents = graph && selected ? graph.edges.filter((e) => e.target === selected && e.source !== selected) : [];
  const children = graph && selected ? graph.edges.filter((e) => e.source === selected && e.target !== selected) : [];
  const selfLoop = graph && selected ? graph.edges.some((e) => e.source === selected && e.target === selected) : false;
  const gm = graph?.graph_metrics;

  return (
    <div>
      <ViewHeader
        title="Causal graph"
        lead="Edges are statistical hypotheses from PCMCI+, not proven causes. An arrow means the source at a past step helps predict the target after accounting for everything else observed."
        actions={
          <>
            <div className="flex items-center gap-2">
              <Switch id="focus" checked={focusPath} onCheckedChange={setFocusPath} />
              <Label htmlFor="focus" className="text-sm">Highlight paths to failure</Label>
            </div>
            <div className="flex items-center gap-2">
              <Switch id="reveal" checked={revealGraph} onCheckedChange={setRevealGraph} />
              <Label htmlFor="reveal" className="text-sm">Reveal ground truth (evaluation only)</Label>
            </div>
          </>
        }
      />
      <RequiresTwin ready={!!status?.twin_ready} onLoad={() => loadDemo()}>
        {graph ? (
          <div className="grid gap-5 xl:grid-cols-[1fr_340px]">
            <div className="space-y-4">
              <div ref={stage} className="h-[620px] overflow-hidden rounded-lg border border-border bg-surface" aria-label="Interactive causal graph">
                <ReactFlow
                  nodes={nodes}
                  edges={edges}
                  nodeTypes={nodeTypes}
                  onNodeClick={(_, n) => setSelected(n.id)}
                  onPaneClick={() => setSelected(null)}
                  fitView
                  fitViewOptions={{ padding: 0.12 }}
                  minZoom={0.3}
                  nodesConnectable={false}
                  proOptions={{ hideAttribution: true }}
                >
                  <Background color="#1d2620" gap={28} />
                  <Controls showInteractive={false} />
                </ReactFlow>
              </div>
              <ul className="flex flex-wrap gap-x-5 gap-y-1.5 text-xs text-muted-foreground">
                <li>Line weight: partial correlation strength</li>
                <li>Dashed: seen in fewer than 60% of rediscoveries{graph.edges.some((e) => e.stability !== null) ? "" : " (run with stability bootstrap to enable)"}</li>
                <li>Edge label: lag in steps</li>
                {revealGraph ? <li className="text-fail">Dashed red: edge absent from the true graph</li> : null}
              </ul>
              {graph.warnings.map((w) => (
                <Notice key={w} severity="info">{w}</Notice>
              ))}
              {revealGraph && gm ? (
                <Panel title="Discovery metrics against ground truth" note="Computed by the evaluation module; discovery never sees the true graph.">
                  <dl className="grid grid-cols-2 gap-x-6 gap-y-3 text-sm sm:grid-cols-4">
                    {[
                      ["Precision", pct(gm.precision, 1)],
                      ["Recall", pct(gm.recall, 1)],
                      ["F1", gm.f1.toFixed(3)],
                      ["Structural Hamming distance", String(gm.shd)],
                    ].map(([k, v]) => (
                      <div key={k}>
                        <dt className="text-xs text-muted-foreground">{k}</dt>
                        <dd className="num mt-0.5 text-lg font-medium">{v}</dd>
                      </div>
                    ))}
                  </dl>
                  <p className="mt-4 text-sm text-muted-foreground">
                    The decoy <span className="ident text-lilac">{gm.decoy_variable}</span> {gm.decoy_linked_to_failure ? "was wrongly linked to the failure." : "was not linked to the failure."} {gm.false_positives.length} false positive and {gm.false_negatives.length} missed edge(s); {gm.contemporaneous_found} same-step link(s) found, all counted as errors because the true system has none.
                  </p>
                </Panel>
              ) : null}
            </div>
            <aside className="space-y-4">
              <Panel title={sel ? sel.name : "Variable details"} note={sel ? sel.description : "Select a node to see its causes and effects."}>
                {sel ? (
                  <div className="space-y-4 text-sm">
                    <p className="text-muted-foreground">
                      Range <span className="num">{sel.lo}</span> to <span className="num">{sel.hi}</span> {sel.unit}. {sel.actuatable ? "Operators can set this variable." : "Observed only; it cannot be set directly."}
                      {revealGraph && sel.name === decoy ? " Ground truth: this channel tracks ambient temperature and has no causal effect on failure." : ""}
                    </p>
                    {selfLoop ? <p className="text-xs text-muted-foreground">Depends on its own previous value.</p> : null}
                    <EdgeList title="Causes" rows={parents.map((e) => ({ other: e.source, e }))} />
                    <EdgeList title="Effects" rows={children.map((e) => ({ other: e.target, e }))} />
                  </div>
                ) : (
                  <p className="text-sm text-muted-foreground">{graph.edges.filter((e) => e.source !== e.target).length} cross-variable edges across {graph.variables.length} variables, discovered from {graph.n_obs.toLocaleString()} observations in {graph.runtime_s.toFixed(1)} s.</p>
                )}
              </Panel>
              {graph.confidence.primary !== "no_confounding_detected" ? (
                <Notice severity={graph.confidence.statuses.some((s) => s.severity === "critical") ? "critical" : "warning"} title="Read this graph with caution">
                  {graph.confidence.statuses.map((s) => s.message).join(" ")}
                </Notice>
              ) : null}
              <button type="button" className="text-sm text-primary underline-offset-4 hover:underline" onClick={() => setView("limits")}>
                What this graph cannot tell you
              </button>
            </aside>
          </div>
        ) : null}
      </RequiresTwin>
    </div>
  );
}

function EdgeList({ title, rows }: { title: string; rows: { other: string; e: { lag: number; strength: number; pvalue: number; stability: number | null } }[] }) {
  return (
    <div>
      <h3 className="mb-1.5 text-xs font-medium text-muted-foreground">{title}</h3>
      {rows.length === 0 ? (
        <p className="text-xs text-muted-foreground">None found.</p>
      ) : (
        <ul className="space-y-1">
          {rows.map(({ other, e }) => (
            <li key={`${other}${e.lag}`} className="flex items-baseline justify-between gap-3 text-xs">
              <span className="ident truncate">{other}</span>
              <span className="num shrink-0 text-muted-foreground">
                t-{e.lag} · r {e.strength >= 0 ? "+" : ""}
                {e.strength.toFixed(2)}
                {e.stability !== null ? ` · ${Math.round(e.stability * 100)}% stable` : ""}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
