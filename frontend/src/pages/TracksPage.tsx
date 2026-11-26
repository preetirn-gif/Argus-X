import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Compass, Cpu, Database, History, ShieldAlert } from "lucide-react";
import { api } from "../api/client";
import { CombinedIdentityBadge, StatusPill } from "../components/IdentityBadge";
import { TrajectoryViewer } from "../components/TrajectoryViewer";
import type {
  IdentityMemoryItem,
  ObjectTrack,
  TrackDetailResponse,
  VideoRecord,
} from "../types/api";

const STATUS_FILTERS = ["All", "Active", "Re-identified", "Lost", "Uncertain"] as const;

export function TracksPage() {
  const [searchParams] = useSearchParams();
  const initialVideoId = searchParams.get("videoId");

  const [videos, setVideos] = useState<VideoRecord[]>([]);
  const [selectedVideoId, setSelectedVideoId] = useState<number | undefined>(
    initialVideoId ? Number(initialVideoId) : undefined
  );
  const [statusFilter, setStatusFilter] = useState<string>("All");
  const [tracks, setTracks] = useState<ObjectTrack[]>([]);
  const [memories, setMemories] = useState<IdentityMemoryItem[]>([]);
  const [selectedTrackId, setSelectedTrackId] = useState<number | null>(null);
  const [trackDetail, setTrackDetail] = useState<TrackDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.listVideos().then((res) => {
      setVideos(res.videos);
      if (!selectedVideoId && res.videos.length > 0) {
        const processed = res.videos.find((v) => v.latest_session_id) ?? res.videos[0];
        setSelectedVideoId(processed.id);
      }
    });
  }, []);

  useEffect(() => {
    let active = true;
    setLoading(true);
    Promise.all([
      api.listTracks({ video_id: selectedVideoId, status: statusFilter }),
      api.listIdentityMemory({ video_id: selectedVideoId, status: statusFilter }),
    ])
      .then(([tRes, mRes]) => {
        if (!active) return;
        setTracks(tRes.tracks);
        setMemories(mRes.memories);
        if (tRes.tracks.length > 0) {
          setSelectedTrackId((prev) =>
            prev && tRes.tracks.some((t) => t.id === prev) ? prev : tRes.tracks[0].id
          );
        } else {
          setSelectedTrackId(null);
          setTrackDetail(null);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedVideoId, statusFilter]);

  useEffect(() => {
    if (!selectedTrackId) {
      setTrackDetail(null);
      return;
    }
    api.getTrackHistory(selectedTrackId).then(setTrackDetail).catch(() => setTrackDetail(null));
  }, [selectedTrackId]);

  const currentVideo = videos.find((v) => v.id === selectedVideoId);

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-white">
            Combined Identities &amp; Identity Memory
          </h2>
          <p className="mt-1 text-sm text-slate-400">
            Inspect persistent 3-feature track IDs (Number + Letter + Color), Kalman motion trajectories, and Re-ID recovery logs.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            value={selectedVideoId ?? ""}
            onChange={(e) => setSelectedVideoId(e.target.value ? Number(e.target.value) : undefined)}
            className="argus-input w-64"
          >
            {videos.map((v) => (
              <option key={v.id} value={v.id}>
                {v.original_filename}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* State Filter Pills */}
      <div className="flex flex-wrap items-center gap-2">
        {STATUS_FILTERS.map((st) => (
          <button
            key={st}
            onClick={() => setStatusFilter(st)}
            className={`rounded-xl border px-3.5 py-1.5 text-xs font-semibold transition ${
              statusFilter === st
                ? "border-cyan-400/50 bg-cyan-500/20 text-cyan-200"
                : "border-sky-400/15 bg-[#0b1326] text-slate-400 hover:text-white"
            }`}
          >
            {st}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Track Roster */}
        <div className="argus-card p-5 xl:col-span-7">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="flex items-center gap-2 text-base font-semibold text-white">
              <Database className="h-4 w-4 text-cyan-400" />
              Tracked Object Identities ({tracks.length})
            </h3>
          </div>

          {loading ? (
            <p className="py-12 text-center text-sm text-slate-400">Loading tracks...</p>
          ) : tracks.length === 0 ? (
            <p className="rounded-xl border border-dashed border-sky-400/15 bg-[#070d1c] p-8 text-center text-xs text-slate-500">
              No tracks match the current filter for this video.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-sky-400/15 text-slate-400">
                    <th className="pb-2.5 font-semibold">Combined Identity</th>
                    <th className="pb-2.5 font-semibold">Status</th>
                    <th className="pb-2.5 font-semibold">Frames</th>
                    <th className="pb-2.5 font-semibold">Duration</th>
                    <th className="pb-2.5 font-semibold">Conf</th>
                    <th className="pb-2.5 font-semibold">Re-IDs</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-sky-400/10">
                  {tracks.map((t) => (
                    <tr
                      key={t.id}
                      onClick={() => setSelectedTrackId(t.id)}
                      className={`cursor-pointer transition ${
                        t.id === selectedTrackId
                          ? "bg-blue-600/20"
                          : "hover:bg-slate-800/30"
                      }`}
                    >
                      <td className="py-2.5 pr-2">
                        <CombinedIdentityBadge
                          category={t.category}
                          letterLabel={t.letter_label}
                          trackNumber={t.track_number}
                          colorName={t.color_name}
                          colorHex={t.color_hex}
                        />
                      </td>
                      <td className="py-2.5">
                        <StatusPill status={t.status} />
                      </td>
                      <td className="py-2.5 font-mono text-slate-300">
                        {t.first_frame}&rarr;{t.last_frame} ({t.total_frames_seen})
                      </td>
                      <td className="py-2.5 font-mono text-slate-300">{t.duration_sec.toFixed(2)}s</td>
                      <td className="py-2.5 font-mono text-emerald-300">
                        {(t.avg_confidence * 100).toFixed(1)}%
                      </td>
                      <td className="py-2.5 font-mono text-cyan-300">{t.reid_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Trajectory & Identity Memory Inspector */}
        <div className="space-y-6 xl:col-span-5">
          {trackDetail ? (
            <>
              <div className="argus-card p-5">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <CombinedIdentityBadge
                    category={trackDetail.track.category}
                    letterLabel={trackDetail.track.letter_label}
                    trackNumber={trackDetail.track.track_number}
                    colorName={trackDetail.track.color_name}
                    colorHex={trackDetail.track.color_hex}
                  />
                  <StatusPill status={trackDetail.track.status} />
                </div>

                <TrajectoryViewer
                  history={trackDetail.history}
                  colorHex={trackDetail.track.color_hex}
                  frameWidth={currentVideo?.width ?? 1280}
                  frameHeight={currentVideo?.height ?? 720}
                  predictedBbox={trackDetail.identity_memory?.predicted_bbox}
                />

                {trackDetail.identity_memory?.velocity && (
                  <div className="mt-4 grid grid-cols-3 gap-2.5">
                    <div className="rounded-xl border border-sky-400/15 bg-[#070d1c] p-3">
                      <div className="flex items-center gap-1 text-[11px] text-slate-400">
                        <Compass className="h-3.5 w-3.5 text-cyan-400" /> Velocity
                      </div>
                      <div className="mt-1 font-mono text-xs font-semibold text-white">
                        ({trackDetail.identity_memory.velocity.vx.toFixed(1)},{" "}
                        {trackDetail.identity_memory.velocity.vy.toFixed(1)}) px/f
                      </div>
                    </div>
                    <div className="rounded-xl border border-sky-400/15 bg-[#070d1c] p-3">
                      <div className="text-[11px] text-slate-400">Speed</div>
                      <div className="mt-1 font-mono text-xs font-semibold text-cyan-300">
                        {trackDetail.identity_memory.velocity.speed.toFixed(2)} px/f
                      </div>
                    </div>
                    <div className="rounded-xl border border-sky-400/15 bg-[#070d1c] p-3">
                      <div className="text-[11px] text-slate-400">Heading</div>
                      <div className="mt-1 font-mono text-xs font-semibold text-white">
                        {trackDetail.identity_memory.velocity.heading_deg.toFixed(1)}&deg;
                      </div>
                    </div>
                  </div>
                )}
              </div>

              <div className="argus-card p-5">
                <h4 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
                  <Cpu className="h-4 w-4 text-cyan-400" />
                  Identity Memory Record
                </h4>

                {trackDetail.identity_memory ? (
                  <div className="space-y-3 text-xs">
                    <div className="grid grid-cols-2 gap-2 rounded-xl border border-sky-400/10 bg-[#070d1c] p-3">
                      <div>
                        <span className="text-slate-400">First Observed:</span>{" "}
                        <span className="font-mono text-slate-100">
                          Frame #{trackDetail.identity_memory.first_observed_frame}
                        </span>
                      </div>
                      <div>
                        <span className="text-slate-400">Last Observed:</span>{" "}
                        <span className="font-mono text-slate-100">
                          Frame #{trackDetail.identity_memory.last_observed_frame}
                        </span>
                      </div>
                      <div>
                        <span className="text-slate-400">Aspect Ratio:</span>{" "}
                        <span className="font-mono text-slate-100">
                          {trackDetail.identity_memory.appearance_summary?.aspect_ratio ?? "N/A"}
                        </span>
                      </div>
                      <div>
                        <span className="text-slate-400">Feature Dims:</span>{" "}
                        <span className="font-mono text-cyan-300">
                          {trackDetail.identity_memory.appearance_summary?.feature_dims ?? 0}D
                        </span>
                      </div>
                    </div>

                    {trackDetail.identity_memory.appearance_summary?.dominant_rgb && (
                      <div className="flex items-center justify-between rounded-xl border border-sky-400/10 bg-[#070d1c] p-3">
                        <span className="text-slate-400">Appearance Dominant RGB</span>
                        <div className="flex items-center gap-2 font-mono text-slate-200">
                          <span
                            className="h-4 w-4 rounded border border-white/20"
                            style={{
                              backgroundColor: `rgb(${trackDetail.identity_memory.appearance_summary.dominant_rgb.join(",")})`,
                            }}
                          />
                          rgb({trackDetail.identity_memory.appearance_summary.dominant_rgb.join(", ")})
                        </div>
                      </div>
                    )}

                    {trackDetail.identity_memory.uncertainty_note && (
                      <div className="flex items-start gap-2 rounded-xl border border-amber-500/35 bg-amber-500/10 p-3 text-amber-200">
                        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                        <span>{trackDetail.identity_memory.uncertainty_note}</span>
                      </div>
                    )}

                    <div>
                      <div className="mb-2 flex items-center gap-1.5 font-semibold text-slate-300">
                        <History className="h-3.5 w-3.5 text-cyan-400" />
                        Re-Identification History ({trackDetail.identity_memory.reid_history.length})
                      </div>
                      {trackDetail.identity_memory.reid_history.length > 0 ? (
                        <div className="space-y-2">
                          {trackDetail.identity_memory.reid_history.map((ev, i) => (
                            <div
                              key={i}
                              className="rounded-xl border border-cyan-400/20 bg-cyan-500/10 p-2.5 font-mono text-[11px] text-cyan-100"
                            >
                              Recovered @ Frame #{ev.recovered_at_frame} ({ev.recovered_at_sec}s) · Lost{" "}
                              {ev.lost_for_frames}f · Score {ev.combined_score.toFixed(3)} (App{" "}
                              {ev.appearance_similarity.toFixed(2)} / Mot {ev.motion_feasibility.toFixed(2)})
                            </div>
                          ))}
                        </div>
                      ) : (
                        <p className="text-slate-500">No re-identification gaps recorded for this identity.</p>
                      )}
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">No memory payload stored.</p>
                )}
              </div>
            </>
          ) : (
            <div className="argus-card flex h-72 items-center justify-center p-6 text-center text-xs text-slate-500">
              Select a tracked object from the table to inspect its Kalman trajectory, motion vectors, and Identity Memory signature.
            </div>
          )}
        </div>
      </div>

      {/* Persistent Memory Grid */}
      {memories.length > 0 && (
        <div className="argus-card p-5">
          <h3 className="mb-3 text-base font-semibold text-white">
            Persistent Identity Memory Gallery ({memories.length})
          </h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {memories.map((m) => (
              <div
                key={m.id}
                onClick={() => setSelectedTrackId(m.track_id)}
                className="cursor-pointer rounded-xl border border-sky-400/15 bg-[#070d1c] p-3.5 transition hover:border-cyan-400/40"
              >
                <div className="flex items-center justify-between gap-2">
                  <CombinedIdentityBadge
                    category={m.category}
                    letterLabel={m.letter_label}
                    trackNumber={m.track_number}
                    colorName={m.color_name}
                    colorHex={m.color_hex}
                  />
                  <StatusPill status={m.status} />
                </div>
                <div className="mt-2.5 flex justify-between font-mono text-[11px] text-slate-400">
                  <span>
                    Frames {m.first_observed_frame}&rarr;{m.last_observed_frame}
                  </span>
                  <span className="text-cyan-300">Re-IDs: {m.reid_history.length}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
