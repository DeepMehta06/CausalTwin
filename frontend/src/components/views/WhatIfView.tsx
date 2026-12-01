"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Slider } from "@/components/ui/slider";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { FailureTrace, Legend } from "@/components/charts/FailureTrace";
import { Notice, Panel, RequiresTwin, ViewHeader } from "@/components/common";
import { api, ApiError } from "@/lib/api";
import { useWorkspace } from "@/lib/workspace";
import { pct, type WhatIf } from "@/lib/types";

export function WhatIfView() {
  const { schema, scenario, status, risk, loadDemo } = useWorkspace();
  const levers = useMemo(() => (schema?.variables ?? []).filter((v) => v.actuatable), [schema]);
  const scenarioKey = scenario ? `${scenario.regime}-${scenario.seed}` : "";
  const [edits, setEdits] = useState<{ key: string; v: Record<string, number> }>({ key: "", v: {} });
  const [result, setResult] = useState<(WhatIf & { forKey: string }) | null>(null);
  const [error, setError] = useState<string | null>(null);
  const seq = useRef(0);
  const values = useMemo(() => {
    const base = Object.fromEntries(levers.map((v) => [v.name, scenario?.values[v.name] ?? v.mean]));
    return edits.key === scenarioKey ? { ...base, ...edits.v } : base;
  }, [levers, scenario, edits, scenarioKey]);
  const setValue = (name: string, val: number) => setEdits({ key: scenarioKey, v: { ...(edits.key === scenarioKey ? edits.v : {}), [name]: val } });

  const changed = useMemo(() => {
    if (!scenario) return {};
    return Object.fromEntries(levers.filter((v) => Math.abs((values[v.name] ?? 0) - scenario.values[v.name]) > 0.004 * (v.hi - v.lo)).map((v) => [v.name, values[v.name]]));
  }, [values, scenario, levers]);

  useEffect(() => {
    if (!scenario || !status?.twin_ready) return;
    const my = ++seq.current;
    const key = JSON.stringify(changed) + scenarioKey;
    const t = setTimeout(async () => {
      try {
        const r = await api<WhatIf>("/api/whatif", { method: "POST", json: { interventions: changed, n_paths: 500 } });
        if (my === seq.current) {
          setResult({ ...r, forKey: key });
          setError(null);
        }
      } catch (e) {
        if (my === seq.current) setError(e instanceof ApiError ? e.message : String(e));
      }
    }, 350);
    return () => clearTimeout(t);
  }, [changed, scenario, status?.twin_ready, scenarioKey]);
  const pending = !result || result.forKey !== JSON.stringify(changed) + scenarioKey;

  const rows = useMemo(() => {
    if (!result) return [];
    return Object.entries(result.downstream_change_at_horizon)
      .filter(([n]) => !changed[n] && n !== "failure_index")
      .map(([n, d]) => ({ n, ...d, rel: Math.abs(d.change) / (schema?.variables.find((v) => v.name === n)?.scale ?? 1) }))
      .filter((r) => r.rel > 0.05)
      .sort((a, b) => b.rel - a.rel)
      .slice(0, 8);
  }, [result, changed, schema]);

  const nChanged = Object.keys(changed).length;

  return (
    <div>
      <ViewHeader
        title="What-if simulator"
        lead="Set controllable variables and see the causal model's forecast. Every setting replaces that variable's normal behaviour for the whole horizon, including any feedback that usually drives it."
        actions={<Button variant="outline" onClick={() => setEdits({ key: scenarioKey, v: {} })} disabled={!nChanged}>Reset to current values</Button>}
      />
      <RequiresTwin ready={!!status?.twin_ready} onLoad={() => loadDemo()}>
        <div className="grid gap-5 xl:grid-cols-[380px_1fr]">
          <Panel title="Controllable variables" note="Drag to set a value. The slider spans each variable's operating range.">
            <ul className="space-y-6">
              {levers.map((v) => {
                const cur = scenario?.values[v.name] ?? v.mean;
                const val = values[v.name] ?? cur;
                const mod = v.name in changed;
                return (
                  <li key={v.name}>
                    <div className="flex items-baseline justify-between gap-3">
                      <span className="ident text-sm">{v.name}</span>
                      <span className="num text-sm">
                        {mod ? <span className="text-muted-foreground">{cur.toFixed(1)} to </span> : null}
                        <span className={mod ? "font-medium text-primary" : ""}>{val.toFixed(1)}</span> <span className="text-xs text-muted-foreground">{v.unit}</span>
                      </span>
                    </div>
                    <Slider className="mt-3" aria-label={v.name} min={v.lo} max={v.hi} step={(v.hi - v.lo) / 200} value={[val]} onValueChange={(a) => setValue(v.name, Array.isArray(a) ? a[0] : (a as number))} />
                    <div className="num mt-1 flex justify-between text-[0.7rem] text-muted-foreground">
                      <span>{v.lo}</span>
                      <span>{v.hi}</span>
                    </div>
                  </li>
                );
              })}
            </ul>
          </Panel>

          <div className="space-y-5">
            {error ? <Notice severity="critical" title="Could not run the what-if">{error}</Notice> : null}
            <Panel>
              <div className="flex flex-wrap items-end gap-x-10 gap-y-3">
                <div>
                  <p className="text-xs text-muted-foreground">Failure risk with no change</p>
                  <p className="num text-3xl font-semibold">{result ? pct(result.p_fail_baseline) : risk ? pct(risk.scm_probability) : "…"}</p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">With {nChanged ? `${nChanged} change${nChanged > 1 ? "s" : ""}` : "no changes"}</p>
                  <p className={`num text-3xl font-semibold ${result && result.p_fail_intervened < result.p_fail_baseline - 0.02 ? "text-primary" : result && result.p_fail_intervened > result.p_fail_baseline + 0.02 ? "text-fail" : ""}`}>{result ? pct(result.p_fail_intervened) : "…"}</p>
                </div>
                <p className="max-w-[40ch] text-xs text-muted-foreground">{pending ? "Updating forecast…" : "Interventional prediction from 500 simulated futures; it describes the population of outcomes, not one future."}</p>
              </div>
            </Panel>
            <Panel title="Forecast of the failure index">
              {result ? (
                <div className="space-y-3">
                  <FailureTrace
                    threshold={schema?.failure_threshold ?? 32}
                    series={[
                      { key: "b", label: "No change", color: "#8e9c92", data: result.failure_index.baseline_mean, dashed: true },
                      { key: "i", label: "With your changes", color: "#93c3a0", data: result.failure_index.intervened_mean, width: 2.5 },
                    ]}
                    bands={[{ key: "i", lo: result.failure_index.intervened_band[0], hi: result.failure_index.intervened_band[1], color: "#93c3a0" }]}
                  />
                  <Legend items={[{ label: "No change", color: "#8e9c92", dashed: true }, { label: "With your changes", color: "#93c3a0" }, { label: "Failure threshold", color: "#e8715f", dashed: true }]} />
                </div>
              ) : null}
            </Panel>
            <Panel title="Downstream effects at the end of the horizon" note="Largest predicted changes in variables you did not set, in physical units.">
              {rows.length === 0 ? (
                <p className="text-sm text-muted-foreground">{nChanged ? "No downstream variable moves noticeably." : "Move a slider to see how the change propagates."}</p>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Variable</TableHead>
                      <TableHead className="text-right">No change</TableHead>
                      <TableHead className="text-right">With changes</TableHead>
                      <TableHead className="text-right">Change</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {rows.map((r) => (
                      <TableRow key={r.n}>
                        <TableCell className="ident">{r.n}</TableCell>
                        <TableCell className="num text-right">{r.baseline.toFixed(1)}</TableCell>
                        <TableCell className="num text-right">{r.intervened.toFixed(1)}</TableCell>
                        <TableCell className={`num text-right ${r.change < 0 ? "text-primary" : "text-warn"}`}>{r.change > 0 ? "+" : ""}{r.change.toFixed(1)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </Panel>
          </div>
        </div>
      </RequiresTwin>
    </div>
  );
}
