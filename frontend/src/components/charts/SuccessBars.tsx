"use client";

import { Bar, BarChart, CartesianGrid, Cell, ErrorBar, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { METHODS, METHOD_LABEL, pct, type EvalBlock } from "@/lib/types";

const COLORS: Record<string, string> = { causaltwin: "#93c3a0", correlation: "#e8715f", shap: "#7aa6c9", random: "#6f7d73", oracle: "#e0b252" };

export function SuccessBars({ block, height = 280 }: { block: EvalBlock; height?: number }) {
  const rows = METHODS.map((m) => {
    const a = block[m];
    const v = a.success_rate ?? 0;
    return { key: m, name: METHOD_LABEL[m], value: v, err: [v - (a.success_ci95[0] ?? v), (a.success_ci95[1] ?? v) - v] };
  });
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={{ top: 12, right: 12, bottom: 4, left: 0 }}>
          <CartesianGrid stroke="#222c25" vertical={false} />
          <XAxis dataKey="name" stroke="#6f7d73" tickLine={false} axisLine={{ stroke: "#26312a" }} tick={{ fontSize: 12 }} />
          <YAxis domain={[0, 1]} stroke="#6f7d73" tickLine={false} axisLine={false} width={42} tick={{ fontSize: 12 }} tickFormatter={(v) => `${Math.round(v * 100)}%`} />
          <Tooltip cursor={{ fill: "#ffffff08" }} contentStyle={{ background: "#161d18", border: "1px solid #2c382f", borderRadius: 8, fontSize: 12 }} formatter={(v) => pct(Number(v), 1)} />
          <Bar dataKey="value" name="Failure avoided" radius={[3, 3, 0, 0]} isAnimationActive={false}>
            {rows.map((r) => (
              <Cell key={r.key} fill={COLORS[r.key]} />
            ))}
            <ErrorBar dataKey="err" stroke="#e3e9e4" strokeWidth={1.5} width={6} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
