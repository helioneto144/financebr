import { Search, ChevronLeft, ChevronRight, Edit2, Inbox } from "lucide-react";
import { useEffect, useState } from "react";
import {
  getCategories,
  getTransactions,
  updateTransaction,
} from "../api/client";
import type { Category, PaginatedTransactions } from "../types";

const fmt = (v: number) =>
  new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(
    v,
  );

/**
 * Format a YYYY-MM-DD date string for display as DD/MM/AA.
 * IMPORTANT: Do NOT use `new Date(isoStr)` here — it parses as UTC midnight,
 * which shows 1 day behind in Brazil (UTC-3). String-split avoids that.
 */
const formatDate = (isoStr: string | null | undefined) => {
  if (!isoStr) return "";
  const parts = isoStr.split("-");
  if (parts.length < 3) return isoStr;
  const [year, month, day] = parts;
  return `${day}/${month}/${year.slice(2)}`;
};

export default function TransactionsPage() {
  const [data, setData] = useState<PaginatedTransactions | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [search, setSearch] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);

  const fetchData = () => {
    setLoading(true);
    getTransactions({
      search: search || undefined,
      category_id: categoryId || undefined,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
      page,
      page_size: 50,
    })
      .then(setData)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    getCategories().then(setCategories);
  }, []);

  useEffect(() => {
    fetchData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, categoryId, dateFrom, dateTo]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    fetchData();
  };

  const handleCategoryChange = async (txId: string, catId: string) => {
    try {
      await updateTransaction(txId, catId);
      setEditingId(null);
      fetchData();
    } catch (error) {
      console.error("Failed to update category", error);
    }
  };

  const totalPages = data ? Math.ceil(data.total / data.page_size) : 1;

  const inputClasses =
    "bg-zinc-900 border border-zinc-800 text-zinc-200 text-sm rounded-lg px-3 py-2.5 focus:outline-none focus:border-brand-500 focus:ring-1 focus:ring-brand-500 transition-all shadow-sm placeholder:text-zinc-600";

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      {/* Header */}
      <div>
        <h2 className="text-2xl font-bold text-zinc-100 tracking-tight">
          Transações
        </h2>
        <p className="text-zinc-400 text-sm mt-1">
          Gerencie e categorize suas movimentações financeiras.
        </p>
      </div>

      {/* Filters */}
      <div className="bg-surface rounded-2xl p-4 border border-border shadow-sm">
        <form
          onSubmit={handleSearch}
          className="flex flex-col md:flex-row gap-3 items-end md:items-center"
        >
          <div className="relative flex-1 w-full md:min-w-[240px]">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-zinc-500" />
            <input
              type="text"
              placeholder="Buscar por descrição..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className={`${inputClasses} pl-9 w-full`}
            />
          </div>

          <div className="flex gap-3 w-full md:w-auto">
            <select
              value={categoryId}
              onChange={(e) => {
                setCategoryId(e.target.value);
                setPage(1);
              }}
              className={`${inputClasses} flex-1 md:w-44 appearance-none`}
            >
              <option value="">Todas categorias</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.icon} {c.name}
                </option>
              ))}
            </select>

            <input
              type="date"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value);
                setPage(1);
              }}
              className={`${inputClasses} flex-1 md:w-36`}
              title="Data inicial"
            />
            <input
              type="date"
              value={dateTo}
              onChange={(e) => {
                setDateTo(e.target.value);
                setPage(1);
              }}
              className={`${inputClasses} flex-1 md:w-36`}
              title="Data final"
            />

            <button
              type="submit"
              className="bg-zinc-100 text-zinc-900 hover:bg-white px-5 py-2.5 rounded-lg text-sm font-semibold transition-colors shadow-sm whitespace-nowrap hidden md:block"
            >
              Buscar
            </button>
          </div>
          {/* Mobile search button */}
          <button
            type="submit"
            className="bg-zinc-100 text-zinc-900 hover:bg-white px-5 py-2.5 rounded-lg text-sm font-semibold transition-colors shadow-sm w-full md:hidden"
          >
            Buscar
          </button>
        </form>
      </div>

      {/* Table Container */}
      <div className="bg-surface rounded-2xl border border-border overflow-hidden shadow-sm relative min-h-[400px]">
        {loading && (
          <div className="absolute inset-0 z-10 bg-surface/80 backdrop-blur-sm flex items-center justify-center">
            <div className="animate-pulse text-brand-500 font-medium tracking-wide">
              Atualizando...
            </div>
          </div>
        )}

        {!data || data.items.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-64 text-zinc-500">
            <Inbox className="w-10 h-10 mb-3 text-zinc-700" strokeWidth={1} />
            <p>Nenhuma transação encontrada com estes filtros.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-zinc-900/50 text-zinc-400 text-xs uppercase tracking-wider border-b border-border">
                <tr>
                  <th className="px-5 py-3 font-medium">Data</th>
                  <th className="px-5 py-3 font-medium">Descrição</th>
                  <th className="px-5 py-3 font-medium">Categoria</th>
                  <th className="px-5 py-3 font-medium text-right">Valor</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/50">
                {data.items.map((tx) => (
                  <tr
                    key={tx.id}
                    className="hover:bg-zinc-800/30 transition-colors group"
                  >
                    <td className="px-5 py-3.5 text-zinc-400 tabular-nums whitespace-nowrap">
                      {formatDate(tx.date)}
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="text-zinc-200 font-medium max-w-[200px] sm:max-w-xs md:max-w-md truncate">
                        {tx.description}
                      </div>
                    </td>
                    <td className="px-5 py-3.5 w-48">
                      {editingId === tx.id ? (
                        <select
                          autoFocus
                          defaultValue={tx.category_id ?? ""}
                          onBlur={() => setEditingId(null)}
                          onChange={(e) =>
                            handleCategoryChange(tx.id, e.target.value)
                          }
                          className="bg-zinc-900 text-zinc-200 border border-brand-500 rounded-md px-2 py-1.5 text-xs focus:outline-none w-full shadow-sm"
                        >
                          {categories.map((c) => (
                            <option key={c.id} value={c.id}>
                              {c.icon} {c.name}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <button
                          onClick={() => setEditingId(tx.id)}
                          className="flex items-center gap-2 group/btn max-w-full"
                          title="Clique para alterar"
                        >
                          {tx.category ? (
                            <div
                              className="inline-flex items-center gap-1.5 px-2 py-1 rounded-md text-xs font-medium border transition-colors group-hover/btn:border-current"
                              style={{
                                backgroundColor: `${tx.category.color}15`,
                                color: tx.category.color,
                                borderColor: `${tx.category.color}30`,
                              }}
                            >
                              <span>{tx.category.icon}</span>
                              <span className="truncate max-w-[100px]">
                                {tx.category.name}
                              </span>
                            </div>
                          ) : (
                            <div className="inline-flex items-center gap-1.5 px-2 py-1 rounded-md text-xs font-medium border border-zinc-700 bg-zinc-800/50 text-zinc-400">
                              Sem categoria
                            </div>
                          )}
                          <Edit2 className="w-3.5 h-3.5 text-zinc-600 opacity-0 group-hover:opacity-100 transition-opacity" />
                        </button>
                      )}
                    </td>
                    <td
                      className={`px-5 py-3.5 text-right font-semibold tabular-nums whitespace-nowrap ${
                        tx.amount > 0 ? "text-emerald-400" : "text-zinc-100"
                      }`}
                    >
                      {tx.amount > 0 ? "+" : ""}
                      {fmt(tx.amount)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination Footer */}
        {data && data.total > 0 && (
          <div className="flex items-center justify-between px-5 py-4 border-t border-border bg-zinc-900/20">
            <span className="text-sm text-zinc-400">
              Mostrando{" "}
              <span className="text-zinc-200 font-medium">
                {data.items.length}
              </span>{" "}
              de <span className="text-zinc-200 font-medium">{data.total}</span>{" "}
              transações
            </span>
            <div className="flex items-center gap-2 text-sm">
              <button
                disabled={page === 1}
                onClick={() => setPage((p) => p - 1)}
                className="flex items-center justify-center p-1.5 rounded-lg border border-zinc-700 text-zinc-300 hover:bg-zinc-800 disabled:opacity-40 disabled:hover:bg-transparent transition-colors"
                title="Página anterior"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <span className="px-2 text-zinc-400">
                Pág {page} de {totalPages}
              </span>
              <button
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                className="flex items-center justify-center p-1.5 rounded-lg border border-zinc-700 text-zinc-300 hover:bg-zinc-800 disabled:opacity-40 disabled:hover:bg-transparent transition-colors"
                title="Próxima página"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
