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
    <aside className="w-64 flex-shrink-0 h-screen bg-surface border-r border-border flex flex-col text-sm relative z-[99999] pointer-events-auto">
      {/* Brand Header */}
      <div className="h-16 flex items-center px-6 border-b border-border/50">
        <div className="flex items-center gap-3 text-zinc-100 font-semibold tracking-tight">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-brand-600 to-brand-400 flex items-center justify-center shadow-lg shadow-brand-500/20">
            <BarChart3 className="w-4 h-4 text-white" strokeWidth={2.5} />
          </div>
          <span className="text-lg">FinanceBR</span>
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
                "flex items-center gap-3 px-3 py-2 rounded-md font-medium transition-all duration-200 group relative z-[999999] pointer-events-auto",
                isActive
                  ? "text-zinc-100 bg-zinc-800/50 shadow-glass"
                  : "text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800/30",
              )}
            >
              {/* Active Indicator Line */}
              {isActive && (
                <div className="absolute left-0 top-1/2 -translate-y-1/2 w-1 h-5 bg-brand-500 rounded-r-full" />
              )}

              <Icon
                className={cn(
                  "w-5 h-5 transition-colors",
                  isActive
                    ? "text-brand-500"
                    : "text-zinc-500 group-hover:text-zinc-400",
                )}
                strokeWidth={isActive ? 2 : 1.5}
              />
              {item.label}

              {/* Special badge for AI Insights */}
              {item.label === "AI Insights" && (
                <span className="ml-auto text-[10px] uppercase tracking-wider font-bold bg-indigo-500/10 text-indigo-400 px-1.5 py-0.5 rounded border border-indigo-500/20">
                  Beta
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      {/* Footer User Profile (Static for now) */}
      <div className="p-4 border-t border-border/50">
        <div className="flex items-center gap-3 px-2 py-2 rounded-md hover:bg-zinc-800/30 transition-colors cursor-pointer">
          <div className="w-8 h-8 rounded-full bg-zinc-800 border border-zinc-700 flex items-center justify-center text-xs font-semibold text-zinc-300">
            H
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-zinc-200 font-medium truncate">Hélio</p>
            <p className="text-zinc-500 text-xs truncate">Plano Free</p>
          </div>
        </div>
      </div>
    </aside>
  );
}
