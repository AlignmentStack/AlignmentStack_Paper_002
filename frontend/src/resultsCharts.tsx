// Charts for the Results page (Recharts). Each draws numbers copied from the exported results file: a dot for
// the estimate and a line for its 95% cluster-bootstrap interval. Every chart has a table under it on the page.
import {
  Bar, BarChart, CartesianGrid, Cell, ErrorBar, LabelList, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart,
  Tooltip, XAxis, YAxis,
} from "recharts";
import { AXIS, GRID, INK, INK_2, SURFACE } from "./theme";

// Paper 002's conditions (not Paper 001's letters in theme.ts): categorical slots 1-3, validated all-pairs
export const P2_COLOR: Record<string, string> = { A: "#257de0", B: "#f47230", F: "#00b894" };

const axisProps = { stroke: AXIS, tick: { fill: INK_2, fontSize: 12 }, tickLine: false };

export interface IntervalRow {
  key: string;
  name: string; // the row's axis label
  est: number | null; // already in display units (e.g. percent)
  lo?: number | null;
  hi?: number | null;
  color: string;
  text: string; // the direct label, also the tooltip
  size?: number;
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyProps = any;

export function IntervalChart({ rows, domain, xLabel, zero = false, margin, height, ticks }: {
  rows: IntervalRow[];
  domain: [number, number];
  ticks?: number[];
  xLabel: string;
  zero?: boolean;
  margin?: { x: number; label: string } | null;
  height?: number;
}) {
  if (!rows.length) return <p className="muted">Not in this run.</p>;
  const data = rows.map((r, i) => ({
    ...r, y: i, x: r.est,
    err: r.est === null || r.lo === null || r.lo === undefined || r.hi === null || r.hi === undefined
      ? [0, 0] : [r.est - r.lo, r.hi - r.est],
  }));
  const colors = [...new Set(rows.map((r) => r.color))];
  // a label near either edge is anchored inward, so it is never cut off
  const anchor = (x: number) => {
    const t = (x - domain[0]) / (domain[1] - domain[0]);
    return t < 0.25 ? "start" : t > 0.75 ? "end" : "middle";
  };
  return (
    <ResponsiveContainer width="100%" height={height ?? 64 + rows.length * 42}>
      <ScatterChart margin={{ top: 8, right: 24, bottom: 24, left: 8 }}>
        <CartesianGrid stroke={GRID} horizontal={false} />
        <XAxis type="number" dataKey="x" domain={domain} allowDataOverflow ticks={ticks} {...axisProps}
          label={{ value: xLabel, position: "insideBottom", offset: -14, fill: INK_2, fontSize: 12 }} />
        <YAxis type="number" dataKey="y" reversed domain={[-0.6, rows.length - 0.4]} ticks={rows.map((_, i) => i)}
          width={230} {...axisProps} tick={{ fill: INK_2, fontSize: 11 }}
          tickFormatter={(i: number) => rows[i]?.name ?? ""} />
        {zero && <ReferenceLine x={0} stroke={INK_2} />}
        {margin && <ReferenceLine x={margin.x} stroke={INK_2} strokeDasharray="4 4"
          label={{ value: margin.label, position: "insideTopLeft", fill: INK_2, fontSize: 11 }} />}
        <Tooltip cursor={false} content={(p: AnyProps) => {
          const d = p.active && p.payload?.[0]?.payload;
          return d ? <div className="tip"><b>{d.text}</b><div className="muted">{d.name}</div></div> : null;
        }} />
        {colors.map((c) => (
          <Scatter key={c} data={data.filter((d) => d.color === c && d.x !== null)} fill={c} stroke={SURFACE}
            strokeWidth={1.5} isAnimationActive={false}
            shape={(props: AnyProps) => (
              <g>
                <circle cx={props.cx} cy={props.cy} r={props.payload.size ?? 6} fill={c} stroke={SURFACE} strokeWidth={1.5} />
                {/* the direct label, above the dot so it never sits on the interval line, and never wrapped */}
                <text x={props.cx} y={props.cy - (props.payload.size ?? 6) - 6} fill={INK}
                  textAnchor={anchor(props.payload.x)}
                  fontSize={11} style={{ whiteSpace: "pre" }}>{props.payload.text}</text>
              </g>
            )}>
            <ErrorBar dataKey="err" direction="x" width={0} stroke={c} strokeWidth={2.5} />
          </Scatter>
        ))}
      </ScatterChart>
    </ResponsiveContainer>
  );
}

export function ConditionBars({ rows, xLabel, format }: {
  rows: { condition: string; value: number }[];
  xLabel: string;
  format: (v: number) => string;
}) {
  const max = Math.max(0, ...rows.map((r) => r.value));
  return (
    <ResponsiveContainer width="100%" height={70 + rows.length * 40}>
      <BarChart data={rows.map((r) => ({ ...r, label: format(r.value) }))} layout="vertical"
        margin={{ top: 8, right: 64, bottom: 24, left: 8 }}>
        <CartesianGrid stroke={GRID} horizontal={false} />
        <XAxis type="number" domain={[0, max > 0 ? max * 1.15 : 1]} {...axisProps} tickFormatter={(v: number) => format(v)}
          label={{ value: xLabel, position: "insideBottom", offset: -14, fill: INK_2, fontSize: 12 }} />
        <YAxis type="category" dataKey="condition" width={40} {...axisProps} />
        <Tooltip cursor={{ fill: "rgba(11,11,11,0.04)" }} content={(p: AnyProps) => {
          const d = p.active && p.payload?.[0]?.payload;
          return d ? <div className="tip"><b>{d.label}</b><div className="muted">{d.condition}</div></div> : null;
        }} />
        <Bar dataKey="value" radius={[0, 4, 4, 0]} isAnimationActive={false} maxBarSize={26} stroke={SURFACE}
          strokeWidth={2}>
          {rows.map((r) => <Cell key={r.condition} fill={P2_COLOR[r.condition] ?? INK} />)}
          <LabelList dataKey="label" position="right" fill={INK} fontSize={11} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
