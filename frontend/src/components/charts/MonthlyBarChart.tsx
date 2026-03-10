import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

interface MonthlyBarChartProps {
  data: { month: string; income: number; expenses: number }[];
}

const fmt = (v: number) =>
  new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
    maximumFractionDigits: 0,
  }).format(v);

export default function MonthlyBarChart({ data }: MonthlyBarChartProps) {
  if (!data || data.length === 0) {
    return (
      <div className="h-full w-full flex items-center justify-center text-zinc-500 text-sm">
        Nenhum dado disponível.
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart
        data={data}
        margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
        barSize={12}
        barGap={4}
      >
        <CartesianGrid
          strokeDasharray="3 3"
          vertical={false}
          stroke="#27272a"
          opacity={0.5}
        />
        <XAxis
          dataKey="month"
          axisLine={false}
          tickLine={false}
          tick={{ fontSize: 12, fill: "#a1a1aa" }}
          dy={10}
        />
        <YAxis
          axisLine={false}
          tickLine={false}
          tick={{ fontSize: 12, fill: "#71717a" }}
          tickFormatter={(val) =>
            val >= 1000 ? `R$${(val / 1000).toFixed(0)}k` : `R$${val}`
          }
        />
        <Tooltip
          cursor={{ fill: "#27272a", opacity: 0.4 }}
          contentStyle={{
            backgroundColor: "#18181b", // zinc-900
            borderColor: "#27272a", // zinc-800
            borderRadius: "0.5rem",
            color: "#f4f4f5",
            fontSize: "13px",
            boxShadow:
              "0 4px 6px -1px rgba(0, 0, 0, 0.5), 0 2px 4px -1px rgba(0, 0, 0, 0.3)",
          }}
          itemStyle={{ fontSize: "13px", fontWeight: 500 }}
          formatter={(value: number) => [fmt(value), ""]}
        />
        <Legend
          iconType="circle"
          wrapperStyle={{ fontSize: "12px", paddingTop: "20px" }}
        />
        <Bar
          dataKey="income"
          name="Receitas"
          fill="#10b981" // brand-500
          radius={[4, 4, 4, 4]}
        />
        <Bar
          dataKey="expenses"
          name="Despesas"
          fill="#f43f5e" // rose-500
          radius={[4, 4, 4, 4]}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}
