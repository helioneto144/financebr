import { Outlet } from "react-router-dom";
import Sidebar from "./Sidebar";

export default function Layout() {
  return (
    <div className="flex h-screen bg-background text-zinc-200 overflow-hidden font-sans selection:bg-brand-500/30">
      {/*
        Sidebar takes a fixed width on desktop.
        It is hidden on mobile by default (controlled inside Sidebar.tsx).
      */}
      <Sidebar />

      {/*
        Main content area.
        It scrolls independently from the sidebar.
      */}
      <main className="flex-1 flex flex-col min-w-0 h-full relative z-0">
        {/*
          Top ambient gradient to give that premium SaaS feel
        */}
        <div className="absolute top-0 left-0 right-0 h-64 bg-gradient-to-b from-brand-900/10 to-transparent pointer-events-none -z-10" />

        <div className="flex-1 overflow-y-auto overflow-x-hidden scrollbar-thin relative z-10">
          <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8 py-8 md:py-10 pb-24">
            <Outlet />
          </div>
        </div>
      </main>
    </div>
  );
}
