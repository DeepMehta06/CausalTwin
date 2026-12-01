export interface LayoutEdge {
  source: string;
  target: string;
}

export function layoutGraph(names: string[], edges: LayoutEdge[], failure: string) {
  const cross = edges.filter((e) => e.source !== e.target);
  const out = new Map<string, string[]>(names.map((n) => [n, []]));
  cross.forEach((e) => out.get(e.source)?.push(e.target));
  const state = new Map<string, number>();
  const back = new Set<string>();
  const visit = (n: string) => {
    state.set(n, 1);
    for (const m of out.get(n) ?? []) {
      if (state.get(m) === 1) back.add(`${n}>${m}`);
      else if (!state.get(m)) visit(m);
    }
    state.set(n, 2);
  };
  const indeg = new Map<string, number>(names.map((n) => [n, 0]));
  cross.forEach((e) => indeg.set(e.target, (indeg.get(e.target) ?? 0) + 1));
  names.filter((n) => (indeg.get(n) ?? 0) === 0).forEach((n) => !state.get(n) && visit(n));
  names.forEach((n) => !state.get(n) && visit(n));
  const dag = cross.filter((e) => !back.has(`${e.source}>${e.target}`));
  const layer = new Map<string, number>(names.map((n) => [n, 0]));
  for (let i = 0; i < names.length; i++) {
    let changed = false;
    dag.forEach((e) => {
      const l = (layer.get(e.source) ?? 0) + 1;
      if (l > (layer.get(e.target) ?? 0)) {
        layer.set(e.target, l);
        changed = true;
      }
    });
    if (!changed) break;
  }
  const maxLayer = Math.max(...[...layer.entries()].filter(([n]) => n !== failure).map(([, l]) => l), 0);
  layer.set(failure, maxLayer + 1);
  const columns = new Map<number, string[]>();
  names.forEach((n) => columns.set(layer.get(n) ?? 0, [...(columns.get(layer.get(n) ?? 0) ?? []), n]));
  const pos = new Map<string, { x: number; y: number }>();
  const GAP_X = 240;
  const GAP_Y = 78;
  [...columns.keys()]
    .sort((a, b) => a - b)
    .forEach((l) => {
      const col = columns.get(l)!;
      const bary = (n: string) => {
        const ps = dag.filter((e) => e.target === n && pos.has(e.source)).map((e) => pos.get(e.source)!.y);
        return ps.length ? ps.reduce((a, b) => a + b, 0) / ps.length : 0;
      };
      col.sort((a, b) => bary(a) - bary(b) || a.localeCompare(b));
      const h = (col.length - 1) * GAP_Y;
      col.forEach((n, i) => pos.set(n, { x: l * GAP_X, y: i * GAP_Y - h / 2 }));
    });
  return { pos, back, layer };
}

export function ancestorsOf(target: string, edges: LayoutEdge[]): Set<string> {
  const into = new Map<string, string[]>();
  edges.filter((e) => e.source !== e.target).forEach((e) => into.set(e.target, [...(into.get(e.target) ?? []), e.source]));
  const seen = new Set<string>();
  const stack = [target];
  while (stack.length) {
    const n = stack.pop()!;
    for (const p of into.get(n) ?? []) {
      if (!seen.has(p)) {
        seen.add(p);
        stack.push(p);
      }
    }
  }
  return seen;
}
