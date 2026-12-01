"use client";

import { useEffect, useRef } from "react";
import { Button } from "@/components/ui/button";
import { Busy } from "@/components/common";
import { useWorkspace } from "@/lib/workspace";

export function Launch({ onOwnData }: { onOwnData: () => void }) {
  const { loadDemo, busy, backendError, refresh } = useWorkspace();
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let effect: { destroy: () => void } | null = null;
    let cancelled = false;
    (async () => {
      const [{ default: NET }, THREE] = await Promise.all([import("vanta/dist/vanta.net.min"), import("three")]);
      if (cancelled || !host.current) return;
      effect = NET({
        el: host.current,
        THREE,
        mouseControls: false,
        touchControls: false,
        gyroControls: false,
        color: 0x93c3a0,
        backgroundColor: 0x0d110f,
        points: 9,
        maxDistance: 22,
        spacing: 19,
        showDots: true,
      });
    })().catch(() => undefined);
    return () => {
      cancelled = true;
      effect?.destroy();
    };
  }, []);

  return (
    <div className="relative isolate min-h-screen overflow-hidden bg-background">
      <div ref={host} className="absolute inset-0 -z-10 opacity-60" aria-hidden />
      <div className="absolute inset-0 -z-10 bg-[linear-gradient(90deg,var(--background)_8%,rgba(13,17,15,0.55)_55%,rgba(13,17,15,0.1)_100%)]" aria-hidden />
      <main className="mx-auto flex min-h-screen max-w-6xl flex-col justify-center px-8 py-16">
        <p className="mb-8 text-sm text-muted-foreground">CausalTwin-Verified</p>
        <h1 className="max-w-[16ch] text-[clamp(2.6rem,6.2vw,5rem)] font-semibold leading-[1.02] tracking-[-0.03em] text-balance">Find why it is failing. Prove the fix.</h1>
        <p className="mt-6 max-w-[54ch] text-lg text-muted-foreground text-pretty">
          Correlation points at the sensor that moves with the failure. CausalTwin finds the smallest change that actually prevents it, then replays that change in a simulator whose true causal structure is hidden from the model.
        </p>
        <div className="mt-10 flex flex-wrap items-center gap-3">
          <Button
            size="lg"
            disabled={!!busy || !!backendError}
            onClick={() => loadDemo()}
          >
            Load demo system
          </Button>
          <Button size="lg" variant="outline" onClick={onOwnData}>
            Use my own data
          </Button>
        </div>
        <p className="mt-4 max-w-[60ch] text-sm text-muted-foreground">
          Generates 6,000 simulated sensor readings, runs causal discovery, and picks a failing scenario. It takes about a minute on a laptop CPU and needs no API keys.
        </p>
        <div className="mt-8 max-w-md space-y-3">
          {busy ? <Busy label={busy.label} progress={busy.progress} /> : null}
          {backendError ? (
            <div className="rounded-lg border border-fail/50 bg-fail/[0.07] p-4 text-sm">
              <p className="font-medium">The backend is not reachable</p>
              <p className="mt-1 text-muted-foreground">{backendError}</p>
              <Button className="mt-3" size="sm" variant="outline" onClick={() => refresh()}>
                Retry connection
              </Button>
            </div>
          ) : null}
        </div>
      </main>
    </div>
  );
}
