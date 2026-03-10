import { Outlet } from "react-router-dom";
import Sidebar from "./Sidebar";

export default function Layout() {
  return (
    <div className="flex h-screen bg-transparent text-zinc-200 overflow-hidden font-sans selection:bg-brand-500/30 relative">
      {/* Dynamic Animated Background from NanoBanana */}
      <div className="absolute inset-0 -z-30 pointer-events-none">
        <img src="/img/bg.png" alt="" className="w-full h-full object-cover opacity-60" />
      </div>
      <div className="absolute inset-0 bg-black/60 backdrop-blur-[2px] -z-20 pointer-events-none" />

      {/* Hero abstract sprites */}
      <div className="absolute top-0 right-0 w-full h-full overflow-hidden pointer-events-none -z-10">
        <img 
          src="/img/sprite.png" 
          alt="" 
          className="absolute -top-32 -right-32 w-[600px] h-[600px] object-cover opacity-20 transform rotate-12 drop-shadow-[0_0_100px_transparent] animate-pulse blur-[1px]" 
        />
        <div className="absolute top-1/4 right-1/4 w-96 h-96 bg-brand-500/10 rounded-full blur-[100px]" />
      </div>

      <Sidebar />

      <main className="flex-1 flex flex-col min-w-0 h-full relative z-0">
        <div className="absolute top-0 left-0 right-0 h-64 bg-gradient-to-b from-brand-900/20 via-black/10 to-transparent pointer-events-none -z-10" />

        <div className="flex-1 overflow-y-auto overflow-x-hidden scrollbar-thin relative z-10">
          <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8 py-8 md:py-10 pb-24">
            <Outlet />
          </div>
        </div>
      </main>
    </div>
  );
}

