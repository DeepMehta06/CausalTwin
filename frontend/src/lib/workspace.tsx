"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { toast } from "sonner";
import { api, ApiError, waitForJob, type Job } from "@/lib/api";
import type {
  Comparison,
  ExperimentRecord,
  GraphData,
  Health,
  RiskInfo,
  Recommendation,
  Scenario,
  SchemaInfo,
  Status,
  WhatIf,
} from "@/lib/types";

export type ViewId = "data" | "graph" | "risk" | "whatif" | "recommend" | "verify" | "evaluation" | "limits";

interface Busy {
  label: string;
  progress: number;
}

interface Ctx {
  health: Health | null;
  backendError: string | null;
  schema: SchemaInfo | null;
  status: Status | null;
  graph: GraphData | null;
  revealGraph: boolean;
  setRevealGraph: (v: boolean) => void;
  scenario: Scenario | null;
  risk: RiskInfo | null;
  baselineForecast: WhatIf | null;
  recommendation: Recommendation | null;
  comparison: Comparison | null;
  evaluation: ExperimentRecord | null;
  view: ViewId;
  setView: (v: ViewId) => void;
  busy: Busy | null;
  refresh: () => Promise<void>;
  run: <T>(label: string, fn: () => Promise<T>) => Promise<T | undefined>;
  runJob: (label: string, start: () => Promise<Job>) => Promise<Job | undefined>;
  setRecommendation: (r: Recommendation | null) => void;
  setComparison: (c: Comparison | null) => void;
  loadEvaluation: () => Promise<void>;
  loadDemo: () => Promise<Job | undefined>;
}

const WorkspaceContext = createContext<Ctx | null>(null);

export function useWorkspace(): Ctx {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) throw new Error("useWorkspace must be used inside WorkspaceProvider");
  return ctx;
}

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [health, setHealth] = useState<Health | null>(null);
  const [backendError, setBackendError] = useState<string | null>(null);
  const [schema, setSchema] = useState<SchemaInfo | null>(null);
  const [status, setStatus] = useState<Status | null>(null);
  const [graph, setGraph] = useState<GraphData | null>(null);
  const [revealGraph, setRevealGraph] = useState(false);
  const [scenario, setScenario] = useState<Scenario | null>(null);
  const [risk, setRisk] = useState<RiskInfo | null>(null);
  const [baselineForecast, setBaselineForecast] = useState<WhatIf | null>(null);
  const [recommendation, setRecommendation] = useState<Recommendation | null>(null);
  const [comparison, setComparison] = useState<Comparison | null>(null);
  const [evaluation, setEvaluation] = useState<ExperimentRecord | null>(null);
  const [view, setView] = useState<ViewId>("risk");
  const [busy, setBusy] = useState<Busy | null>(null);
  const revealRef = useRef(revealGraph);
  useEffect(() => {
    revealRef.current = revealGraph;
  }, [revealGraph]);

  const loadEvaluation = useCallback(async () => {
    try {
      setEvaluation(await api<ExperimentRecord>("/api/evaluation/latest"));
    } catch {
      setEvaluation(null);
    }
  }, []);

  const refresh = useCallback(async () => {
    try {
      const [h, st] = await Promise.all([api<Health>("/api/health"), api<Status>("/api/status")]);
      setHealth(h);
      setStatus(st);
      setBackendError(null);
      if (!schema) setSchema(await api<SchemaInfo>("/api/schema"));
      if (st.twin_ready) {
        const [g, sc, rk] = await Promise.all([
          api<GraphData>(`/api/graph?reveal=${revealRef.current}`),
          api<Scenario>("/api/state").catch(() => null),
          api<RiskInfo>("/api/risk/current").catch(() => null),
        ]);
        setGraph(g);
        setScenario(sc);
        setRisk(rk);
        if (sc) {
          api<WhatIf>("/api/whatif", { method: "POST", json: { interventions: {}, n_paths: 400 } })
            .then(setBaselineForecast)
            .catch(() => setBaselineForecast(null));
        }
      } else {
        setGraph(null);
        setScenario(null);
        setRisk(null);
        setBaselineForecast(null);
      }
      loadEvaluation();
    } catch (e) {
      setBackendError(e instanceof ApiError ? e.message : String(e));
    }
  }, [schema, loadEvaluation]);

  useEffect(() => {
    const t = setTimeout(() => void refresh(), 0);
    return () => clearTimeout(t);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (status?.twin_ready) {
      api<GraphData>(`/api/graph?reveal=${revealGraph}`)
        .then(setGraph)
        .catch(() => undefined);
    }
  }, [revealGraph, status?.twin_ready]);

  const run = useCallback(
    async <T,>(label: string, fn: () => Promise<T>): Promise<T | undefined> => {
      setBusy({ label, progress: 0 });
      try {
        const out = await fn();
        return out;
      } catch (e) {
        toast.error(e instanceof ApiError ? e.message : String(e), { description: label + " failed" });
        return undefined;
      } finally {
        setBusy(null);
      }
    },
    [],
  );

  const runJob = useCallback(
    async (label: string, start: () => Promise<Job>): Promise<Job | undefined> => {
      setBusy({ label, progress: 0 });
      try {
        const job = await start();
        const done = await waitForJob(job, (j) => setBusy({ label: j.message ? `${label}: ${j.message}` : label, progress: j.progress }));
        await refresh();
        return done;
      } catch (e) {
        toast.error(e instanceof ApiError ? e.message : String(e), { description: label + " failed" });
        return undefined;
      } finally {
        setBusy(null);
      }
    },
    [refresh],
  );

  const loadDemo = useCallback(() => runJob("Loading demo system", () => api<Job>("/api/bootstrap", { method: "POST" })), [runJob]);

  const value = useMemo<Ctx>(
    () => ({
      health,
      backendError,
      schema,
      status,
      graph,
      revealGraph,
      setRevealGraph,
      scenario,
      risk,
      baselineForecast,
      recommendation,
      comparison,
      evaluation,
      view,
      setView,
      busy,
      refresh,
      run,
      runJob,
      setRecommendation,
      setComparison,
      loadEvaluation,
      loadDemo,
    }),
    [health, backendError, schema, status, graph, revealGraph, scenario, risk, baselineForecast, recommendation, comparison, evaluation, view, busy, refresh, run, runJob, loadEvaluation, loadDemo],
  );

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}
