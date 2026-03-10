import { Plus, Tag } from "lucide-react";
import { useEffect, useState } from "react";
import { createCategory, getCategories } from "../api/client";
import type { Category } from "../types";

export default function CategoriesPage() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [error, setError] = useState("");

  const [form, setForm] = useState({
    id: "",
    name: "",
    icon: "📌",
    color: "#6366f1",
  });

  const fetchCats = () => {
    setLoading(true);
    getCategories()
      .then(setCategories)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchCats();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await createCategory(form);
      setShowModal(false);
      setForm({ id: "", name: "", icon: "📌", color: "#6366f1" });
      fetchCats();
    } catch (err: any) {
      setError(err.message || "Erro ao criar categoria");
    }
  };

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-zinc-100 tracking-tight">
            Categorias
          </h2>
          <p className="text-zinc-400 text-sm mt-1">
            Gerencie como suas transações são agrupadas.
          </p>
        </div>
        <button
          onClick={() => setShowModal(true)}
          className="flex items-center justify-center gap-2 bg-zinc-100 hover:bg-white text-zinc-900 px-4 py-2 rounded-lg text-sm font-semibold transition-colors shadow-sm"
        >
          <Plus className="w-4 h-4" />
          Nova Categoria
        </button>
      </div>

      {/* Categories Grid */}
      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div
              key={i}
              className="bg-surface border border-border rounded-xl p-5 h-24 animate-pulse"
            />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-4">
          {categories.map((c) => (
            <div
              key={c.id}
              className="group relative bg-surface border border-border rounded-xl p-5 hover:border-zinc-700 transition-colors overflow-hidden"
            >
              {/* Subtle background glow based on category color */}
              <div
                className="absolute top-0 right-0 w-24 h-24 rounded-full blur-2xl opacity-[0.03] group-hover:opacity-10 transition-opacity pointer-events-none"
                style={{ backgroundColor: c.color }}
              />

              <div className="flex items-start gap-3 relative">
                <div
                  className="w-10 h-10 rounded-xl flex items-center justify-center text-lg flex-shrink-0 border"
                  style={{
                    backgroundColor: `${c.color}15`,
                    color: c.color,
                    borderColor: `${c.color}30`,
                  }}
                >
                  {c.icon}
                </div>
                <div>
                  <h3 className="text-zinc-200 font-medium leading-tight mb-1">
                    {c.name}
                  </h3>
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] font-mono text-zinc-500 bg-zinc-900 px-1.5 py-0.5 rounded border border-zinc-800">
                      {c.id}
                    </span>
                    {c.is_system && (
                      <span className="text-[10px] uppercase tracking-wider font-bold text-emerald-400">
                        Sistema
                      </span>
                    )}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="bg-surface border border-border rounded-2xl w-full max-w-md shadow-2xl overflow-hidden">
            <div className="p-6 border-b border-border flex items-center gap-3">
              <div className="p-2 bg-zinc-800 rounded-lg">
                <Tag className="w-5 h-5 text-zinc-300" />
              </div>
              <div>
                <h3 className="text-lg font-semibold text-zinc-100">
                  Nova Categoria
                </h3>
                <p className="text-zinc-400 text-sm">
                  Crie uma tag customizada para classificar gastos.
                </p>
              </div>
            </div>

            <form onSubmit={handleSubmit} className="p-6 space-y-4">
              {error && (
                <div className="p-3 bg-rose-500/10 border border-rose-500/20 text-rose-400 text-sm rounded-lg">
                  {error}
                </div>
              )}

              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-zinc-400 mb-1.5">
                    ID Interno (slug)
                  </label>
                  <input
                    type="text"
                    required
                    pattern="[a-z0-9_-]+"
                    title="Apenas letras minúsculas, números e hífen"
                    placeholder="ex: ifood-trabalho"
                    value={form.id}
                    onChange={(e) => setForm({ ...form, id: e.target.value })}
                    className="w-full bg-zinc-900 border border-zinc-800 text-zinc-200 text-sm rounded-lg px-3 py-2.5 focus:border-brand-500 focus:ring-1 focus:ring-brand-500 transition-all placeholder:text-zinc-600"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-zinc-400 mb-1.5">
                    Nome de Exibição
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="ex: iFood do Trabalho"
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                    className="w-full bg-zinc-900 border border-zinc-800 text-zinc-200 text-sm rounded-lg px-3 py-2.5 focus:border-brand-500 focus:ring-1 focus:ring-brand-500 transition-all placeholder:text-zinc-600"
                  />
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-zinc-400 mb-1.5">
                      Ícone (Emoji)
                    </label>
                    <input
                      type="text"
                      required
                      value={form.icon}
                      onChange={(e) =>
                        setForm({ ...form, icon: e.target.value })
                      }
                      className="w-full bg-zinc-900 border border-zinc-800 text-zinc-200 text-sm rounded-lg px-3 py-2.5 focus:border-brand-500 focus:ring-1 focus:ring-brand-500 transition-all"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-zinc-400 mb-1.5">
                      Cor (Hex)
                    </label>
                    <div className="flex items-center gap-2">
                      <input
                        type="color"
                        value={form.color}
                        onChange={(e) =>
                          setForm({ ...form, color: e.target.value })
                        }
                        className="w-10 h-10 p-1 bg-zinc-900 border border-zinc-800 rounded-lg cursor-pointer"
                      />
                      <input
                        type="text"
                        required
                        pattern="^#[0-9A-Fa-f]{6}$"
                        value={form.color}
                        onChange={(e) =>
                          setForm({ ...form, color: e.target.value })
                        }
                        className="flex-1 bg-zinc-900 border border-zinc-800 text-zinc-200 text-sm rounded-lg px-3 py-2.5 focus:border-brand-500 focus:ring-1 focus:ring-brand-500 transition-all uppercase font-mono"
                      />
                    </div>
                  </div>
                </div>
              </div>

              <div className="flex justify-end gap-3 pt-4 border-t border-border mt-6">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-4 py-2 rounded-lg text-sm font-medium text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800 transition-colors"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-lg text-sm font-semibold bg-brand-600 hover:bg-brand-500 text-white transition-colors shadow-sm"
                >
                  Salvar Categoria
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
