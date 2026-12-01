"use client";

import { Notice, Panel, ViewHeader } from "@/components/common";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useWorkspace } from "@/lib/workspace";

const SPIKE = [["500", "15%"], ["1,000", "25%"], ["2,000", "70%"], ["5,000", "100%"]];

export function LimitsView() {
  const { graph, evaluation } = useWorkspace();
  const conf = graph?.confidence ?? evaluation?.result.confidence;
  return (
    <div>
      <ViewHeader title="Limits and confidence" lead="What the system can and cannot tell you, with the live status of this dataset's confounding check." />
      <div className="space-y-5">
        <Panel title="Status for the loaded data" note="Hidden-confounding diagnostic: residual cross-correlation after fitting the discovered graph, Bonferroni-corrected at 5%.">
          {conf ? (
            <div className="space-y-3">
              {conf.statuses.map((s) => (
                <Notice key={s.code} severity={s.severity === "critical" ? "critical" : s.severity === "warning" ? "warning" : "info"} title={s.code.replaceAll("_", " ")}>{s.message}</Notice>
              ))}
              {conf.flagged_pairs.length ? (
                <Table>
                  <TableHeader>
                    <TableRow><TableHead>Variable pair</TableHead><TableHead className="text-right">Lag</TableHead><TableHead className="text-right">Residual correlation</TableHead></TableRow>
                  </TableHeader>
                  <TableBody>
                    {conf.flagged_pairs.slice(0, 8).map((p) => (
                      <TableRow key={`${p.a}${p.b}${p.lag}`}><TableCell className="ident">{p.a} and {p.b}</TableCell><TableCell className="num text-right">{p.lag}</TableCell><TableCell className="num text-right">{p.residual_corr.toFixed(2)}</TableCell></TableRow>
                    ))}
                  </TableBody>
                </Table>
              ) : null}
              <p className="text-sm text-muted-foreground">{conf.n_obs.toLocaleString()} observations, {conf.n_tests} residual tests. Estimated detection power at this length, interpolated from the spike study below: {(conf.detection_power_estimate * 100).toFixed(0)}%.</p>
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">Load a system to see its status.</p>
          )}
        </Panel>

        <div className="grid gap-5 lg:grid-cols-2">
          <Panel title="How well the check works" note="Feasibility spike on a different, linear-Gaussian system: 20 seeds per length, confounder with strong coefficients. Not measured on this plant.">
            <Table>
              <TableHeader><TableRow><TableHead>Observations</TableHead><TableHead className="text-right">Hidden confounder detected</TableHead></TableRow></TableHeader>
              <TableBody>{SPIKE.map(([n, d]) => (<TableRow key={n}><TableCell className="num">{n}</TableCell><TableCell className="num text-right">{d}</TableCell></TableRow>))}</TableBody>
            </Table>
            <p className="mt-3 text-xs text-muted-foreground">No false alarms in the 80 fully observed spike runs. When the confounder was hidden, PCMCI+ still linked the decoy to the failure in 78 of 80 runs, so the check being silent is not evidence of safety.</p>
          </Panel>
          <Panel title="What to keep in mind">
            <ul className="list-disc space-y-2 pl-5 text-sm text-muted-foreground">
              <li>Discovered edges are hypotheses that assume no unobserved common causes, correct lags and a suitable independence test.</li>
              <li>The simulator is synthetic and mostly linear with a few smooth nonlinearities. Results do not transfer to real plants without validation.</li>
              <li>Absence of a confounding warning does not establish identifiability. Weak, nonlinear or several confounders were not tested.</li>
              <li>Same-step links are excluded from the causal model on the assumption that the sampling interval is finer than any causal delay.</li>
              <li>The verification step needs a simulator. A real plant has none, so a verified result here is evidence about the method, not about your plant.</li>
              <li>The demonstration scenario is selected by search so that a fix exists. Unselected results are in Evaluation.</li>
              <li>Held-out regime performance is weaker than on seen regimes; see Evaluation.</li>
            </ul>
          </Panel>
        </div>
      </div>
    </div>
  );
}
