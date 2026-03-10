import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

interface Props {
  data: { date: string; balance: number }[];
}

const fmt = (v: number) =>
  new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(
    v,
  );

export default function BalanceLineChart({ data }: Props) {
  if (data.length === 0) {
    return (
      <div className="h-full w-full flex items-center justify-center text-sm text-zinc-500">
        Sem dados de saldo
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height="100%">
      <LineChart
        data={data}
        margin={{ top: 10, right: 10, left: 0, bottom: 0 }}
      >
        <CartesianGrid
          strokeDasharray="3 3"
          vertical={false}
          stroke="#27272a"
        />
        <XAxis
          dataKey="date"
          axisLine={false}
          tickLine={false}
          tick={{ fontSize: 12, fill: "#71717a" }}
          dy={10}
        />
        <YAxis
          axisLine={false}
          tickLine={false}
          tick={{ fontSize: 12, fill: "#71717a" }}
          tickFormatter={(val) => `R$ ${val}`}
          width={80}
        />
        <Tooltip
          content={({ active, payload, label }) => {
            if (active && payload && payload.length) {
              return (
                <div className="bg-zinc-800/90 backdrop-blur-sm border border-zinc-700/50 p-3 rounded-xl shadow-xl shadow-black/50">
                  <p className="text-zinc-400 text-xs mb-1 font-medium">
                    {label}
                  </p>
                  <p className="text-zinc-100 font-semibold text-sm tabular-nums">
                    {fmt(payload[0].value as number)}
                  </p>
                </div>
              );
            }
            return null;
          }}
          cursor={{ stroke: "#3f3f46", strokeWidth: 1, strokeDasharray: "4 4" }}
        />
        <Line
          type="monotone"
          dataKey="balance"
          stroke="#10b981"
          strokeWidth={3}
          dot={false}
          activeDot={{
            r: 5,
            fill: "#10b981",
            stroke: "#18181b",
            strokeWidth: 3,
          }}
          animationDuration={1000}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
