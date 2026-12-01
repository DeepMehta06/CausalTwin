"use client";

import { CartesianGrid, ComposedChart, Line, ResponsiveContainer, Scatter, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import type { Reliability } from "@/lib/types";

export function ReliabilityChart({ series, height = 260 }: { series: { label: string; color: string; bins: Reliability[] }[]; height?: number }) {
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart margin={{ top: 8, right: 12, bottom: 18, left: 0 }}>
          <CartesianGrid stroke="#222c25" />
          <XAxis type="number" dataKey="mean_pred" domain={[0, 1]} stroke="#6f7d73" tickLine={false} tick={{ fontSize: 12 }} tickFormatter={(v) => `${Math.round(v * 100)}%`} label={{ value: "predicted probability", position: "insideBottom", offset: -10, fill: "#6f7d73", fontSize: 12 }} />
          <YAxis type="number" dataKey="observed" domain={[0, 1]} stroke="#6f7d73" tickLine={false} tick={{ fontSize: 12 }} width={42} tickFormatter={(v) => `${Math.round(v * 100)}%`} />
          <ZAxis range={[48, 48]} />
          <Tooltip contentStyle={{ background: "#161d18", border: "1px solid #2c382f", borderRadius: 8, fontSize: 12 }} formatter={(v) => `${(Number(v) * 100).toFixed(0)}%`} />
          <Line data={[{ mean_pred: 0, observed: 0 }, { mean_pred: 1, observed: 1 }]} dataKey="observed" stroke="#56635a" strokeDasharray="4 4" dot={false} isAnimationActive={false} legendType="none" name="perfect calibration" />
          {series.map((s) => (
            <Scatter key={s.label} name={s.label} data={s.bins} fill={s.color} line={{ stroke: s.color, strokeWidth: 1.5 }} isAnimationActive={false} />
          ))}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
