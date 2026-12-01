"use client";

import type { ReactNode } from "react";
import { AlertTriangle, CircleAlert, CircleCheck, Info, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export function ViewHeader({ title, lead, actions }: { title: string; lead: string; actions?: ReactNode }) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4 pb-6">
      <div className="max-w-[62ch]">
        <h1 className="text-[1.75rem] font-semibold leading-tight tracking-tight text-balance">{title}</h1>
        <p className="mt-2 text-[0.95rem] text-muted-foreground text-pretty">{lead}</p>
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </header>
  );
}

export function Panel({ title, note, children, className, right }: { title?: string; note?: string; children: ReactNode; className?: string; right?: ReactNode }) {
  return (
    <section className={cn("rounded-lg border border-border bg-card", className)}>
      {title ? (
        <div className="flex items-start justify-between gap-4 border-b border-border px-5 py-3.5">
          <div>
            <h2 className="text-sm font-semibold">{title}</h2>
            {note ? <p className="mt-0.5 text-xs text-muted-foreground">{note}</p> : null}
          </div>
          {right}
        </div>
      ) : null}
      <div className="p-5">{children}</div>
    </section>
  );
}

export function EmptyState({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-start gap-3 rounded-lg border border-dashed border-border bg-surface px-6 py-10">
      <h2 className="text-base font-semibold">{title}</h2>
      <p className="max-w-[56ch] text-sm text-muted-foreground">{body}</p>
      {action}
    </div>
  );
}

export function Busy({ label, progress }: { label: string; progress?: number }) {
  return (
    <div role="status" className="flex items-center gap-3 rounded-lg border border-border bg-surface px-4 py-3 text-sm">
      <Loader2 className="size-4 animate-spin text-primary" aria-hidden />
      <span className="text-muted-foreground">{label}</span>
      {progress ? <span className="num ml-auto text-xs text-muted-foreground">{Math.round(progress * 100)}%</span> : null}
    </div>
  );
}

const SEV = {
  info: { icon: Info, cls: "border-border text-foreground", tone: "text-signal" },
  warning: { icon: AlertTriangle, cls: "border-warn/40 bg-warn/[0.06]", tone: "text-warn" },
  critical: { icon: CircleAlert, cls: "border-fail/50 bg-fail/[0.07]", tone: "text-fail" },
  ok: { icon: CircleCheck, cls: "border-ok/40 bg-ok/[0.06]", tone: "text-ok" },
} as const;

export function Notice({ severity, title, children }: { severity: keyof typeof SEV; title?: string; children: ReactNode }) {
  const s = SEV[severity];
  const Icon = s.icon;
  return (
    <div className={cn("flex gap-3 rounded-lg border px-4 py-3 text-sm", s.cls)}>
      <Icon className={cn("mt-0.5 size-4 shrink-0", s.tone)} aria-hidden />
      <div className="min-w-0">
        {title ? <p className="font-medium">{title}</p> : null}
        <div className="text-muted-foreground text-pretty">{children}</div>
      </div>
    </div>
  );
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-sm font-medium">{label}</span>
        {hint ? <span className="text-xs text-muted-foreground">{hint}</span> : null}
      </div>
      {children}
    </div>
  );
}

export function RequiresTwin({ onLoad, children, ready }: { ready: boolean; onLoad: () => void; children: ReactNode }) {
  if (ready) return <>{children}</>;
  return (
    <EmptyState
      title="No system loaded yet"
      body="This view needs a fitted causal model. Load the demonstration system, or generate and analyse your own data under Data and discovery."
      action={<Button onClick={onLoad}>Load demo system</Button>}
    />
  );
}

export function RiskBadge({ category }: { category: string }) {
  const cls =
    category === "critical" ? "bg-fail/15 text-fail border-fail/40" : category === "high" ? "bg-warn/15 text-warn border-warn/40" : category === "moderate" ? "bg-signal/15 text-signal border-signal/40" : "bg-ok/15 text-ok border-ok/40";
  return <span className={cn("rounded-md border px-2 py-0.5 text-xs font-medium", cls)}>{category}</span>;
}

export const fmt = (v: number, d = 1) => (Number.isFinite(v) ? v.toFixed(d) : "n/a");
