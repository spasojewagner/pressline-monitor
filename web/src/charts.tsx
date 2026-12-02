import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { DieHistory, Loss, Shift } from "./types";
import { label } from "./components";

export function TrendChart({ rows }: { rows: Shift[] }) {
  return (
    <div className="chart" role="img" aria-label="OEE trend by shift">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart
          data={rows.map((r) => ({
            ...r,
            date: `${r.day.slice(5)} ${r.shift}`,
            oeePct: +(r.oee * 100).toFixed(1),
          }))}
          margin={{ top: 12, right: 16, bottom: 8, left: -24 }}
        >
          <CartesianGrid
            strokeDasharray="3 3"
            vertical={false}
            stroke="#e4e9e7"
          />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 12 }}
            minTickGap={48}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            domain={[0, 100]}
            tick={{ fontSize: 12 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip />
          <ReferenceLine
            y={85}
            stroke="#b2a26a"
            strokeDasharray="5 5"
            label={{
              value: "85% target",
              position: "insideTopRight",
              fill: "#796b3e",
              fontSize: 12,
            }}
          />
          <Line
            type="monotone"
            dataKey="oeePct"
            name="OEE %"
            stroke="#177b69"
            strokeWidth={2.5}
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
export function ParetoChart({
  rows,
  unit = "min",
}: {
  rows: Loss[];
  unit?: string;
}) {
  return (
    <div
      className="chart compact"
      role="img"
      aria-label={`Losses by cause in ${unit}`}
    >
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={rows.map((r) => ({
            name: label(r.reason),
            value: Math.round(unit === "min" ? r.value / 60 : r.value),
          }))}
          layout="vertical"
          margin={{ top: 8, right: 24, bottom: 4, left: 10 }}
        >
          <CartesianGrid
            strokeDasharray="3 3"
            horizontal={false}
            stroke="#e4e9e7"
          />
          <XAxis
            type="number"
            tick={{ fontSize: 12 }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            type="category"
            dataKey="name"
            width={128}
            tick={{ fontSize: 12 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip formatter={(value) => `${value} ${unit}`} />
          <Bar
            dataKey="value"
            name={unit}
            fill={unit === "min" ? "#2d7568" : "#bb8c42"}
            radius={[0, 4, 4, 0]}
            maxBarSize={20}
            isAnimationActive={false}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
export function WearChart({ history }: { history: DieHistory }) {
  return (
    <div className="chart" role="img" aria-label="Vibration history">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={history.samples} margin={{ left: -20, right: 24 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="timestamp"
            tickFormatter={(s) => s.slice(5, 10)}
            minTickGap={60}
            tick={{ fontSize: 12 }}
          />
          <YAxis tick={{ fontSize: 12 }} />
          <Tooltip labelFormatter={(s) => String(s)} />
          <Line
            dataKey="vibration_mm_s"
            name="Vibration mm/s"
            stroke="#177b69"
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
