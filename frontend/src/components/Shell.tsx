"use client";

import { useEffect, useRef } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useGSAP } from "@gsap/react";
import Lenis from "lenis";
import { Database, FlaskConical, GitBranch, Gauge, ShieldCheck, SlidersHorizontal, Target, TriangleAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { RiskBadge } from "@/components/common";
import { DataView } from "@/components/views/DataView";
import { GraphView } from "@/components/views/GraphView";
import { RiskView } from "@/components/views/RiskView";
import { WhatIfView } from "@/components/views/WhatIfView";
import { RecommendView } from "@/components/views/RecommendView";
import { VerifyView } from "@/components/views/VerifyView";
import { EvaluationView } from "@/components/views/EvaluationView";
import { LimitsView } from "@/components/views/LimitsView";
import { useWorkspace, type ViewId } from "@/lib/workspace";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import { pct } from "@/lib/types";

gsap.registerPlugin(ScrollTrigger, useGSAP);

const STEPS: { id: ViewId; label: string; icon: typeof Database }[] = [
  { id: "data", label: "Data and discovery", icon: Database },
  { id: "graph", label: "Causal graph", icon: GitBranch },
  { id: "risk", label: "Failure risk", icon: Gauge },
  { id: "whatif", label: "What-if simulator", icon: SlidersHorizontal },
  { id: "recommend", label: "Recommendation", icon: Target },
  { id: "verify", label: "Verification", icon: ShieldCheck },
  { id: "evaluation", label: "Evaluation", icon: FlaskConical },
];

const CONF_TONE: Record<string, string> = {
  no_confounding_detected: "text-ok",
  insufficient_observations: "text-warn",
  uncertain_causal_structure: "text-warn",
  potential_hidden_confounding: "text-warn",
  intervention_not_reliably_identifiable: "text-fail",
};
const CONF_LABEL: Record<string, string> = {
  no_confounding_detected: "No confounding detected",
  insufficient_observations: "Insufficient observations",
  uncertain_causal_structure: "Uncertain structure",
  potential_hidden_confounding: "Possible hidden confounding",
  intervention_not_reliably_identifiable: "Not reliably identifiable",
};

export function Shell() {
  const { view, setView, status, risk, scenario, health, graph } = useWorkspace();
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const lenis = new Lenis({ lerp: 0.12, wheelMultiplier: 0.9 });
    lenis.on("scroll", ScrollTrigger.update);
    const tick = (t: number) => lenis.raf(t * 1000);
    gsap.ticker.add(tick);
    gsap.ticker.lagSmoothing(0);
    return () => {
      gsap.ticker.remove(tick);
      lenis.destroy();
    };
  }, []);

  useGSAP(
    () => {
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
      const tl = gsap.timeline({ defaults: { ease: "expo.out" } });
      tl.from("[data-rail-item]", { x: -14, opacity: 0, duration: 0.7, stagger: 0.05, clearProps: "all" }).from("[data-status]", { y: -8, opacity: 0, duration: 0.6, stagger: 0.04, clearProps: "all" }, 0.1);
    },
    { scope: root },
  );

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [view]);

  const done: Record<ViewId, boolean> = {
    data: !!status?.dataset,
    graph: !!status?.twin_ready,
    risk: !!status?.twin_ready,
    whatif: !!status?.twin_ready,
    recommend: !!status?.has_recommendation,
    verify: false,
    evaluation: false,
    limits: false,
  };
  const conf = status?.confidence_primary ?? null;

  return (
    <div ref={root} className="min-h-screen lg:grid lg:grid-cols-[256px_1fr]">
      <aside className="border-b border-sidebar-border bg-sidebar lg:sticky lg:top-0 lg:h-screen lg:border-b-0 lg:border-r">
        <div className="flex h-full flex-col px-4 py-5">
          <p data-rail-item className="px-2 pb-4 text-[0.95rem] font-semibold tracking-tight">CausalTwin-Verified</p>
          <nav aria-label="Workflow" className="flex gap-1 overflow-x-auto lg:flex-col lg:overflow-visible">
            {STEPS.map((s, i) => {
              const Icon = s.icon;
              const active = view === s.id;
              return (
                <button
                  key={s.id}
                  data-rail-item
                  type="button"
                  onClick={() => setView(s.id)}
                  aria-current={active ? "page" : undefined}
                  className={cn("flex shrink-0 items-center gap-3 rounded-md px-2.5 py-2 text-left text-sm transition-colors", active ? "bg-sidebar-accent text-foreground" : "text-muted-foreground hover:bg-sidebar-accent/60 hover:text-foreground")}
                >
                  <span className={cn("num flex size-5 items-center justify-center rounded-full border text-[0.65rem]", done[s.id] ? "border-primary/60 text-primary" : "border-border")}>{i + 1}</span>
                  <Icon className="size-4 shrink-0" aria-hidden />
                  <span className="whitespace-nowrap">{s.label}</span>
                </button>
              );
            })}
            <button
              type="button"
              onClick={() => setView("limits")}
              aria-current={view === "limits" ? "page" : undefined}
              className={cn("flex shrink-0 items-center gap-3 rounded-md px-2.5 py-2 text-left text-sm transition-colors lg:hidden", view === "limits" ? "bg-sidebar-accent text-foreground" : "text-muted-foreground hover:text-foreground")}
            >
              <TriangleAlert className="size-4" aria-hidden />
              <span className="whitespace-nowrap">Limits and confidence</span>
            </button>
          </nav>
          <div className="mt-auto hidden pt-6 lg:block">
            <button
              data-rail-item
              type="button"
              onClick={() => setView("limits")}
              aria-current={view === "limits" ? "page" : undefined}
              className={cn("flex w-full items-center gap-3 rounded-md px-2.5 py-2 text-left text-sm transition-colors", view === "limits" ? "bg-sidebar-accent text-foreground" : "text-muted-foreground hover:bg-sidebar-accent/60 hover:text-foreground")}
            >
              <TriangleAlert className="ml-0.5 size-4" aria-hidden />
              <span>Limits and confidence</span>
            </button>
            <Button
              variant="ghost"
              size="sm"
              className="mt-2 w-full justify-start text-muted-foreground"
              onClick={async () => {
                if (confirm("Reset the demonstration environment? Stored datasets, models and experiments are deleted.")) {
                  await api("/api/reset", { method: "POST" });
                  window.location.reload();
                }
              }}
            >
              Reset environment
            </Button>
          </div>
        </div>
      </aside>

      <div className="min-w-0">
        <div className="sticky top-0 z-20 border-b border-border bg-background/90 backdrop-blur-sm">
          <div className="mx-auto flex max-w-[1320px] flex-wrap items-center gap-x-6 gap-y-1 px-6 py-2.5 text-xs text-muted-foreground">
            <span data-status className="flex items-center gap-2"><span className={cn("size-1.5 rounded-full", health ? "bg-ok" : "bg-fail")} aria-hidden />Backend {health ? "connected" : "offline"}</span>
            {scenario ? <span data-status>Regime <span className="ident text-foreground">{scenario.regime}</span></span> : null}
            {risk ? <span data-status className="flex items-center gap-2">Failure risk <span className="num text-foreground">{pct(risk.classifier_probability)}</span><RiskBadge category={risk.category} /></span> : null}
            {status?.dataset ? <span data-status>Observations <span className="num text-foreground">{status.dataset.n_obs.toLocaleString()}</span></span> : null}
            {graph ? <span data-status>Edges <span className="num text-foreground">{graph.edges.filter((e) => e.source !== e.target).length}</span></span> : null}
            {conf ? (
              <button data-status type="button" onClick={() => setView("limits")} className={cn("ml-auto flex items-center gap-1.5 hover:underline", CONF_TONE[conf])}>
                <TriangleAlert className="size-3.5" aria-hidden />{CONF_LABEL[conf] ?? conf}
              </button>
            ) : null}
          </div>
        </div>
        <main className="mx-auto max-w-[1320px] px-6 py-8">
          {view === "data" ? <DataView /> : null}
          {view === "graph" ? <GraphView /> : null}
          {view === "risk" ? <RiskView /> : null}
          {view === "whatif" ? <WhatIfView /> : null}
          {view === "recommend" ? <RecommendView /> : null}
          {view === "verify" ? <VerifyView /> : null}
          {view === "evaluation" ? <EvaluationView /> : null}
          {view === "limits" ? <LimitsView /> : null}
        </main>
      </div>
    </div>
  );
}
