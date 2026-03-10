import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import type { CategoryBreakdown } from "../../types";

const fmt = (v: number) =>
  new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(
    v,
  );

interface Props {
  data: CategoryBreakdown[];
}

const CustomTooltip = ({ active, payload }: any) => {
  if (active && payload && payload.length) {
    const data = payload[0].payload as CategoryBreakdown;
    return (
      <div className="bg-zinc-900/95 backdrop-blur-md border border-zinc-800 p-3 rounded-xl shadow-xl outline-none">
        <div className="flex items-center gap-2 mb-1">
          <span
            className="w-3 h-3 rounded-full ring-2 ring-zinc-950"
            style={{ backgroundColor: data.color }}
          />
          <p className="text-zinc-200 font-medium text-sm flex items-center gap-1.5">
            {data.icon} {data.category_name}
          </p>
        </div>
        <div className="pl-5 space-y-0.5 mt-2">
          <p className="text-zinc-100 font-semibold text-base tracking-tight">
            {fmt(data.total)}
          </p>
          <p className="text-zinc-500 text-xs">
            {data.count} {data.count === 1 ? "transação" : "transações"}
          </p>
        </div>
      </div>
    );
  }
  return null;
};

export default function SpendingPieChart({ data }: Props) {
  if (!data || data.length === 0) {
    return (
      <div className="w-full h-full flex items-center justify-center">
        <div className="w-48 h-48 rounded-full border-[12px] border-zinc-800/30 flex items-center justify-center">
          <span className="text-zinc-500 text-sm">Sem dados</span>
        </div>
      </div>
    );
  }

  return (
    <div className="w-full h-full relative">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={data}
            dataKey="total"
            nameKey="category_name"
            cx="50%"
            cy="50%"
            innerRadius="65%"
            outerRadius="90%"
            paddingAngle={3}
            cornerRadius={6}
            stroke="none"
          >
            {data.map((entry) => (
              <Cell
                key={entry.category_id}
                fill={entry.color}
                className="hover:opacity-80 transition-opacity duration-200"
              />
            ))}
          </Pie>
          <Tooltip
            content={<CustomTooltip />}
            cursor={{ fill: "transparent" }}
          />
        </PieChart>
      </ResponsiveContainer>

      {/* Center Label */}
      <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none px-4 text-center">
        <span className="text-zinc-500 text-[10px] font-medium uppercase tracking-wider mb-0.5">
          Total
        </span>
        <span className="text-zinc-200 font-bold text-sm sm:text-base tracking-tight truncate w-full">
          {fmt(data.reduce((acc, curr) => acc + curr.total, 0))}
        </span>
      </div>
    </div>
  );
}
