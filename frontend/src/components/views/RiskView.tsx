"use client";

import CountUp from "@/components/CountUp";
import { FailureTrace, Legend } from "@/components/charts/FailureTrace";
import { Notice, Panel, RequiresTwin, RiskBadge, ViewHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { useWorkspace } from "@/lib/workspace";
import { pct } from "@/lib/types";

export function RiskView() {
  const { risk, scenario, baselineForecast, status, schema, graph, setView, loadDemo } = useWorkspace();
  const max = Math.max(0.0001, ...(risk?.drivers.map((d) => Math.abs(d.shap_logodds)) ?? [0]));
  const top = risk?.drivers[0];

  return (
    <div>
      <ViewHeader title="Failure risk" lead="How likely the plant is to cross the failure threshold in the next steps, estimated two ways that should broadly agree." />
      <RequiresTwin ready={!!status?.twin_ready} onLoad={() => loadDemo()}>
        {risk && scenario ? (
          <div className="grid gap-5 xl:grid-cols-[1.5fr_1fr]">
            <div className="space-y-5">
              <Panel>
                <div className="flex flex-wrap items-baseline gap-x-4 gap-y-2">
                  <p className="text-lg text-muted-foreground">Probability of failure within {risk.horizon_steps} steps</p>
                  <RiskBadge category={risk.category} />
                </div>
                <p className="num mt-2 text-6xl font-semibold tracking-tight">
                  <CountUp key={`${scenario.seed}-${scenario.regime}`} to={Math.round(risk.classifier_probability * 100)} duration={1.1} suffix="%" />
                </p>
                <p className="mt-3 max-w-[64ch] text-sm text-muted-foreground">
                  Classifier estimate from the current sensor state. The causal model&apos;s own simulation, started from the same state, gives <span className="num font-medium text-foreground">{pct(risk.scm_probability)}</span>. A large gap between the two means the state is unusual for the training data.
                </p>
              </Panel>

              <Panel title="No-action forecast" note={`Simulated by the fitted causal model. Failure means the index crosses ${risk.failure_threshold}.`}>
                {baselineForecast ? (
                  <div className="space-y-3">
                    <FailureTrace
                      threshold={risk.failure_threshold}
                      series={[{ key: "base", label: "Mean failure index", color: "#e3e9e4", data: baselineForecast.failure_index.baseline_mean }]}
                      bands={[{ key: "base", lo: baselineForecast.failure_index.baseline_band[0], hi: baselineForecast.failure_index.baseline_band[1], color: "#e3e9e4" }]}
                    />
                    <Legend items={[{ label: "Mean of 400 simulated futures", color: "#e3e9e4" }, { label: "Failure threshold", color: "#e8715f", dashed: true }]} />
                  </div>
                ) : (
                  <p className="text-sm text-muted-foreground">Forecast unavailable.</p>
                )}
              </Panel>
            </div>

            <div className="space-y-5">
              <Panel title="What the classifier is reacting to" note="Largest contributions to this prediction (SHAP, in log-odds). These are associations, not effects of changing the variable.">
                <ul className="space-y-3">
                  {risk.drivers.map((d) => (
                    <li key={d.feature}>
                      <div className="flex items-baseline justify-between gap-3 text-sm">
                        <span className="ident truncate">{d.feature}</span>
                        <span className="num text-xs text-muted-foreground">
                          {d.value.toFixed(1)} · {d.shap_logodds >= 0 ? "+" : ""}
                          {d.shap_logodds.toFixed(2)}
                        </span>
                      </div>
                      <div className="mt-1 h-1.5 rounded-full bg-muted">
                        <div className={`h-full rounded-full ${d.shap_logodds >= 0 ? "bg-fail" : "bg-primary"}`} style={{ width: `${(Math.abs(d.shap_logodds) / max) * 100}%` }} />
                      </div>
                    </li>
                  ))}
                </ul>
                {top && schema?.variables.find((v) => v.name === top.feature)?.actuatable ? (
                  <p className="mt-4 text-xs text-muted-foreground">
                    <span className="ident">{top.feature}</span> is a variable you can set, which is exactly why acting on the top-ranked feature can mislead: it may be linked to failure only through something else.
                  </p>
                ) : null}
              </Panel>

              {scenario.curated ? <Notice severity="info" title="Curated scenario">{scenario.note}</Notice> : null}
              {graph && graph.confidence.primary !== "no_confounding_detected" ? (
                <Notice severity="warning" title="Causal model caveat">{graph.confidence.statuses[0]?.message}</Notice>
              ) : null}
              <div className="flex flex-wrap gap-2">
                <Button onClick={() => setView("recommend")}>Find the smallest fix</Button>
                <Button variant="outline" onClick={() => setView("whatif")}>Try changes by hand</Button>
              </div>
            </div>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">Loading the current state.</p>
        )}
      </RequiresTwin>
    </div>
  );
}
