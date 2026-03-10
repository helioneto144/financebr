import {
  BarChart3,
  CreditCard,
  Folders,
  LayoutDashboard,
  Settings,
  Sparkles,
} from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const NAV_ITEMS = [
  { path: "/", label: "Dashboard", icon: LayoutDashboard },
  { path: "/transactions", label: "Transações", icon: CreditCard },
  { path: "/categories", label: "Categorias", icon: Folders },
  { path: "/insights", label: "AI Insights", icon: Sparkles },
  { path: "/settings", label: "Configurações", icon: Settings },
];

export default function Sidebar() {
  const location = useLocation();

  return (
    <aside className="w-64 flex-shrink-0 h-screen bg-zinc-950/40 backdrop-blur-2xl border-r border-white/5 flex flex-col text-sm relative z-[99999] pointer-events-auto shadow-[4px_0_24px_rgba(0,0,0,0.5)]">
      {/* Ambient glowing orb for the sidebar */}
      <div className="absolute top-0 left-0 w-full h-32 bg-brand-500/10 rounded-full blur-[60px] pointer-events-none -z-10" />
      
      {/* Brand Header */}
      <div className="h-16 flex items-center px-6 border-b border-white/5 relative">
        <div className="flex items-center gap-3 text-zinc-100 font-semibold tracking-tight">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-brand-600 to-brand-400 flex items-center justify-center shadow-[0_0_15px_rgba(16,185,129,0.4)] overflow-hidden relative group cursor-pointer">
            <div className="absolute inset-0 bg-white/20 opacity-0 group-hover:opacity-100 transition-opacity" />
            <BarChart3 className="w-4 h-4 text-white relative z-10" strokeWidth={2.5} />
          </div>
          <span className="text-lg bg-clip-text text-transparent bg-gradient-to-r from-white to-zinc-400 font-bold">FinanceBR</span>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-6 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = location.pathname === item.path;

          return (
            <Link
              key={item.path}
              to={item.path}
              className={cn(
                "flex items-center gap-3 px-3 py-2.5 rounded-lg font-medium transition-all duration-300 group relative z-[999999] pointer-events-auto overflow-hidden",
                isActive
                  ? "text-white bg-white/10 shadow-[inset_0_1px_1px_rgba(255,255,255,0.1)] border border-white/5"
                  : "text-zinc-400 hover:text-zinc-200 hover:bg-white/5 border border-transparent",
              )}
            >
              {/* Active Indicator Line */}
              {isActive && (
                <div className="absolute left-0 top-1/2 -translate-y-1/2 w-1 h-6 bg-brand-400 shadow-[0_0_10px_rgba(52,211,153,0.8)] rounded-r-full" />
              )}

              {isActive && (
                <div className="absolute inset-0 bg-gradient-to-r from-brand-500/10 to-transparent opacity-50 pointer-events-none" />
              )}

              <Icon
                className={cn(
                  "w-5 h-5 transition-all duration-300 relative z-10",
                  isActive
                    ? "text-brand-400 drop-shadow-[0_0_8px_rgba(52,211,153,0.8)]"
                    : "text-zinc-500 group-hover:text-zinc-300",
                )}
                strokeWidth={isActive ? 2 : 1.5}
              />
              <span className="relative z-10">{item.label}</span>

              {/* Special badge for AI Insights */}
              {item.label === "AI Insights" && (
                <span className="ml-auto relative z-10 text-[10px] uppercase tracking-wider font-bold bg-indigo-500/20 text-indigo-300 px-1.5 py-0.5 rounded border border-indigo-500/30 shadow-[0_0_8px_rgba(99,102,241,0.3)] group-hover:bg-indigo-500/30 transition-colors">
                  Beta
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      {/* Footer User Profile */}
      <div className="p-4 border-t border-white/5 bg-black/20">
        <div className="flex items-center gap-3 px-2 py-2 rounded-lg hover:bg-white/10 transition-all duration-300 cursor-pointer border border-transparent hover:border-white/5 group">
          <div className="w-8 h-8 rounded-full bg-gradient-to-br from-zinc-700 to-zinc-900 border border-zinc-600 flex items-center justify-center text-xs font-bold text-white shadow-inner group-hover:shadow-[0_0_10px_rgba(255,255,255,0.1)] transition-shadow">
            H
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-zinc-200 font-medium truncate group-hover:text-white transition-colors">Hélio</p>
            <p className="text-zinc-500 text-xs truncate group-hover:text-brand-400 transition-colors">Plano Free</p>
          </div>
        </div>
      </div>
    </aside>
  );
}
