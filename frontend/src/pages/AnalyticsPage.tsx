import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import { CombinedIdentityBadge } from "../components/IdentityBadge";
import type { AnalyticsResponse } from "../types/api";

export function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsResponse | null>(null);
  const [sessionId, setSessionId] = useState<number | undefined>(undefined);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .getAnalytics(sessionId ? { session_id: sessionId } : undefined)
      .then(setData)
      .finally(() => setLoading(false));
  }, [sessionId]);

  const m = data?.metrics;

  const statTiles = [
    { label: "Total Tracks", value: m?.total_tracks ?? 0, tone: "text-white" },
    { label: "Active Tracks", value: m?.active_tracks ?? 0, tone: "text-emerald-300" },
    { label: "Lost Tracks", value: m?.lost_tracks ?? 0, tone: "text-rose-300" },
    { label: "Recovered Tracks", value: m?.recovered_tracks ?? 0, tone: "text-cyan-300" },
    { label: "ID Switches", value: m?.id_switches ?? 0, tone: "text-amber-300" },
    {
      label: "Avg Confidence",
      value: `${((m?.avg_confidence ?? 0) * 100).toFixed(1)}%`,
      tone: "text-blue-300",
    },
    { label: "Measured FPS", value: (m?.fps ?? 0).toFixed(1), tone: "text-sky-300" },
    {
      label: "Avg Track Duration",
      value: `${(m?.avg_duration_sec ?? 0).toFixed(2)}s`,
      tone: "text-indigo-300",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-white">
            Tracking &amp; Re-Identification Analytics
          </h2>
          <p className="mt-1 text-sm text-slate-400">
            Measured session metrics, object tracking duration, confidence consistency, and identity recovery audit.
          </p>
        </div>

        <select
          value={sessionId ?? ""}
          onChange={(e) => setSessionId(e.target.value ? Number(e.target.value) : undefined)}
          className="argus-input w-full sm:w-72"
        >
          <option value="">All Processing Sessions</option>
          {data?.sessions.map((s) => (
            <option key={s.id} value={s.id}>
              Session #{s.id} · {s.video_name} ({s.model_name})
            </option>
          ))}
        </select>
      </div>

      {/* 8 Metric Cards */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {statTiles.map((tile) => (
          <div key={tile.label} className="argus-card p-4">
            <div className="text-xs font-medium uppercase tracking-wider text-slate-400">
              {tile.label}
            </div>
            <div className={`mt-2 font-mono text-2xl font-bold ${tile.tone}`}>
              {loading && !data ? "..." : tile.value}
            </div>
          </div>
        ))}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="argus-card p-5">
          <h3 className="mb-1 text-base font-semibold text-white">Object Tracking Duration</h3>
          <p className="mb-4 text-xs text-slate-400">
            Observed lifespan in seconds per tracked identity
          </p>
          {data?.duration_distribution && data.duration_distribution.length > 0 ? (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.duration_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(56,189,248,0.1)" />
                  <XAxis dataKey="label" stroke="#64748b" fontSize={10} interval={0} angle={-20} textAnchor="end" height={55} />
                  <YAxis stroke="#64748b" fontSize={11} unit="s" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#081020",
                      borderColor: "rgba(56,189,248,0.3)",
                      borderRadius: "12px",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="duration_sec" name="Duration (s)" radius={[6, 6, 0, 0]}>
                    {data.duration_distribution.map((entry, idx) => (
                      <Cell key={idx} fill={entry.color_hex || "#3b82f6"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="py-20 text-center text-xs text-slate-500">No track duration data available yet.</p>
          )}
        </div>

        <div className="argus-card p-5">
          <h3 className="mb-1 text-base font-semibold text-white">Detections vs Active &amp; Lost Tracks</h3>
          <p className="mb-4 text-xs text-slate-400">Frame-level trajectory continuity</p>
          {data?.frame_metrics && data.frame_metrics.length > 0 ? (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.frame_metrics}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(56,189,248,0.1)" />
                  <XAxis dataKey="frame" stroke="#64748b" fontSize={11} />
                  <YAxis stroke="#64748b" fontSize={11} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#081020",
                      borderColor: "rgba(56,189,248,0.3)",
                      borderRadius: "12px",
                      fontSize: "12px",
                    }}
                  />
                  <Line type="monotone" dataKey="detections" name="Detections" stroke="#3b82f6" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="active" name="Active" stroke="#10b981" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="lost" name="Lost" stroke="#f43f5e" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="reidentified" name="Re-ID" stroke="#06b6d4" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="py-20 text-center text-xs text-slate-500">No frame metrics recorded yet.</p>
          )}
        </div>
      </div>

      {/* Category Breakdown & Re-ID Events */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="argus-card p-5">
          <h3 className="mb-3 text-base font-semibold text-white">Category Breakdown</h3>
          {data?.category_breakdown && data.category_breakdown.length > 0 ? (
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-sky-400/15 text-slate-400">
                  <th className="pb-2">Category</th>
                  <th className="pb-2">Tracks</th>
                  <th className="pb-2">Re-ID Recoveries</th>
                  <th className="pb-2">Avg Confidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-sky-400/10">
                {data.category_breakdown.map((row) => (
                  <tr key={row.category}>
                    <td className="py-2.5 font-semibold text-white">{row.category}</td>
                    <td className="py-2.5 font-mono text-slate-300">{row.tracks}</td>
                    <td className="py-2.5 font-mono text-cyan-300">{row.reidentified}</td>
                    <td className="py-2.5 font-mono text-emerald-300">{row.avg_confidence_pct}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="text-xs text-slate-500">No categories recorded.</p>
          )}
        </div>

        <div className="argus-card p-5">
          <h3 className="mb-3 text-base font-semibold text-white">Re-Identification Recovery Audit</h3>
          {data?.reid_events && data.reid_events.length > 0 ? (
            <div className="max-h-64 space-y-2 overflow-y-auto">
              {data.reid_events.map((ev, idx) => (
                <div
                  key={idx}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-cyan-400/20 bg-[#070d1c] p-3 text-xs"
                >
                  <CombinedIdentityBadge
                    category={ev.category ?? "Object"}
                    letterLabel={ev.letter_label ?? "?"}
                    trackNumber={ev.track_number ?? 0}
                    colorName={ev.color_name ?? "Cyan"}
                    colorHex={ev.color_hex ?? "#06b6d4"}
                  />
                  <div className="font-mono text-[11px] text-slate-300">
                    Frame #{ev.recovered_at_frame} · Gap {ev.lost_for_frames}f · Score{" "}
                    <span className="text-cyan-300">{ev.combined_score.toFixed(3)}</span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">No Re-Identification events recorded in this scope.</p>
          )}
        </div>
      </div>
    </div>
  );
}
