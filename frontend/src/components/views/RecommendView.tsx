"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Slider } from "@/components/ui/slider";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Field, Notice, Panel, RequiresTwin, ViewHeader, Busy } from "@/components/common";
import { api } from "@/lib/api";
import { useWorkspace } from "@/lib/workspace";
import { pct, type Recommendation } from "@/lib/types";

export function RecommendView() {
  const { status, recommendation, setRecommendation, setComparison, run, busy, setView, loadDemo, scenario } = useWorkspace();
  const [target, setTarget] = useState(25);
  const [maxVars, setMaxVars] = useState("2");
  const [uncertainty, setUncertainty] = useState(true);

  const find = () =>
    run("Searching for the smallest intervention", async () => {
      const r = await api<Recommendation>("/api/recommend", { method: "POST", json: { target_risk: target / 100, max_vars: Number(maxVars), uncertainty_bootstrap: uncertainty ? 12 : 0 } });
      setRecommendation(r);
      setComparison(null);
    });

  const r = recommendation;
  const crit = r?.confidence.statuses.some((s) => s.severity === "critical");

  return (
    <div>
      <ViewHeader title="Recommendation" lead="The cheapest change to controllable variables whose simulated failure risk falls below your target. Cost is the sum of each change as a share of that variable's operating range, weighted by actuation effort." />
      <RequiresTwin ready={!!status?.twin_ready} onLoad={() => loadDemo()}>
        <div className="grid gap-5 xl:grid-cols-[340px_1fr]">
          <Panel title="Search settings">
            <div className="space-y-6">
              <Field label="Target failure risk" hint={`${target}% or lower`}>
                <Slider min={5} max={50} step={1} value={[target]} onValueChange={(a) => setTarget(Array.isArray(a) ? a[0] : (a as number))} aria-label="Target failure risk" />
              </Field>
              <Field label="Variables changed at once">
                <Select value={maxVars} onValueChange={(v) => v && setMaxVars(v)}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="1">One</SelectItem>
                    <SelectItem value="2">Up to two</SelectItem>
                  </SelectContent>
                </Select>
              </Field>
              <div className="flex items-start gap-3">
                <Switch id="unc" checked={uncertainty} onCheckedChange={setUncertainty} className="mt-0.5" />
                <div>
                  <Label htmlFor="unc" className="text-sm font-medium">Estimate uncertainty</Label>
                  <p className="mt-0.5 text-xs text-muted-foreground">Refits the model on 12 resamples. Adds a few seconds.</p>
                </div>
              </div>
              <Button className="w-full" onClick={find} disabled={!!busy}>Find the smallest fix</Button>
            </div>
          </Panel>

          <div className="space-y-5">
            {busy ? <Busy label={busy.label} /> : null}
            {!r ? (
              <Panel>
                <p className="text-sm text-muted-foreground">
                  Starting from {scenario ? <>the <span className="ident">{scenario.regime}</span> scenario (seed {scenario.seed})</> : "the active scenario"}, the search tries single and paired changes to the {5} controllable variables only, screens them with the causal model, and re-simulates the cheapest candidates with fresh randomness before choosing.
                </p>
              </Panel>
            ) : (
              <>
                {!r.needed ? (
                  <Notice severity="ok" title="No intervention needed">{r.message}</Notice>
                ) : !r.feasible ? (
                  <Notice severity="warning" title="No change reaches the target">{r.message}</Notice>
                ) : (
                  <Panel>
                    <p className="text-sm text-muted-foreground">Recommended change</p>
                    <ul className="mt-3 divide-y divide-border">
                      {r.changes.map((c) => (
                        <li key={c.variable} className="grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[1fr_auto]">
                          <div>
                            <span className="ident text-lg">{c.variable}</span>
                            <p className="num mt-0.5 text-sm text-muted-foreground">
                              {c.from.toFixed(1)} → <span className="text-foreground">{c.to.toFixed(1)}</span> {c.unit} ({c.delta > 0 ? "+" : ""}{c.delta.toFixed(1)})
                            </p>
                          </div>
                          <div className="min-w-44 sm:text-right">
                            <p className="num text-sm">{pct(c.fraction_of_range, 1)} of operating range</p>
                            <div className="mt-1.5 h-1.5 rounded-full bg-muted"><div className="h-full rounded-full bg-primary" style={{ width: `${Math.min(100, c.fraction_of_range * 100 * 2)}%` }} /></div>
                          </div>
                        </li>
                      ))}
                    </ul>
                  </Panel>
                )}

                <Panel title="Predicted effect">
                  <dl className="grid gap-x-8 gap-y-4 sm:grid-cols-3">
                    <div>
                      <dt className="text-xs text-muted-foreground">Risk before</dt>
                      <dd className="num text-2xl font-semibold">{pct(r.risk_before)}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-muted-foreground">Risk after (target {pct(r.target_risk)})</dt>
                      <dd className={`num text-2xl font-semibold ${r.feasible && r.needed ? "text-primary" : ""}`}>{pct(r.risk_after)}</dd>
                      {r.interval ? <dd className="num mt-0.5 text-xs text-muted-foreground">90% interval {pct(r.interval.risk_after_p05)} to {pct(r.interval.risk_after_p95)}</dd> : null}
                    </div>
                    <div>
                      <dt className="text-xs text-muted-foreground">Intervention cost</dt>
                      <dd className="num text-2xl font-semibold">{r.cost.toFixed(3)}</dd>
                      <dd className="mt-0.5 text-xs text-muted-foreground">{r.evaluated.toLocaleString()} settings simulated in {r.runtime_s.toFixed(1)} s</dd>
                    </div>
                  </dl>
                  {r.interval ? <p className="mt-4 text-xs text-muted-foreground">{r.interval.method}.</p> : null}
                  <p className="mt-4 max-w-[70ch] text-sm text-muted-foreground">{r.explanation}</p>
                </Panel>

                {r.confidence.statuses.map((s) => (
                  <Notice key={s.code} severity={s.severity === "critical" ? "critical" : s.severity === "warning" ? "warning" : "info"} title={s.code.replaceAll("_", " ")}>{s.message}</Notice>
                ))}
                {crit ? <Notice severity="critical" title="Not reliably identifiable">Treat this recommendation as a hypothesis. Verification below will show whether it holds in the simulator, but a real plant would offer no such check.</Notice> : null}

                {r.alternatives.length > 1 ? (
                  <Panel title="Other candidates considered" note="Cheapest setting found for each distinct set of variables, at screening accuracy.">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Variables</TableHead>
                          <TableHead className="text-right">Cost</TableHead>
                          <TableHead className="text-right">Screened risk</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {r.alternatives.map((a) => (
                          <TableRow key={a.variables.join("+")}>
                            <TableCell className="ident">{a.variables.join(" + ")}</TableCell>
                            <TableCell className="num text-right">{a.cost.toFixed(3)}</TableCell>
                            <TableCell className="num text-right">{pct(a.risk_screen)}</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </Panel>
                ) : null}

                <div>
                  <Button onClick={() => setView("verify")} disabled={!r.needed}>Verify in the simulator</Button>
                </div>
              </>
            )}
          </div>
        </div>
      </RequiresTwin>
    </div>
  );
}
