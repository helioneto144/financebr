import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Key,
  Mail,
  RefreshCw,
  Save,
  Server,
  Settings2,
} from "lucide-react";
import { useEffect, useState } from "react";
import {
  getSettings,
  getSyncStatus,
  triggerSync,
  updateSettings,
} from "../api/client";
import type { Settings, SyncStatus } from "../types";

export default function SettingsPage() {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [syncStatus, setSyncStatus] = useState<SyncStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [message, setMessage] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  // Form states
  const [groqKey, setGroqKey] = useState("");
  const [syncInterval, setSyncInterval] = useState(60);

  const fetchData = async () => {
    try {
      const [sets, sync] = await Promise.all([getSettings(), getSyncStatus()]);
      setSettings(sets);
      setGroqKey(sets.groq_api_key);
      setSyncInterval(sets.sync_interval_minutes);
      setSyncStatus(sync);
    } catch (err) {
      console.error("Failed to fetch settings", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMessage(null);
    try {
      const updated = await updateSettings({
        groq_api_key: groqKey,
        sync_interval_minutes: syncInterval,
      });
      setSettings(updated);
      setMessage({
        type: "success",
        text: "Configurações salvas com sucesso!",
      });
      setTimeout(() => setMessage(null), 3000);
    } catch (err: any) {
      setMessage({
        type: "error",
        text: err.message || "Erro ao salvar configurações",
      });
    } finally {
      setSaving(false);
    }
  };

  const handleSync = async () => {
    setSyncing(true);
    setMessage(null);
    try {
      await triggerSync();
      setMessage({
        type: "success",
        text: "Sincronização iniciada em segundo plano.",
      });
      // Refresh status after a short delay
      setTimeout(fetchData, 2000);
    } catch (err: any) {
      setMessage({ type: "error", text: err.message || "Erro ao sincronizar" });
    } finally {
      setSyncing(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64 text-zinc-500 animate-pulse">
        Carregando configurações...
      </div>
    );
  }

  const inputClasses =
    "w-full bg-zinc-900 border border-zinc-800 text-zinc-200 text-sm rounded-lg px-4 py-2.5 focus:outline-none focus:border-brand-500 focus:ring-1 focus:ring-brand-500 transition-all shadow-sm placeholder:text-zinc-600";
  const labelClasses = "block text-sm font-medium text-zinc-300 mb-1.5";
  const helpClasses = "text-xs text-zinc-500 mt-1.5";

  return (
    <div className="space-y-8 animate-in fade-in duration-500 max-w-3xl">
      {/* Header */}
      <div>
        <h2 className="text-2xl font-bold text-zinc-100 tracking-tight flex items-center gap-2">
          <Settings2 className="w-6 h-6 text-brand-500" />
          Configurações
        </h2>
        <p className="text-zinc-400 text-sm mt-1">
          Gerencie suas integrações, IA e preferências do sistema.
        </p>
      </div>

      {message && (
        <div
          className={`flex items-start gap-3 p-4 rounded-xl border text-sm transition-all ${
            message.type === "success"
              ? "bg-brand-500/10 border-brand-500/20 text-brand-400"
              : "bg-rose-500/10 border-rose-500/20 text-rose-400"
          }`}
        >
          {message.type === "success" ? (
            <CheckCircle2 className="w-5 h-5 flex-shrink-0 mt-0.5" />
          ) : (
            <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
          )}
          <p className="font-medium mt-0.5">{message.text}</p>
        </div>
      )}

      <form onSubmit={handleSave} className="space-y-6">
        {/* Account Section */}
        <div className="bg-surface rounded-2xl border border-border shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-border bg-zinc-900/50">
            <h3 className="font-semibold text-zinc-200 flex items-center gap-2">
              <Mail className="w-4 h-4 text-zinc-400" />
              Conta Pluggy
            </h3>
          </div>
          <div className="p-6 grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <label className={labelClasses}>Email</label>
              <input
                type="email"
                value={settings?.email || ""}
                disabled
                className={`${inputClasses} opacity-60 cursor-not-allowed bg-zinc-900/50`}
              />
              <p className={helpClasses}>
                Configurado via CLI. Rode{" "}
                <code className="text-brand-400">financebr setup</code> para
                alterar.
              </p>
            </div>
            <div>
              <label className={labelClasses}>Porta do Servidor</label>
              <div className="relative">
                <Server className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-zinc-500" />
                <input
                  type="text"
                  value={settings?.port || 5666}
                  disabled
                  className={`${inputClasses} pl-9 opacity-60 cursor-not-allowed bg-zinc-900/50`}
                />
              </div>
            </div>
          </div>
        </div>

        {/* AI Integration Section */}
        <div className="bg-surface rounded-2xl border border-border shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-border bg-zinc-900/50">
            <h3 className="font-semibold text-zinc-200 flex items-center gap-2">
              <Key className="w-4 h-4 text-indigo-400" />
              Integração IA (Groq)
            </h3>
          </div>
          <div className="p-6">
            <label className={labelClasses}>API Key</label>
            <input
              type="password"
              value={groqKey}
              onChange={(e) => setGroqKey(e.target.value)}
              placeholder="gsk_..."
              className={inputClasses}
            />
            <p className={helpClasses}>
              Usada para gerar insights financeiros automáticos e categorização
              por IA. Obtenha sua chave gratuita em console.groq.com.
            </p>
          </div>
        </div>

        {/* Synchronization Section */}
        <div className="bg-surface rounded-2xl border border-border shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-border bg-zinc-900/50 flex items-center justify-between">
            <h3 className="font-semibold text-zinc-200 flex items-center gap-2">
              <RefreshCw className="w-4 h-4 text-brand-500" />
              Sincronização
            </h3>
            <button
              type="button"
              onClick={handleSync}
              disabled={syncing || syncStatus?.is_running}
              className="flex items-center gap-2 px-3 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-xs font-medium rounded-lg border border-zinc-700 transition-colors disabled:opacity-50"
            >
              <RefreshCw
                className={`w-3.5 h-3.5 ${
                  syncing || syncStatus?.is_running
                    ? "animate-spin text-brand-400"
                    : ""
                }`}
              />
              Sincronizar Agora
            </button>
          </div>
          <div className="p-6 grid grid-cols-1 md:grid-cols-2 gap-6 items-start">
            <div>
              <label className={labelClasses}>Intervalo Automático</label>
              <div className="relative">
                <Clock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-zinc-500" />
                <select
                  value={syncInterval}
                  onChange={(e) => setSyncInterval(Number(e.target.value))}
                  className={`${inputClasses} pl-9 appearance-none`}
                >
                  <option value={30}>30 minutos</option>
                  <option value={60}>1 hora</option>
                  <option value={120}>2 horas</option>
                  <option value={360}>6 horas</option>
                  <option value={720}>12 horas</option>
                  <option value={1440}>Diário</option>
                </select>
              </div>
              <p className={helpClasses}>
                Frequência de atualização em background.
              </p>
            </div>

            <div className="bg-zinc-900/50 border border-zinc-800/80 rounded-xl p-4">
              <h4 className="text-xs font-semibold text-zinc-400 uppercase tracking-wider mb-3">
                Status do Último Sync
              </h4>
              {syncStatus?.last_sync ? (
                <div className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="text-zinc-500">Status</span>
                    <span
                      className={`font-medium ${
                        syncStatus.last_sync.status === "success"
                          ? "text-brand-400"
                          : syncStatus.last_sync.status === "running"
                            ? "text-blue-400"
                            : "text-rose-400"
                      }`}
                    >
                      {syncStatus.last_sync.status.toUpperCase()}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-500">Data</span>
                    <span className="text-zinc-200">
                      {new Date(syncStatus.last_sync.started_at).toLocaleString(
                        "pt-BR",
                      )}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-500">Novas Transações</span>
                    <span className="text-zinc-200 font-medium">
                      +{syncStatus.last_sync.transactions_added}
                    </span>
                  </div>
                  {syncStatus.last_sync.error_message && (
                    <div className="mt-3 p-2 bg-rose-500/10 text-rose-400 text-xs rounded border border-rose-500/20 break-words">
                      {syncStatus.last_sync.error_message}
                    </div>
                  )}
                </div>
              ) : (
                <p className="text-sm text-zinc-500">Nenhum sync registrado.</p>
              )}
            </div>
          </div>
        </div>

        {/* Action Bar */}
        <div className="flex justify-end pt-4">
          <button
            type="submit"
            disabled={saving}
            className="flex items-center gap-2 px-6 py-2.5 bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white font-medium rounded-lg shadow-sm shadow-brand-900/20 transition-all"
          >
            {saving ? (
              <RefreshCw className="w-4 h-4 animate-spin" />
            ) : (
              <Save className="w-4 h-4" />
            )}
            {saving ? "Salvando..." : "Salvar Configurações"}
          </button>
        </div>
      </form>
    </div>
  );
}
