import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Eye,
  FileSpreadsheet,
  Film,
  LayoutDashboard,
  Menu,
  Radar,
  X,
} from "lucide-react";
import { api } from "../api/client";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/videos", label: "Video Studio", icon: Film },
  { to: "/tracks", label: "Identity Memory", icon: Eye },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
  { to: "/reports", label: "Reports", icon: FileSpreadsheet },
];

export function Layout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);

  useEffect(() => {
    let mounted = true;
    const check = async () => {
      try {
        await api.health();
        if (mounted) setBackendOnline(true);
      } catch {
        if (mounted) setBackendOnline(false);
      }
    };
    check();
    const timer = setInterval(check, 12000);
    return () => {
      mounted = false;
      clearInterval(timer);
    };
  }, []);

  const SidebarContent = () => (
    <div className="flex h-full flex-col justify-between p-5">
      <div>
        <div className="mb-8 flex items-center gap-3 px-1">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-cyan-400 shadow-lg shadow-cyan-500/25">
            <Radar className="h-5 w-5 text-white" />
          </div>
          <div>
            <div className="text-base font-extrabold tracking-wider text-white">
              ARGUS<span className="text-cyan-400">-X</span>
            </div>
            <div className="text-[11px] font-medium text-slate-400">
              MOT &amp; Re-ID Engine
            </div>
          </div>
        </div>

        <nav className="space-y-1.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all ${
                    isActive
                      ? "border border-cyan-400/35 bg-gradient-to-r from-blue-600/25 to-cyan-500/15 text-cyan-200 shadow-glow"
                      : "border border-transparent text-slate-400 hover:bg-[#101c36] hover:text-slate-100"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>

      <div className="rounded-2xl border border-sky-400/15 bg-[#070e1d] p-4">
        <div className="mb-2 flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Engine Status
          </span>
          <Activity
            className={`h-4 w-4 ${
              backendOnline ? "text-emerald-400" : backendOnline === false ? "text-rose-400" : "text-slate-400"
            }`}
          />
        </div>
        <div className="flex items-center gap-2 text-xs font-medium">
          <span
            className={`h-2 w-2 rounded-full ${
              backendOnline
                ? "bg-emerald-400 shadow-[0_0_8px_#34d399]"
                : backendOnline === false
                ? "bg-rose-400"
                : "bg-slate-500"
            }`}
          />
          <span className="text-slate-200">
            {backendOnline
              ? "FastAPI + YOLO Online"
              : backendOnline === false
              ? "Backend Disconnected"
              : "Connecting..."}
          </span>
        </div>
        <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
          Kalman motion + ByteTrack association + Appearance Re-ID memory
        </p>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#060b16] text-slate-100">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-sky-400/15 bg-[#081020]/95 lg:block">
        <div className="sticky top-0 h-screen">
          <SidebarContent />
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 w-64 border-r border-sky-400/20 bg-[#081020]">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-4 rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
              aria-label="Close navigation"
            >
              <X className="h-5 w-5" />
            </button>
            <SidebarContent />
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-sky-400/10 bg-[#060b16]/85 px-4 py-3 backdrop-blur-md lg:px-8">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-xl border border-sky-400/20 bg-[#0b1326] p-2 text-slate-300 lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <h1 className="text-sm font-semibold tracking-wide text-slate-200 sm:text-base">
                ARGUS-X Vision Command
              </h1>
              <p className="hidden text-xs text-slate-500 sm:block">
                Multi-Object Tracking, Kalman Motion Estimation &amp; Long-Term Identity Recovery
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <span className="hidden rounded-full border border-cyan-400/25 bg-cyan-500/10 px-3 py-1 font-mono text-xs text-cyan-300 sm:inline-flex">
              ID · LETTER · COLOR
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8">
          <div className="mx-auto max-w-7xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
