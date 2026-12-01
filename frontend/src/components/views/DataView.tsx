"use client";

import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { toast } from "sonner";
import { Field, Notice, Panel, ViewHeader, Busy } from "@/components/common";
import { api, type Job } from "@/lib/api";
import { useWorkspace } from "@/lib/workspace";

export function DataView() {
  const { schema, status, scenario, run, runJob, refresh, busy, setView } = useWorkspace();
  const [regimes, setRegimes] = useState<string[]>(["nominal", "high_load"]);
  const [steps, setSteps] = useState(3000);
  const [seed, setSeed] = useState(11);
  const [hide, setHide] = useState(false);
  const [tau, setTau] = useState("3");
  const [alpha, setAlpha] = useState(0.01);
  const [ci, setCi] = useState("parcorr");
  const [boot, setBoot] = useState(6);
  const [regime, setRegime] = useState("high_load");
  const [scSeed, setScSeed] = useState(4221);
  const file = useRef<HTMLInputElement>(null);
  const toggleRegime = (r: string) => setRegimes((cur) => (cur.includes(r) ? cur.filter((x) => x !== r) : [...cur, r]));

  const generate = () =>
    run("Generating data", async () => {
      const r = await api<{ n_obs: number; n_segments: number }>("/api/datasets/generate", {
        method: "POST",
        json: { regimes, steps_per_regime: steps, seed, hide_variables: hide ? ["ambient_temp"] : [] },
      });
      toast.success(`Generated ${r.n_obs.toLocaleString()} observations in ${r.n_segments} segment(s)`, { description: hide ? "ambient_temp is hidden from discovery" : undefined });
      await refresh();
    });

  const upload = () => {
    const f = file.current?.files?.[0];
    if (!f) return toast.error("Choose a CSV file first");
    const form = new FormData();
    form.append("file", f);
    form.append("name", f.name);
    return run("Uploading data", async () => {
      const r = await api<{ n_obs: number }>("/api/datasets/ingest", { method: "POST", body: form });
      toast.success(`Ingested ${r.n_obs.toLocaleString()} observations`);
      await refresh();
    });
  };

  const discover = async () => {
    const job = await runJob("Running causal discovery", () => api<Job>("/api/discovery/run", { method: "POST", json: { tau_max: Number(tau), alpha, ci_test: ci, stability_bootstrap: boot } }));
    if (job) {
      toast.success("Discovery finished");
      setView("graph");
    }
  };

  const setScenario = () =>
    run("Setting scenario", async () => {
      await api("/api/state", { method: "POST", json: { regime, seed: scSeed } });
      await refresh();
      toast.success(`Scenario set: ${regime}, seed ${scSeed}`);
    });

  const findDemo = () =>
    run("Searching for a demonstration scenario", async () => {
      await api("/api/scenario/demo", { method: "POST" });
      await refresh();
      toast.success("Found a scenario where the baseline fails and the fix verifies");
    });

  return (
    <div>
      <ViewHeader title="Data and discovery" lead="Generate sensor logs from the simulator or upload your own, then run causal discovery. Everything downstream is fitted from these logs alone." />
      <div className="space-y-5">
        {busy ? <Busy label={busy.label} progress={busy.progress} /> : null}
        {status?.dataset ? (
          <Notice severity="ok" title={`Active dataset: ${status.dataset.name}`}>
            {status.dataset.n_obs.toLocaleString()} observations in {status.dataset.n_segments} segment(s) ({status.dataset.regimes.join(", ")}), {status.dataset.columns.length} variables. {status.twin_ready ? "A causal model is fitted from it." : "Run discovery to fit a model."}
          </Notice>
        ) : null}

        <div className="grid gap-5 lg:grid-cols-2">
          <Panel title="Simulate logs" note="An 18-variable synthetic plant. The true causal graph stays hidden from every model.">
            <div className="space-y-4">
              <Field label="Operating regimes" hint="One segment per regime">
                <div className="flex flex-wrap gap-2">
                  {(schema?.regimes ?? []).map((r) => (
                    <button
                      key={r}
                      type="button"
                      aria-pressed={regimes.includes(r)}
                      onClick={() => toggleRegime(r)}
                      className={`rounded-md border px-3 py-1.5 text-sm transition-colors ${regimes.includes(r) ? "border-primary/60 bg-primary/10 text-foreground" : "border-border text-muted-foreground hover:bg-accent"}`}
                    >
                      {r}
                      {r === schema?.held_out_regime ? " (held out in evaluation)" : ""}
                    </button>
                  ))}
                </div>
              </Field>
              <div className="grid grid-cols-2 gap-4">
                <Field label="Steps per regime">
                  <Input type="number" min={400} max={20000} value={steps} onChange={(e) => setSteps(Number(e.target.value))} />
                </Field>
                <Field label="Random seed">
                  <Input type="number" value={seed} onChange={(e) => setSeed(Number(e.target.value))} />
                </Field>
              </div>
              <div className="flex items-start gap-3 rounded-md border border-border p-3">
                <Switch id="hide" checked={hide} onCheckedChange={setHide} className="mt-0.5" />
                <div>
                  <Label htmlFor="hide" className="text-sm font-medium">Hide ambient_temp from the logs</Label>
                  <p className="mt-0.5 text-xs text-muted-foreground">Simulates an unobserved confounder, the case causal discovery gets wrong. The decoy damper will then look causal, and the warning layer should react.</p>
                </div>
              </div>
              <Button onClick={generate} disabled={!regimes.length || !!busy}>Generate data</Button>
            </div>
          </Panel>

          <Panel title="Upload logs" note="CSV with a header row. Column names must match the variable names; an optional regime column splits segments.">
            <div className="space-y-4">
              <Input ref={file} type="file" accept=".csv,text/csv" aria-label="CSV file" />
              <p className="text-xs text-muted-foreground">Needs a failure_index column, at least 4 variables, no missing values, and at least 300 rows per segment. Unknown columns are ignored and reported.</p>
              <Button variant="outline" onClick={upload} disabled={!!busy}>Upload and validate</Button>
            </div>
          </Panel>
        </div>

        <Panel title="Causal discovery" note="PCMCI+ with partial-correlation tests. Edges out of the failure variable are forbidden by domain knowledge.">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Field label="Maximum lag" hint="steps">
              <Select value={tau} onValueChange={(v) => v && setTau(v)}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>{[1, 2, 3, 4, 5].map((n) => <SelectItem key={n} value={String(n)}>{n}</SelectItem>)}</SelectContent>
              </Select>
            </Field>
            <Field label="Significance level" hint="PC stage">
              <Input type="number" step="0.005" min={0.001} max={0.2} value={alpha} onChange={(e) => setAlpha(Number(e.target.value))} />
            </Field>
            <Field label="Independence test">
              <Select value={ci} onValueChange={(v) => v && setCi(v)}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="parcorr">Partial correlation (fast)</SelectItem>
                  <SelectItem value="cmiknn">CMIknn (nonlinear, slow)</SelectItem>
                </SelectContent>
              </Select>
            </Field>
            <Field label="Stability rediscoveries" hint="0 to skip">
              <Input type="number" min={0} max={30} value={boot} onChange={(e) => setBoot(Number(e.target.value))} />
            </Field>
          </div>
          <div className="mt-5 flex flex-wrap items-center gap-3">
            <Button onClick={discover} disabled={!status?.dataset || !!busy}>Run causal discovery</Button>
            <p className="text-xs text-muted-foreground">About {Math.round(4 + boot * 2.7)} seconds on a laptop CPU for the default size{ci === "cmiknn" ? "; CMIknn is much slower and thins the series" : ""}.</p>
          </div>
        </Panel>

        {status?.twin_ready ? (
          <Panel title="Active scenario" note="The failing system state the rest of the app analyses.">
            <div className="grid gap-4 sm:grid-cols-[1fr_1fr_auto_auto] sm:items-end">
              <Field label="Regime">
                <Select value={regime} onValueChange={(v) => v && setRegime(v)}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>{(schema?.regimes ?? []).map((r) => <SelectItem key={r} value={r}>{r}</SelectItem>)}</SelectContent>
                </Select>
              </Field>
              <Field label="Seed">
                <Input type="number" value={scSeed} onChange={(e) => setScSeed(Number(e.target.value))} />
              </Field>
              <Button variant="outline" onClick={setScenario} disabled={!!busy}>Set scenario</Button>
              <Button variant="outline" onClick={findDemo} disabled={!!busy}>Find a demo scenario</Button>
            </div>
            {scenario ? (
              <p className="mt-4 text-sm text-muted-foreground">
                Current: <span className="ident">{scenario.regime}</span>, seed <span className="num">{scenario.seed}</span>. {scenario.baseline_fails_matched ? "Without action this scenario ends in failure." : "Without action this realisation does not fail; the risk is still shown as a probability."} {scenario.curated ? scenario.note : ""}
                {!scenario.regime_seen_in_training ? " This regime was not in the training data." : ""}
              </p>
            ) : null}
          </Panel>
        ) : null}
      </div>
    </div>
  );
}
