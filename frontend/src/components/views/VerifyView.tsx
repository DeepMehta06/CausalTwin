"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { FailureTrace, Legend } from "@/components/charts/FailureTrace";
import { Busy, Notice, Panel, RequiresTwin, ViewHeader } from "@/components/common";
import { api } from "@/lib/api";
import { useWorkspace } from "@/lib/workspace";
import { METHODS, METHOD_LABEL, pct, type Comparison } from "@/lib/types";

const COLOR: Record<string, string> = { baseline: "#e3e9e4", causaltwin: "#93c3a0", correlation: "#e8715f", shap: "#7aa6c9", random: "#6f7d73", oracle: "#e0b252" };

export function VerifyView() {
  const { status, comparison, setComparison, recommendation, run, busy, schema, loadDemo, scenario } = useWorkspace();
  const [reps] = useState(100);

  const verify = () =>
    run("Replaying every plan in the simulator", async () => {
      setComparison(await api<Comparison>("/api/baselines/compare", { method: "POST", json: { target_risk: recommendation?.target_risk ?? 0.25, n_replicates: reps } }));
    });

  const c = comparison;
  const ct = c?.methods.causaltwin;
  const headline = c
    ? c.baseline.failed_matched
      ? ct?.failure_avoided_matched
        ? "Without action the failure occurs. CausalTwin's change avoids it."
        : "Without action the failure occurs. CausalTwin's change did not avoid it in this run."
      : "Without action this realisation does not fail."
    : "";
  const others = c ? (["correlation", "shap", "random"] as const).filter((m) => c.methods[m]?.failure_avoided_matched) : [];

  return (
    <div>
      <ViewHeader
        title="Verification"
        lead="Each plan is replayed in the simulator from the same starting state with identical random noise, so the only difference is the intervention. The simulator's true causal structure was never available to any plan except the oracle."
        actions={<Button onClick={verify} disabled={!!busy || !status?.twin_ready}>Verify intervention</Button>}
      />
      <RequiresTwin ready={!!status?.twin_ready} onLoad={() => loadDemo()}>
        <div className="space-y-5">
          {busy ? <Busy label={busy.label} /> : null}
          {!c ? (
            <Panel>
              <p className="max-w-[66ch] text-sm text-muted-foreground">
                Runs the CausalTwin recommendation, three baselines that spend the same normalized effort (the most correlated variable, the top SHAP feature, a random variable) and the oracle (the same search driven by the true simulator), then simulates all of them for {schema?.horizon} steps, once with the noise that produced the failure and {reps} more times with fresh noise. About ten seconds.
              </p>
              {scenario?.curated ? <p className="mt-3 text-xs text-muted-foreground">{scenario.note}</p> : null}
            </Panel>
          ) : (
            <>
              <Panel>
                <p className="text-xl font-medium text-balance">{headline}</p>
                <p className="mt-2 max-w-[72ch] text-sm text-muted-foreground">
                  {others.length ? `Also avoided it in this run: ${others.map((m) => METHOD_LABEL[m]).join(", ")}. ` : "None of the three baselines avoided it in this run. "}
                  One realisation is anecdotal; the failure rate across {c.n_replicates} fresh noise draws below, and the 200-episode evaluation, carry the weight.
                </p>
              </Panel>

              <Panel title="Failure index over the horizon" note="Matched run: identical noise for every line.">
                <div className="space-y-3">
                  {c.trace ? (
                    <FailureTrace
                      threshold={schema?.failure_threshold ?? 32}
                      series={["baseline", ...METHODS].map((k) => ({ key: k, label: k === "baseline" ? "No action" : METHOD_LABEL[k], color: COLOR[k], data: c.trace!.failure_index[k], dashed: k === "baseline" || k === "oracle", width: k === "causaltwin" ? 3 : 1.75 }))}
                      height={340}
                    />
                  ) : null}
                  <Legend items={["baseline", ...METHODS].map((k) => ({ label: k === "baseline" ? "No action" : METHOD_LABEL[k], color: COLOR[k], dashed: k === "baseline" || k === "oracle" }))} />
                </div>
              </Panel>

              <Panel title="Outcomes" note={`Baseline failure rate across ${c.n_replicates} fresh noise draws: ${pct(c.baseline.failure_rate)}. Budget given to each baseline: ${c.budget.toFixed(3)} normalized cost.`}>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Method</TableHead>
                      <TableHead>Change made</TableHead>
                      <TableHead>Matched run</TableHead>
                      <TableHead className="text-right">Failure rate</TableHead>
                      <TableHead className="text-right">Reduction</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {METHODS.map((m) => {
                      const r = c.methods[m];
                      return (
                        <TableRow key={m}>
                          <TableCell className="font-medium"><span className="mr-2 inline-block size-2 rounded-full align-middle" style={{ background: COLOR[m] }} aria-hidden />{METHOD_LABEL[m]}</TableCell>
                          <TableCell className="ident text-xs break-words whitespace-normal">{Object.entries(r.intervention).map(([k, v]) => `${k} = ${v.toFixed(1)}`).join(", ") || "none"}</TableCell>
                          <TableCell>{r.failure_avoided_matched ? <span className="text-primary">Failure avoided</span> : <span className="text-fail">Failure occurs</span>}</TableCell>
                          <TableCell className="num text-right">{pct(r.failure_rate)}</TableCell>
                          <TableCell className="num text-right">{r.risk_reduction >= 0 ? "+" : ""}{(r.risk_reduction * 100).toFixed(0)} pts</TableCell>
                        </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
              </Panel>

              <Panel title="Why each plan chose what it did">
                <dl className="space-y-3 text-sm">
                  {METHODS.map((m) => (
                    <div key={m} className="grid gap-1 sm:grid-cols-[120px_1fr]">
                      <dt className="font-medium">{METHOD_LABEL[m]}</dt>
                      <dd className="text-muted-foreground">{c.methods[m].rationale}</dd>
                    </div>
                  ))}
                </dl>
              </Panel>
              {!c.recommendation.feasible ? <Notice severity="warning" title="CausalTwin found no feasible fix">{c.recommendation.message}</Notice> : null}
            </>
          )}
        </div>
      </RequiresTwin>
    </div>
  );
}
