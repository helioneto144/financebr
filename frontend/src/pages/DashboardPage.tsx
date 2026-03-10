import { startOfMonth, subMonths } from "date-fns";
import {
  ArrowDownRight,
  ArrowUpRight,
  Banknote,
  Landmark,
  Wallet,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import {
  getAccounts,
  getCategoryBreakdown,
  getMonthlySummary,
  getTopMerchants,
  getTransactions,
  getTransactionSummary,
} from "../api/client";
import BalanceLineChart from "../components/charts/BalanceLineChart";
import MonthlyBarChart from "../components/charts/MonthlyBarChart";
import SpendingPieChart from "../components/charts/SpendingPieChart";
import type {
  Account,
  CategoryBreakdown,
  MerchantTotal,
  MonthlySummary,
  Transaction,
  TransactionSummary,
} from "../types";

type Period = "month" | "quarter" | "semester" | "year";

const fmt = (v: number) => {
  return new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(v);
};

const toISO = (d: Date) => d.toISOString().slice(0, 10);

function getPeriodDates(period: Period): { start: string; end: string } {
  const today = new Date();
  const end = toISO(today);
  let start: string;
  switch (period) {
    case "month":
      // From 1st of current month to today
      start = toISO(startOfMonth(today));
      break;
    case "quarter":
      // 3 full months: from start of 2 months ago (so current month is included)
      start = toISO(startOfMonth(subMonths(today, 2)));
      break;
    case "semester":
      // 6 full months: from start of 5 months ago
      start = toISO(startOfMonth(subMonths(today, 5)));
      break;
    case "year":
      // Calendar year to date
      start = `${today.getFullYear()}-01-01`;
      break;
  }
  return { start, end };
}

/**
 * Parse a YYYY-MM-DD date string safely WITHOUT timezone conversion.
 * Using `new Date("YYYY-MM-DD")` treats it as UTC midnight, which shifts
 * the displayed day by -1 in UTC-3 (Brazil). This avoids that bug.
 */
function parseDateLocal(isoStr: string): Date {
  const [year, month, day] = isoStr.split("-").map(Number);
  return new Date(year, month - 1, day);
}

/** Format a YYYY-MM-DD string to localized short form with no TZ shift. */
function fmtDateShort(isoStr: string): string {
  if (!isoStr) return "";
  const d = parseDateLocal(isoStr);
  return d.toLocaleDateString("pt-BR", { day: "2-digit", month: "short" });
}

// ── Components ───────────────────────────────────────────────────────────────

function KPICard({
  title,
  amount,
  icon: Icon,
  variant = "default",
}: {
  title: string;
  amount: number;
  icon: React.ElementType;
  variant?: "default" | "success" | "danger";
}) {
  const colors = {
    default: "text-zinc-100",
    success: "text-emerald-400",
    danger: "text-rose-400",
  };

  const bgColors = {
    default: "bg-zinc-800/50",
    success: "bg-emerald-500/10",
    danger: "bg-rose-500/10",
  };

  const iconColors = {
    default: "text-zinc-400",
    success: "text-emerald-500",
    danger: "text-rose-500",
  };

  return (
    <div className="bg-zinc-900/30 backdrop-blur-xl hover:bg-zinc-900/50 transition-all duration-500 rounded-2xl p-5 border border-zinc-800/50 hover:border-brand-500/30 shadow-glass flex flex-col justify-between group overflow-hidden relative">
      <div className="absolute inset-0 bg-gradient-to-br from-brand-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-500 pointer-events-none" />
      <div className="flex justify-between items-start mb-4 gap-2 relative z-10">
        <h3 className="text-zinc-400 text-sm font-medium line-clamp-1 flex-1 group-hover:text-zinc-300 transition-colors">{title}</h3>
        <div className={`p-2 rounded-xl shrink-0 ${bgColors[variant]} shadow-inner backdrop-blur-sm transition-transform duration-500 group-hover:scale-110 group-hover:rotate-3`}>
          <Icon className={`w-5 h-5 ${iconColors[variant]}`} />
        </div>
      </div>
      <div className="min-w-0 relative z-10 transition-transform duration-500 group-hover:translate-x-1">
        <p
          className={`text-lg sm:text-lg xl:text-[22px] 2xl:text-[24px] font-bold tracking-tight ${colors[variant]}`}
        >
          <span className="inline-block whitespace-nowrap tabular-nums drop-shadow-md">
            {fmt(amount)}
          </span>
        </p>
      </div>
    </div>
  );
}

function SectionHeader({ title }: { title: string }) {
  return (
    <h3 className="text-base font-semibold text-zinc-100 mb-4 flex items-center gap-2">
      {title}
    </h3>
  );
}

// ── Main Page ────────────────────────────────────────────────────────────────

const PERIOD_LABELS: { value: Period; label: string }[] = [
  { value: "month", label: "Este Mês" },
  { value: "quarter", label: "Trimestre" },
  { value: "semester", label: "Semestre" },
  { value: "year", label: "Este Ano" },
];

function fmtMonth(ym: string) {
  const [year, month] = ym.split("-").map(Number);
  const d = new Date(year, month - 1, 1);
  return d.toLocaleDateString("pt-BR", { month: "short", year: "2-digit" });
}

export default function DashboardPage() {
  const [period, setPeriod] = useState<Period>("quarter");
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [summary, setSummary] = useState<TransactionSummary | null>(null);
  const [breakdown, setBreakdown] = useState<CategoryBreakdown[]>([]);
  const [recent, setRecent] = useState<Transaction[]>([]);
  const [monthly, setMonthly] = useState<MonthlySummary[]>([]);
  const [topMerchants, setTopMerchants] = useState<MerchantTotal[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    const { start, end } = getPeriodDates(period);

    // Filter out internal transfers from dashboard metrics to show real spend
    const filters = { date_from: start, date_to: end, exclude_internal: true };

    Promise.all([
      getAccounts(),
      getTransactionSummary(filters),
      getCategoryBreakdown(filters),
      // Recent transactions: respect period AND date_to to avoid showing future-dated entries
      getTransactions({ page: 1, page_size: 8, date_from: start, date_to: end }),
      getMonthlySummary(filters),
      getTopMerchants({ ...filters, limit: 7 }),
    ])
      .then(([accs, sum, bkd, txs, mon, merchants]) => {
        setAccounts(accs);
        setSummary(sum);
        setBreakdown(bkd);
        setRecent(txs.items);
        setMonthly(mon);
        setTopMerchants(merchants);
      })
      .finally(() => setLoading(false));
  }, [period]);

  const totalBalance = accounts.reduce((acc, a) => acc + a.balance, 0);

  const monthlyData = monthly.map((m) => ({
    month: fmtMonth(m.month),
    income: m.income,
    expenses: m.expenses,
  }));

  // Build balance evolution from monthly data for a richer chart.
  // Fall back to 2-point summary if no monthly data exists.
  const balanceData = useMemo(() => {
    if (monthly.length >= 2) {
      // Reconstruct running balance working BACKWARDS from current totalBalance
      let runningBalance = totalBalance;
      const points = [...monthly].reverse().map((m) => {
        const point = { date: fmtMonth(m.month), balance: runningBalance };
        // Subtract this month's net to get previous month's closing balance
        runningBalance -= m.net;
        return point;
      });
      return points.reverse();
    }
    // Fallback: just show start vs today
    return accounts.length
      ? [
          { date: "Início", balance: totalBalance - (summary?.net ?? 0) },
          { date: "Hoje", balance: totalBalance },
        ]
      : [];
  }, [monthly, accounts, totalBalance, summary]);

  const periodLabel =
    PERIOD_LABELS.find((p) => p.value === period)?.label ?? "";

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64 text-zinc-500 animate-pulse">
        Carregando seus dados...
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      {/* Header & Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-zinc-100 tracking-tight">
            Visão Geral
          </h2>
          <p className="text-zinc-400 text-sm mt-1">
            Acompanhe a saúde das suas finanças.
          </p>
        </div>

        <div className="flex bg-zinc-900 border border-zinc-800 rounded-lg p-1 shadow-sm">
          {PERIOD_LABELS.map(({ value, label }) => (
            <button
              key={value}
              onClick={() => setPeriod(value)}
              className={`px-4 py-1.5 rounded-md text-sm font-medium transition-all ${
                period === value
                  ? "bg-zinc-800 text-zinc-100 shadow-glass"
                  : "text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800/50"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        <KPICard
          title="Saldo Atual"
          amount={totalBalance}
          icon={Landmark}
          variant="default"
        />
        <KPICard
          title={`Receitas (${periodLabel})`}
          amount={summary?.income ?? 0}
          icon={ArrowDownRight}
          variant="success"
        />
        <KPICard
          title={`Despesas (${periodLabel})`}
          amount={summary?.expenses ?? 0}
          icon={ArrowUpRight}
          variant="danger"
        />
        <KPICard
          title="Resultado do Período"
          amount={summary?.net ?? 0}
          icon={Wallet}
          variant={(summary?.net ?? 0) >= 0 ? "success" : "danger"}
        />
      </div>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 relative">
        <div className="absolute -inset-4 bg-brand-500/10 rounded-[2.5rem] blur-3xl -z-10 pointer-events-none opacity-50" />
        <div className="bg-zinc-900/30 backdrop-blur-xl border border-white/5 shadow-glass rounded-2xl p-6 relative overflow-hidden group">
          <div className="absolute top-0 right-0 w-32 h-32 bg-brand-500/10 rounded-full blur-3xl -mr-16 -mt-16 pointer-events-none transition-all duration-700 group-hover:bg-brand-500/20" />
          <SectionHeader title="Evolução do Saldo" />
          <div className="h-[280px]">
            <BalanceLineChart data={balanceData} />
          </div>
        </div>

        <div className="bg-zinc-900/30 backdrop-blur-xl border border-white/5 shadow-glass rounded-2xl p-6 relative overflow-hidden group">
          <div className="absolute top-0 right-0 w-32 h-32 bg-brand-500/10 rounded-full blur-3xl -mr-16 -mt-16 pointer-events-none transition-all duration-700 group-hover:bg-brand-500/20" />
          <SectionHeader title="Fluxo de Caixa" />
          <div className="h-[280px]">
            <MonthlyBarChart data={monthlyData} />
          </div>
        </div>
      </div>

      {/* Three Column Layout for Secondary Data */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Pie Chart */}
        <div className="bg-zinc-900/30 backdrop-blur-xl border border-white/5 shadow-glass hover:border-white/10 transition-colors duration-500 rounded-2xl p-6 lg:col-span-1">
          <SectionHeader title="Despesas por Categoria" />
          <div className="h-[260px]">
            <SpendingPieChart data={breakdown} />
          </div>
        </div>

        {/* Top Merchants */}
        <div className="bg-zinc-900/30 backdrop-blur-xl border border-white/5 shadow-glass hover:border-white/10 transition-colors duration-500 rounded-2xl p-6 lg:col-span-1">
          <SectionHeader title="Maiores Gastos" />
          {topMerchants.length === 0 ? (
            <div className="h-full flex items-center justify-center text-zinc-500 text-sm pb-10">
              Nenhum gasto no período.
            </div>
          ) : (
            <TopMerchantsList merchants={topMerchants} />
          )}
        </div>

        {/* Recent Transactions */}
        <div className="bg-zinc-900/30 backdrop-blur-xl border border-white/5 shadow-glass hover:border-white/10 transition-colors duration-500 rounded-2xl p-6 lg:col-span-1 flex flex-col">
          <SectionHeader title="Transações Recentes" />
          {recent.length === 0 ? (
            <div className="flex-1 flex items-center justify-center text-zinc-500 text-sm pb-10">
              Nenhuma transação encontrada.
            </div>
          ) : (
            <ul className="space-y-3 flex-1">
              {recent.map((tx) => (
                <li
                  key={tx.id}
                  className="flex items-center justify-between group py-2 hover:bg-white/[0.02] -mx-2 px-2 rounded-lg transition-colors cursor-pointer"
                >
                  <div className="flex items-center gap-3 min-w-0 pr-4">
                    <div
                      className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 text-sm bg-zinc-800/80 border border-white/5 group-hover:border-brand-500/30 transition-colors group-hover:shadow-[0_0_15px_rgba(16,185,129,0.15)]"
                      title={tx.category?.name}
                    >
                      {tx.category?.icon || (
                        <Banknote className="w-5 h-5 text-zinc-400 group-hover:text-brand-400 transition-colors" />
                      )}
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-zinc-200 truncate leading-snug group-hover:text-white transition-colors">
                        {tx.description}
                      </p>
                      <p className="text-xs text-zinc-500 group-hover:text-zinc-400 transition-colors">
                        {fmtDateShort(tx.date)}
                      </p>
                    </div>
                  </div>
                  <span
                    className={`text-sm font-semibold tabular-nums whitespace-nowrap ml-4 transition-transform group-hover:scale-105 ${
                      tx.amount > 0 ? "text-emerald-400 drop-shadow-[0_0_8px_rgba(52,211,153,0.5)]" : "text-zinc-100"
                    }`}
                  >
                    {tx.amount > 0 ? "+" : ""}
                    {fmt(tx.amount)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* Accounts Section */}
      {accounts.length > 0 && (
        <div>
          <SectionHeader title="Minhas Contas" />
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
            {accounts.map((acc) => (
              <div
                key={acc.id}
                className="bg-zinc-900/30 backdrop-blur-xl border border-white/5 shadow-glass hover:bg-white/[0.03] hover:-translate-y-1 transition-all duration-300 rounded-xl p-4 cursor-default group"
              >
                <div className="flex justify-between items-start mb-2">
                  <span className="text-xs font-medium text-zinc-400 bg-black/40 px-2 py-0.5 rounded-md border border-white/5 backdrop-blur-sm shadow-inner group-hover:text-zinc-200 transition-colors">
                    {acc.institution}
                  </span>
                  {acc.account_type === "credit" && (
                    <span className="text-[10px] uppercase tracking-wider font-bold text-brand-400 bg-brand-500/10 px-1.5 py-0.5 rounded-sm shadow-[0_0_10px_rgba(52,211,153,0.2)]">
                      Crédito
                    </span>
                  )}
                </div>
                <p className="text-sm text-zinc-300 font-medium truncate mb-2 group-hover:text-white transition-colors">
                  {acc.name}
                </p>
                <p
                  className={`text-lg font-bold tracking-tight transform transition-transform group-hover:scale-[1.02] origin-left ${
                    acc.balance >= 0 ? "text-zinc-100" : "text-rose-400"
                  }`}
                >
                  {fmt(acc.balance)}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ── Top Merchants sub-component ───────────────────────────────────────────────

function TopMerchantsList({ merchants }: { merchants: MerchantTotal[] }) {
  const max = merchants[0]?.total ?? 1;

  return (
    <ul className="space-y-4">
      {merchants.map((m, i) => (
        <li key={m.description} className="flex flex-col gap-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 min-w-0 pr-4">
              <span className="text-sm font-medium text-zinc-200 truncate">
                {i + 1}. {m.description}
              </span>
              <span className="text-[10px] font-medium text-zinc-500 bg-zinc-800/50 border border-zinc-700/50 px-1.5 py-0.5 rounded">
                {m.count}x
              </span>
            </div>
            <span className="text-sm font-semibold text-zinc-100 tabular-nums whitespace-nowrap">
              {fmt(m.total)}
            </span>
          </div>
          <div className="h-1.5 w-full bg-zinc-800/80 rounded-full overflow-hidden">
            <div
              className="h-full bg-brand-500 hover:bg-brand-400 rounded-full transition-all duration-1000 ease-out"
              style={{ width: `${Math.max((m.total / max) * 100, 2)}%` }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}
