"use client";

import { useState } from "react";
import { Toaster } from "@/components/ui/sonner";
import { Launch } from "@/components/Launch";
import { Shell } from "@/components/Shell";
import { WorkspaceProvider, useWorkspace } from "@/lib/workspace";

function App() {
  const { status, backendError, health, setView } = useWorkspace();
  const [skipLaunch, setSkipLaunch] = useState(false);
  const showLaunch = !skipLaunch && !status?.twin_ready;
  if (!health && !backendError) return <div className="min-h-screen bg-background" aria-busy />;
  return showLaunch ? (
    <Launch
      onOwnData={() => {
        setView("data");
        setSkipLaunch(true);
      }}
    />
  ) : (
    <Shell />
  );
}

export default function Page() {
  return (
    <WorkspaceProvider>
      <App />
      <Toaster theme="dark" position="bottom-right" />
    </WorkspaceProvider>
  );
}
