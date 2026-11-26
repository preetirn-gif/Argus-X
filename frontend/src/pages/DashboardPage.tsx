import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Cpu,
  Eye,
  Film,
  Gauge,
  RefreshCw,
  ScanSearch,
  ShieldCheck,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import { StatusPill } from "../components/IdentityBadge";
import type { DashboardOverview } from "../types/api";

export function DashboardPage() {
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const res = await api.getDashboard();
      setData(res);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, []);

  const kpis = data?.kpis;

  const cards = [
    {
      label: "Total Detected Objects",
      value: kpis ? kpis.total_detected_objects.toLocaleString() : "0",
      sub: `${kpis?.total_tracks ?? 0} unique track identities`,
      icon: ScanSearch,
      accent: "from-blue-500/20 to-cyan-500/10 text-cyan-300 border-cyan-400/25",
    },
    {
      label: "Currently Active Tracks",
      value: kpis ? String(kpis.active_tracks) : "0",
      sub: `${kpis?.uncertain_tracks ?? 0} uncertain matches held`,
      icon: Eye,
      accent: "from-emerald-500/20 to-teal-500/10 text-emerald-300 border-emerald-400/25",
    },
    {
      label: "Temporarily Lost Tracks",
      value: kpis ? String(kpis.lost_tracks) : "0",
      sub: "Retained in Identity Memory",
      icon: AlertTriangle,
      accent: "from-rose-500/20 to-orange-500/10 text-rose-300 border-rose-400/25",
    },
    {
      label: "Re-Identified Tracks",
      value: kpis ? String(kpis.reidentified_tracks) : "0",
      sub: "Appearance + motion recovered",
      icon: RefreshCw,
      accent: "from-cyan-500/25 to-blue-500/10 text-cyan-300 border-cyan-400/30",
    },
    {
      label: "Avg Detection Confidence",
      value: kpis ? `${(kpis.avg_confidence * 100).toFixed(1)}%` : "0.0%",
      sub: "Across processed sessions",
      icon: ShieldCheck,
      accent: "from-indigo-500/20 to-blue-500/10 text-blue-300 border-blue-400/25",
    },
    {
      label: "Processing FPS",
      value: kpis ? `${kpis.processing_fps.toFixed(1)}` : "0.0",
      sub: `${kpis?.total_videos ?? 0} uploaded videos`,
      icon: Gauge,
      accent: "from-sky-500/20 to-cyan-500/10 text-sky-300 border-sky-400/25",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-white">
            Tracking Operations Dashboard
          </h2>
          <p className="mt-1 text-sm text-slate-400">
            Live telemetry aggregated directly from YOLOv8 inference, Kalman motion tracking, and SQLite Identity Memory.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button onClick={load} className="argus-btn-secondary">
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
          <Link to="/videos" className="argus-btn-primary">
            <Film className="h-4 w-4" />
            Upload &amp; Track Video
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-4 text-sm text-rose-200">
          Backend error: {error}
        </div>
      )}

      {/* 6 KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="argus-card-hover p-5">
              <div className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    {card.label}
                  </p>
                  <p className="mt-2 font-mono text-3xl font-bold text-white">
                    {loading && !data ? "..." : card.value}
                  </p>
                  <p className="mt-1.5 text-xs text-slate-400">{card.sub}</p>
                </div>
                <div
                  className={`flex h-11 w-11 items-center justify-center rounded-xl border bg-gradient-to-br ${card.accent}`}
                >
                  <Icon className="h-5 w-5" />
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="argus-card p-5 xl:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-base font-semibold text-white">Tracking Activity Timeline</h3>
              <p className="text-xs text-slate-400">
                Active, Lost, Re-identified, and Uncertain tracks across sampled frames
              </p>
            </div>
            <Activity className="h-4 w-4 text-cyan-400" />
          </div>

          {data?.tracking_activity && data.tracking_activity.length > 0 ? (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.tracking_activity}>
                  <defs>
                    <linearGradient id="activeGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#10b981" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="reidGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#06b6d4" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(56,189,248,0.1)" />
                  <XAxis dataKey="time_sec" stroke="#64748b" fontSize={11} tickFormatter={(v) => `${v}s`} />
                  <YAxis stroke="#64748b" fontSize={11} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#081020",
                      borderColor: "rgba(56,189,248,0.3)",
                      borderRadius: "12px",
                      fontSize: "12px",
                    }}
                  />
                  <Area type="monotone" dataKey="active" name="Active" stroke="#10b981" fill="url(#activeGrad)" strokeWidth={2} />
                  <Area type="monotone" dataKey="reidentified" name="Re-identified" stroke="#06b6d4" fill="url(#reidGrad)" strokeWidth={2} />
                  <Area type="monotone" dataKey="lost" name="Lost" stroke="#f43f5e" fillOpacity={0} strokeWidth={1.8} />
                  <Area type="monotone" dataKey="uncertain" name="Uncertain" stroke="#f59e0b" fillOpacity={0} strokeWidth={1.8} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-72 flex-col items-center justify-center rounded-xl border border-dashed border-sky-400/20 bg-[#070d1c] text-center">
              <Cpu className="mb-2 h-8 w-8 text-slate-500" />
              <p className="text-sm font-medium text-slate-300">No tracking timeline recorded yet</p>
              <p className="mt-1 text-xs text-slate-500">
                Upload and process a video in Video Studio to visualize frame-by-frame tracking states.
              </p>
            </div>
          )}
        </div>

        <div className="argus-card p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-base font-semibold text-white">Object Distribution</h3>
              <p className="text-xs text-slate-400">Tracked identities by detected class</p>
            </div>
          </div>

          {data?.object_distribution && data.object_distribution.length > 0 ? (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.object_distribution} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(56,189,248,0.1)" />
                  <XAxis type="number" stroke="#64748b" fontSize={11} allowDecimals={false} />
                  <YAxis dataKey="category" type="category" stroke="#cbd5e1" fontSize={12} width={85} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#081020",
                      borderColor: "rgba(56,189,248,0.3)",
                      borderRadius: "12px",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="count" name="Tracks" fill="#3b82f6" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-72 flex-col items-center justify-center rounded-xl border border-dashed border-sky-400/20 bg-[#070d1c] text-center">
              <p className="text-sm font-medium text-slate-300">No object classes tracked yet</p>
              <p className="mt-1 text-xs text-slate-500">Class counts populate automatically after processing.</p>
            </div>
          )}
        </div>
      </div>

      {/* Bottom Feed & Recent Videos */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="argus-card p-5">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-base font-semibold text-white">Recent Tracking &amp; Re-ID Activity</h3>
            <Link to="/tracks" className="inline-flex items-center gap-1 text-xs font-medium text-cyan-400 hover:text-cyan-300">
              Inspect Memory <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {data?.recent_activity && data.recent_activity.length > 0 ? (
            <div className="space-y-2.5">
              {data.recent_activity.slice(0, 6).map((item) => (
                <div
                  key={item.id}
                  className="flex items-start justify-between gap-3 rounded-xl border border-sky-400/10 bg-[#070d1c] p-3"
                >
                  <div className="flex items-start gap-3">
                    <span
                      className="mt-1 h-3 w-3 shrink-0 rounded-full ring-2 ring-white/15"
                      style={{ backgroundColor: item.color_hex }}
                    />
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-slate-100">{item.identity}</span>
                        <span className="text-[11px] text-slate-400">({item.color_name})</span>
                      </div>
                      <p className="mt-0.5 text-xs text-slate-400">{item.message}</p>
                    </div>
                  </div>
                  <StatusPill status={item.status} />
                </div>
              ))}
            </div>
          ) : (
            <p className="rounded-xl border border-dashed border-sky-400/15 bg-[#070d1c] p-6 text-center text-xs text-slate-500">
              No identity events recorded yet.
            </p>
          )}
        </div>

        <div className="argus-card p-5">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-base font-semibold text-white">Recent Uploaded Videos</h3>
            <Link to="/videos" className="inline-flex items-center gap-1 text-xs font-medium text-cyan-400 hover:text-cyan-300">
              Open Studio <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {data?.recent_videos && data.recent_videos.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-sky-400/15 text-slate-400">
                    <th className="pb-2.5 font-semibold">Video</th>
                    <th className="pb-2.5 font-semibold">Status</th>
                    <th className="pb-2.5 font-semibold">Tracks</th>
                    <th className="pb-2.5 font-semibold">Re-ID</th>
                    <th className="pb-2.5 font-semibold">FPS</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-sky-400/10">
                  {data.recent_videos.map((v) => (
                    <tr key={v.id} className="hover:bg-slate-800/30">
                      <td className="py-2.5 font-medium text-slate-200">{v.original_filename}</td>
                      <td className="py-2.5">
                        <StatusPill status={v.status} />
                      </td>
                      <td className="py-2.5 font-mono text-slate-300">{v.total_tracks}</td>
                      <td className="py-2.5 font-mono text-cyan-300">{v.recovered_tracks}</td>
                      <td className="py-2.5 font-mono text-slate-300">{v.avg_fps.toFixed(1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="rounded-xl border border-dashed border-sky-400/15 bg-[#070d1c] p-6 text-center text-xs text-slate-500">
              No videos uploaded yet. Head to Video Studio to upload your first sequence.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
