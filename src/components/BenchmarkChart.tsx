import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export interface BenchmarkPoint {
  coverage: number;
  ours: number;
  oursNoPrior: number;
  criticalityOnly: number;
  scanFlag: number;
}

/**
 * Placeholder curve anchored to the v2 plan's 40% evidence-coverage numbers
 * (Ours 0.642, Ours no prior 0.614, Criticality only 0.500, Scan flag 0.302).
 * Replace with teammate B's generated benchmark JSON when ready.
 */
export const BENCHMARK_CURVE: BenchmarkPoint[] = [
  { coverage: 0, ours: 0.5, oursNoPrior: 0.33, criticalityOnly: 0.5, scanFlag: 0.25 },
  { coverage: 20, ours: 0.58, oursNoPrior: 0.5, criticalityOnly: 0.5, scanFlag: 0.28 },
  { coverage: 40, ours: 0.642, oursNoPrior: 0.614, criticalityOnly: 0.5, scanFlag: 0.302 },
  { coverage: 60, ours: 0.72, oursNoPrior: 0.7, criticalityOnly: 0.5, scanFlag: 0.32 },
  { coverage: 80, ours: 0.81, oursNoPrior: 0.79, criticalityOnly: 0.5, scanFlag: 0.33 },
  { coverage: 100, ours: 0.89, oursNoPrior: 0.88, criticalityOnly: 0.5, scanFlag: 0.34 },
];

export default function BenchmarkChart({ data }: { data?: BenchmarkPoint[] }) {
  const chartData = data && data.length > 0 ? data : BENCHMARK_CURVE;
  return (
    <div className="h-[300px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={chartData} margin={{ top: 12, right: 16, left: 0, bottom: 8 }}>
          <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
          <XAxis
            dataKey="coverage"
            tickFormatter={(v: number) => `${v}%`}
            stroke="var(--muted-foreground)"
            fontSize={12}
            label={{
              value: "Partner evidence coverage (%)",
              position: "insideBottom",
              offset: -4,
              fill: "var(--muted-foreground)",
              fontSize: 12,
            }}
          />
          <YAxis
            domain={[0, 1]}
            tickFormatter={(v: number) => `${Math.round(v * 100)}%`}
            stroke="var(--muted-foreground)"
            fontSize={12}
            width={44}
          />
          <Tooltip
            formatter={(value) => `${Math.round(Number(value) * 100)}%`}
            labelFormatter={(label) => `${label}% evidence coverage`}
            contentStyle={{
              backgroundColor: "var(--card)",
              borderColor: "var(--border)",
              borderRadius: "6px",
              color: "var(--foreground)",
              fontSize: "13px",
            }}
          />
          <Legend wrapperStyle={{ fontSize: "12px", paddingTop: "8px" }} />
          <ReferenceLine
            x={40}
            stroke="var(--muted-foreground)"
            strokeDasharray="4 4"
            label={{
              value: "40% plan anchor",
              position: "top",
              fill: "var(--muted-foreground)",
              fontSize: 11,
            }}
          />
          <Line
            type="monotone"
            dataKey="ours"
            name="Our method"
            stroke="var(--risk-low)"
            strokeWidth={2.5}
            dot={{ r: 3 }}
            activeDot={{ r: 5 }}
          />
          <Line
            type="monotone"
            dataKey="oursNoPrior"
            name="Ours (no prior)"
            stroke="var(--primary)"
            strokeWidth={2}
            strokeDasharray="5 3"
            dot={{ r: 2.5 }}
          />
          <Line
            type="monotone"
            dataKey="criticalityOnly"
            name="Criticality only"
            stroke="var(--muted-foreground)"
            strokeWidth={1.75}
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="scanFlag"
            name="Scan flag baseline"
            stroke="var(--risk-high)"
            strokeWidth={1.75}
            dot={{ r: 2.5 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
