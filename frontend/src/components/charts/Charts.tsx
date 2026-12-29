import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import type { SeriesPoint } from "../../lib/types";

const AXIS = { fontSize: 12, fill: "#5d6370", fontFamily: "Atkinson Hyperlegible, sans-serif" };

function shortDate(iso: string) {
  return new Date(iso + "T00:00:00").toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

/** Daily activity as highlighter-yellow bars on ruled paper. */
export function ActivityChart({ data, label, height = 200 }: { data: SeriesPoint[]; label: string; height?: number }) {
  const total = data.reduce((sum, d) => sum + d.value, 0);
  return (
    <figure aria-label={`${label}: ${total} in total`}>
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 8, right: 4, left: -24, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="#d6dad1" />
            <XAxis
              dataKey="date"
              tickFormatter={shortDate}
              tick={AXIS}
              tickLine={false}
              axisLine={{ stroke: "#b9beb3" }}
              interval="preserveStartEnd"
              minTickGap={24}
            />
            <YAxis allowDecimals={false} tick={AXIS} tickLine={false} axisLine={false} />
            <Tooltip
              cursor={{ fill: "rgba(27,37,80,0.06)" }}
              labelFormatter={(value) => shortDate(String(value))}
              formatter={(value) => [String(value), label]}
              contentStyle={{ border: "1px solid #b9beb3", borderRadius: 3, fontSize: 13 }}
              itemStyle={{ color: "#1b2550", fontWeight: 700 }}
              labelStyle={{ color: "#5d6370" }}
            />
            <Bar
              dataKey="value"
              fill="#ffe45c"
              stroke="#e3c21a"
              radius={[2, 2, 0, 0]}
              maxBarSize={28}
              isAnimationActive={false}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="sr-only">
        {label}. {total} in total over {data.length} days.
      </figcaption>
    </figure>
  );
}

/** Horizontal bars for small categorical breakdowns. */
export function CategoryBars({
  data,
  labelKey,
  valueKey = "value",
  suffix = "",
  max,
}: {
  data: Record<string, string | number>[];
  labelKey: string;
  valueKey?: string;
  suffix?: string;
  max?: number;
}) {
  const top = max ?? Math.max(1, ...data.map((d) => Number(d[valueKey])));
  return (
    <ul className="flex flex-col gap-3">
      {data.map((row) => {
        const value = Number(row[valueKey]);
        return (
          <li key={String(row[labelKey])} className="grid grid-cols-[minmax(0,10rem)_1fr_3.5rem] items-center gap-3">
            <span className="truncate text-sm text-text" title={String(row[labelKey])}>
              {row[labelKey]}
            </span>
            <span className="h-3 bg-desk">
              <span
                className="block h-full bg-ink"
                style={{ width: `${(value / top) * 100}%`, minWidth: value ? 2 : 0 }}
              />
            </span>
            <span className="text-right text-sm font-bold tabular-nums text-ink">
              {value}
              {suffix}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
