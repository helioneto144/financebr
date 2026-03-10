import { Sparkles, Bot, Clock, AlertTriangle, ArrowRight } from "lucide-react";
import { useEffect, useState } from "react";
import { generateInsights, getInsights } from "../api/client";
import type { Insight, InsightsResponse } from "../types";

export default function InsightsPage() {
  const [data, setData] = useState<InsightsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchInsights = async () => {
    try {
      const res = await getInsights();
      if (res.insights.length > 0) setData(res);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    fetchInsights();
  }, []);

  const handleGenerate = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await generateInsights();
      setData(res);
    } catch (err: any) {
      setError(err.message || "Erro ao gerar insights.");
    } finally {
      setLoading(false);
    }
  };

  const hasInsights = data && data.insights.length > 0;

  return (
    <div className="space-y-8 animate-in fade-in duration-500 max-w-4xl mx-auto pl-64">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-6 pb-6 border-b border-border/50">
        <div>
          <div className="flex items-center gap-3 mb-2">
            <div className="p-2 bg-indigo-500/10 rounded-lg">
              <Sparkles className="w-5 h-5 text-indigo-400" />
            </div>
            <h2 className="text-2xl font-bold text-zinc-100 tracking-tight">
              AI Insights
            </h2>
            <span className="text-[10px] font-bold tracking-wider uppercase bg-indigo-500/10 text-indigo-400 px-2 py-0.5 rounded-full border border-indigo-500/20">
              Beta
            </span>
          </div>
          <p className="text-zinc-400 text-sm">
            Análise comportamental gerada por inteligência artificial baseada
            nos seus gastos recentes.
          </p>
        </div>

        <button
          onClick={handleGenerate}
          disabled={loading}
          className="relative inline-flex items-center justify-center gap-2 px-6 py-2.5 text-sm font-medium text-white transition-all bg-indigo-600 rounded-lg hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-shadow-sm shadow-indigo-900/20 overflow-hidden group"
        >
          {/* Subtle shimmer effect on hover */}
          <div className="absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/20 to-transparent group-hover:animate-shimmer" />

          {loading ? (
            <>
              <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              Processando IA...
            </>
          ) : (
            <>
              <Bot className="w-4 h-4" />
              {hasInsights ? "Regerar Insights" : "Gerar Insights"}
            </>
          )}
        </button>
      </div>

      {error && (
        <div className="flex items-start gap-3 p-4 bg-rose-500/10 border border-rose-500/20 rounded-xl text-rose-400">
          <AlertTriangle className="w-5 h-5 flex-shrink-0 mt-0.5" />
          <div className="text-sm">
            <p className="font-semibold mb-1">Falha ao gerar insights</p>
            <p className="text-rose-400/80">{error}</p>
          </div>
        </div>
      )}

      {/* Empty State */}
      {!hasInsights && !loading && !error && (
        <div className="flex flex-col items-center justify-center py-20 px-4 text-center">
          <div className="w-16 h-16 mb-6 rounded-2xl bg-zinc-900 border border-zinc-800 flex items-center justify-center shadow-inner">
            <Bot className="w-8 h-8 text-zinc-600" />
          </div>
          <h3 className="text-lg font-medium text-zinc-200 mb-2">
            Nenhuma análise disponível
          </h3>
          <p className="text-zinc-500 text-sm max-w-sm mb-8">
            Clique no botão acima para que a nossa IA analise suas transações e
            encontre padrões de gastos, projeções e dicas de economia.
          </p>
        </div>
      )}

      {/* Loading Skeleton */}
      {loading && (
        <div className="space-y-6">
          <div className="flex items-center gap-2 text-indigo-400 text-sm font-medium animate-pulse mb-8">
            <Sparkles className="w-4 h-4" />
            Analisando seus hábitos de consumo...
          </div>
          {[1, 2, 3].map((i) => (
            <div
              key={i}
              className="bg-surface border border-border rounded-2xl p-6 relative overflow-hidden"
            >
              <div className="absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-zinc-800/10 to-transparent animate-shimmer" />
              <div className="w-1/3 h-5 bg-zinc-800 rounded mb-4" />
              <div className="space-y-2.5">
                <div className="w-full h-4 bg-zinc-800/50 rounded" />
                <div className="w-5/6 h-4 bg-zinc-800/50 rounded" />
                <div className="w-4/6 h-4 bg-zinc-800/50 rounded" />
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Content */}
      {hasInsights && !loading && (
        <div className="space-y-6">
          <div className="flex items-center gap-2 text-zinc-500 text-xs">
            <Clock className="w-3.5 h-3.5" />
            Última atualização:{" "}
            {new Date(data.generated_at!).toLocaleString("pt-BR", {
              dateStyle: "short",
              timeStyle: "short",
            })}
          </div>

          <div className="grid grid-cols-1 gap-6">
            {data.insights.map((insight: Insight, index: number) => (
              <div
                key={insight.id}
                className="group relative bg-surface border border-border rounded-2xl p-6 md:p-8 hover:border-indigo-500/30 transition-colors shadow-sm"
              >
                {/* Decorative background glow */}
                <div className="absolute -inset-px bg-gradient-to-r from-indigo-500/0 via-indigo-500/0 to-indigo-500/0 group-hover:from-indigo-500/5 group-hover:via-purple-500/5 group-hover:to-indigo-500/0 rounded-2xl transition-all duration-500 pointer-events-none" />

                <div className="relative flex items-start gap-4 md:gap-6">
                  <div className="hidden sm:flex w-10 h-10 rounded-full bg-zinc-900 border border-zinc-800 items-center justify-center flex-shrink-0 text-zinc-500 font-semibold shadow-inner group-hover:text-indigo-400 group-hover:border-indigo-500/20 transition-colors">
                    {index + 1}
                  </div>

                  <div className="space-y-3">
                    <h3 className="text-lg font-semibold text-zinc-100 flex items-center gap-2">
                      <span className="sm:hidden text-indigo-400">
                        {index + 1}.
                      </span>
                      {insight.title}
                    </h3>
                    <div className="text-zinc-400 text-sm leading-relaxed whitespace-pre-wrap">
                      {/* Split body by sentences to add subtle styling to the "actionable tip" part if possible */}
                      {insight.body
                        .split(/(?<=[.!?])\s+(?=[A-Z])/)
                        .map((sentence, i, arr) => (
                          <p
                            key={i}
                            className={`mb-2 ${i === arr.length - 1 ? "text-zinc-300 font-medium mt-3 flex items-start gap-2" : ""}`}
                          >
                            {i === arr.length - 1 && (
                              <ArrowRight className="w-4 h-4 text-indigo-400 mt-0.5 flex-shrink-0" />
                            )}
                            {sentence}
                          </p>
                        ))}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="mt-8 p-4 bg-zinc-900/50 border border-zinc-800 rounded-xl text-center">
            <p className="text-xs text-zinc-500 flex items-center justify-center gap-1.5">
              <Bot className="w-3.5 h-3.5" />
              Estes insights são gerados por um modelo de IA (Llama 3) e podem
              conter imprecisões.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
