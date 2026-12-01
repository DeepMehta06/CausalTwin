"use client";

import { Area, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export interface Series {
  key: string;
  label: string;
  color: string;
  data: number[];
  dashed?: boolean;
  width?: number;
}
export interface Band {
  key: string;
  lo: number[];
  hi: number[];
  color: string;
}

export function FailureTrace({ series, bands = [], threshold, height = 300 }: { series: Series[]; bands?: Band[]; threshold: number; height?: number }) {
  const n = Math.max(...series.map((s) => s.data.length), ...bands.map((b) => b.lo.length));
  const rows = Array.from({ length: n }, (_, i) => {
    const row: Record<string, number | number[]> = { t: i + 1 };
    series.forEach((s) => (row[s.key] = s.data[i]));
    bands.forEach((b) => (row[`${b.key}_band`] = [b.lo[i], b.hi[i]]));
    return row;
  });
  const all = [...series.flatMap((s) => s.data), ...bands.flatMap((b) => [...b.lo, ...b.hi]), threshold];
  const lo = Math.floor(Math.min(...all) - 1);
  const hi = Math.ceil(Math.max(...all) + 1);
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={rows} margin={{ top: 8, right: 16, bottom: 4, left: 0 }}>
          <CartesianGrid stroke="#222c25" vertical={false} />
          <XAxis dataKey="t" stroke="#6f7d73" tickLine={false} axisLine={{ stroke: "#26312a" }} tick={{ fontSize: 12 }} label={{ value: "steps ahead", position: "insideBottomRight", offset: -2, fill: "#6f7d73", fontSize: 12 }} />
          <YAxis domain={[lo, hi]} stroke="#6f7d73" tickLine={false} axisLine={false} tick={{ fontSize: 12 }} width={40} />
          <Tooltip
            contentStyle={{ background: "#161d18", border: "1px solid #2c382f", borderRadius: 8, fontSize: 12 }}
            labelFormatter={(t) => `Step ${t}`}
            formatter={(v, name) => (Array.isArray(v) ? [`${Number(v[0]).toFixed(1)} to ${Number(v[1]).toFixed(1)}`, String(name)] : [Number(v).toFixed(1), String(name)])}
          />
          <ReferenceLine y={threshold} stroke="#e8715f" strokeDasharray="5 4" label={{ value: "failure threshold", position: "insideTopLeft", fill: "#e8715f", fontSize: 12 }} />
          {bands.map((b) => (
            <Area key={b.key} dataKey={`${b.key}_band`} name={`${b.key} (10th to 90th percentile)`} stroke="none" fill={b.color} fillOpacity={0.14} isAnimationActive={false} />
          ))}
          {series.map((s) => (
            <Line key={s.key} dataKey={s.key} name={s.label} stroke={s.color} strokeWidth={s.width ?? 2} strokeDasharray={s.dashed ? "6 4" : undefined} dot={false} isAnimationActive={false} />
          ))}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Legend({ items }: { items: { label: string; color: string; dashed?: boolean }[] }) {
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-1.5 text-xs text-muted-foreground">
      {items.map((i) => (
        <li key={i.label} className="flex items-center gap-2">
          <svg width="22" height="8" aria-hidden>
            <line x1="0" y1="4" x2="22" y2="4" stroke={i.color} strokeWidth="2" strokeDasharray={i.dashed ? "5 3" : undefined} />
          </svg>
          {i.label}
        </li>
      ))}
    </ul>
  );
}
