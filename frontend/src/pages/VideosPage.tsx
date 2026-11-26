import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  CheckCircle2,
  Eye,
  Film,
  Loader2,
  Play,
  SlidersHorizontal,
  Square,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { api } from "../api/client";
import { StatusPill } from "../components/IdentityBadge";
import type { VideoRecord } from "../types/api";

const ALLOWED_EXTS = [".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v"];

export function VideosPage() {
  const [videos, setVideos] = useState<VideoRecord[]>([]);
  const [availableModels, setAvailableModels] = useState<string[]>(["yolov8n.pt", "yolov8s.pt", "yolov8m.pt"]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [playbackMode, setPlaybackMode] = useState<"processed" | "original">("processed");
  const [cacheBust, setCacheBust] = useState<number>(Date.now());

  // Upload state
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [pendingFile, setPendingFile] = useState<File | null>(null);
  const [pendingPreviewUrl, setPendingPreviewUrl] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [bannerError, setBannerError] = useState<string | null>(null);
  const [bannerSuccess, setBannerSuccess] = useState<string | null>(null);

  // Processing parameters
  const [modelName, setModelName] = useState("yolov8n.pt");
  const [confThreshold, setConfThreshold] = useState(0.35);
  const [reidThreshold, setReidThreshold] = useState(0.68);
  const [uncertainThreshold, setUncertainThreshold] = useState(0.48);
  const [maxLostFrames, setMaxLostFrames] = useState(90);
  const [actionBusy, setActionBusy] = useState(false);

  const loadVideos = async () => {
    try {
      const res = await api.listVideos();
      setVideos(res.videos);
      if (res.available_models?.length) setAvailableModels(res.available_models);
      setSelectedId((prev) => {
        if (prev && res.videos.some((v) => v.id === prev)) return prev;
        return res.videos[0]?.id ?? null;
      });
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to load videos");
    }
  };

  useEffect(() => {
    loadVideos();
  }, []);

  // Poll rapidly while any video is processing
  const anyProcessing = videos.some((v) => v.status === "processing");
  useEffect(() => {
    if (!anyProcessing) return;
    const timer = setInterval(() => {
      loadVideos();
      setCacheBust(Date.now());
    }, 1200);
    return () => clearInterval(timer);
  }, [anyProcessing]);

  const selectedVideo = videos.find((v) => v.id === selectedId) ?? null;

  useEffect(() => {
    if (selectedVideo) {
      setPlaybackMode(selectedVideo.has_processed_video ? "processed" : "original");
    }
  }, [selectedVideo?.id, selectedVideo?.has_processed_video]);

  const handleFileSelect = (file: File | undefined) => {
    setBannerError(null);
    setBannerSuccess(null);
    if (!file) return;

    const ext = "." + (file.name.split(".").pop()?.toLowerCase() ?? "");
    if (!ALLOWED_EXTS.includes(ext)) {
      setBannerError(`Unsupported file '${ext}'. Allowed formats: ${ALLOWED_EXTS.join(", ")}`);
      return;
    }

    if (pendingPreviewUrl) URL.revokeObjectURL(pendingPreviewUrl);
    setPendingFile(file);
    setPendingPreviewUrl(URL.createObjectURL(file));
  };

  const handleUpload = async () => {
    if (!pendingFile) return;
    setUploading(true);
    setBannerError(null);
    setBannerSuccess(null);
    try {
      const created = await api.uploadVideo(pendingFile);
      setBannerSuccess(`Uploaded '${created.original_filename}' (${created.width}x${created.height}, ${created.fps} FPS).`);
      setPendingFile(null);
      if (pendingPreviewUrl) {
        URL.revokeObjectURL(pendingPreviewUrl);
        setPendingPreviewUrl(null);
      }
      await loadVideos();
      setSelectedId(created.id);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleStartProcessing = async () => {
    if (!selectedVideo) return;
    setActionBusy(true);
    setBannerError(null);
    setBannerSuccess(null);
    try {
      await api.startProcessing(selectedVideo.id, {
        model_name: modelName,
        conf_threshold: confThreshold,
        reid_threshold: reidThreshold,
        uncertain_threshold: uncertainThreshold,
        max_lost_frames: maxLostFrames,
      });
      setBannerSuccess(`Started ARGUS-X tracking pipeline on '${selectedVideo.original_filename}'.`);
      await loadVideos();
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to start processing");
    } finally {
      setActionBusy(false);
    }
  };

  const handleStopProcessing = async () => {
    if (!selectedVideo) return;
    setActionBusy(true);
    try {
      const res = await api.stopProcessing(selectedVideo.id);
      setBannerSuccess(res.message);
      await loadVideos();
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to stop processing");
    } finally {
      setActionBusy(false);
    }
  };

  const handleDeleteVideo = async (videoId: number) => {
    setBannerError(null);
    try {
      await api.deleteVideo(videoId);
      setBannerSuccess("Video and associated tracking records deleted.");
      await loadVideos();
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to delete video");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-white">Video Studio &amp; Pipeline</h2>
        <p className="mt-1 text-sm text-slate-400">
          Upload video sequences, preview streams, tune detection &amp; Re-ID thresholds, and inspect annotated tracking playback.
        </p>
      </div>

      {bannerError && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/15 p-3.5 text-sm text-rose-200">
          {bannerError}
        </div>
      )}
      {bannerSuccess && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-500/35 bg-emerald-500/15 p-3.5 text-sm text-emerald-200">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{bannerSuccess}</span>
        </div>
      )}

      {/* Upload + Local Preview */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="argus-card p-5 lg:col-span-5">
          <h3 className="mb-3 flex items-center gap-2 text-base font-semibold text-white">
            <UploadCloud className="h-4 w-4 text-cyan-400" />
            Upload Video Sequence
          </h3>

          <div
            onClick={() => fileInputRef.current?.click()}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              handleFileSelect(e.dataTransfer.files?.[0]);
            }}
            className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-sky-400/25 bg-[#070d1c] p-6 text-center transition hover:border-cyan-400/60 hover:bg-[#0a142b]"
          >
            <Film className="mb-2 h-8 w-8 text-cyan-400" />
            <p className="text-sm font-medium text-slate-200">
              {pendingFile ? pendingFile.name : "Click or drop a video file here"}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Supported: {ALLOWED_EXTS.join(", ")} (up to 500 MB)
            </p>
            <input
              ref={fileInputRef}
              type="file"
              accept={ALLOWED_EXTS.join(",")}
              className="hidden"
              onChange={(e) => handleFileSelect(e.target.files?.[0])}
            />
          </div>

          {pendingPreviewUrl && (
            <div className="mt-4 space-y-3">
              <video
                src={pendingPreviewUrl}
                controls
                muted
                className="max-h-48 w-full rounded-xl border border-sky-400/20 bg-black"
              />
              <div className="flex items-center justify-between text-xs text-slate-400">
                <span>Size: {(pendingFile!.size / (1024 * 1024)).toFixed(2)} MB</span>
                <button
                  onClick={handleUpload}
                  disabled={uploading}
                  className="argus-btn-primary"
                >
                  {uploading ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" /> Uploading...
                    </>
                  ) : (
                    <>
                      <UploadCloud className="h-4 w-4" /> Confirm Upload
                    </>
                  )}
                </button>
              </div>
            </div>
          )}

          {/* Video History List */}
          <div className="mt-6">
            <h4 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
              Video History ({videos.length})
            </h4>
            <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
              {videos.length === 0 && (
                <p className="rounded-xl border border-sky-400/10 bg-[#070d1c] p-4 text-center text-xs text-slate-500">
                  No uploaded videos yet.
                </p>
              )}
              {videos.map((v) => (
                <div
                  key={v.id}
                  onClick={() => setSelectedId(v.id)}
                  className={`flex cursor-pointer items-center justify-between gap-2 rounded-xl border p-3 transition ${
                    v.id === selectedId
                      ? "border-cyan-400/50 bg-blue-600/15"
                      : "border-sky-400/10 bg-[#070d1c] hover:border-sky-400/30"
                  }`}
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-100">
                      {v.original_filename}
                    </p>
                    <p className="mt-0.5 font-mono text-[11px] text-slate-400">
                      {v.width}x{v.height} · {v.fps} FPS · {v.duration_sec}s
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <StatusPill status={v.status} />
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDeleteVideo(v.id);
                      }}
                      className="rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-500/20 hover:text-rose-300"
                      title="Delete video"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Playback + Processing Controls */}
        <div className="space-y-6 lg:col-span-7">
          {selectedVideo ? (
            <>
              <div className="argus-card p-5">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="text-base font-semibold text-white">
                      {selectedVideo.original_filename}
                    </h3>
                    <p className="font-mono text-xs text-slate-400">
                      {selectedVideo.width}x{selectedVideo.height} · {selectedVideo.total_frames} frames · {selectedVideo.fps} FPS
                    </p>
                  </div>

                  <div className="flex items-center gap-2 rounded-xl border border-sky-400/20 bg-[#070d1c] p-1">
                    <button
                      onClick={() => setPlaybackMode("original")}
                      className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                        playbackMode === "original"
                          ? "bg-blue-600 text-white"
                          : "text-slate-400 hover:text-white"
                      }`}
                    >
                      Original
                    </button>
                    <button
                      onClick={() => setPlaybackMode("processed")}
                      disabled={!selectedVideo.has_processed_video}
                      className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition disabled:opacity-40 ${
                        playbackMode === "processed"
                          ? "bg-cyan-500 text-slate-950"
                          : "text-slate-400 hover:text-white"
                      }`}
                    >
                      Processed (Annotated)
                    </button>
                  </div>
                </div>

                <video
                  key={`${selectedVideo.id}-${playbackMode}-${cacheBust}`}
                  src={
                    playbackMode === "processed" && selectedVideo.has_processed_video
                      ? api.processedVideoUrl(selectedVideo.id, cacheBust)
                      : api.originalVideoUrl(selectedVideo.id)
                  }
                  controls
                  className="aspect-video w-full rounded-xl border border-sky-400/20 bg-black"
                />

                {/* Progress Bar & Live Session Stats */}
                <div className="mt-4 space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-slate-300">
                      Status: <StatusPill status={selectedVideo.status} />
                    </span>
                    <span className="font-mono text-cyan-300">
                      {selectedVideo.progress_pct.toFixed(1)}%
                    </span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-blue-500 to-cyan-400 transition-all duration-300"
                      style={{ width: `${Math.min(100, selectedVideo.progress_pct)}%` }}
                    />
                  </div>
                  {selectedVideo.error_message && (
                    <p className="text-xs text-rose-300">Error: {selectedVideo.error_message}</p>
                  )}
                  {selectedVideo.latest_session && (
                    <div className="grid grid-cols-2 gap-2 pt-2 sm:grid-cols-5">
                      <div className="rounded-xl border border-sky-400/10 bg-[#070d1c] p-2.5 text-center">
                        <div className="text-[11px] text-slate-400">Frames</div>
                        <div className="font-mono text-sm font-bold text-white">
                          {selectedVideo.latest_session.total_frames_processed}
                        </div>
                      </div>
                      <div className="rounded-xl border border-sky-400/10 bg-[#070d1c] p-2.5 text-center">
                        <div className="text-[11px] text-slate-400">Tracks</div>
                        <div className="font-mono text-sm font-bold text-white">
                          {selectedVideo.latest_session.total_tracks}
                        </div>
                      </div>
                      <div className="rounded-xl border border-sky-400/10 bg-[#070d1c] p-2.5 text-center">
                        <div className="text-[11px] text-slate-400">Recovered</div>
                        <div className="font-mono text-sm font-bold text-cyan-300">
                          {selectedVideo.latest_session.recovered_tracks}
                        </div>
                      </div>
                      <div className="rounded-xl border border-sky-400/10 bg-[#070d1c] p-2.5 text-center">
                        <div className="text-[11px] text-slate-400">Uncertain</div>
                        <div className="font-mono text-sm font-bold text-amber-300">
                          {selectedVideo.latest_session.uncertain_tracks}
                        </div>
                      </div>
                      <div className="rounded-xl border border-sky-400/10 bg-[#070d1c] p-2.5 text-center">
                        <div className="text-[11px] text-slate-400">Avg FPS</div>
                        <div className="font-mono text-sm font-bold text-emerald-300">
                          {selectedVideo.latest_session.avg_fps.toFixed(1)}
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </div>

              {/* Engine Configuration & Start/Stop */}
              <div className="argus-card p-5">
                <div className="mb-4 flex items-center justify-between">
                  <h3 className="flex items-center gap-2 text-base font-semibold text-white">
                    <SlidersHorizontal className="h-4 w-4 text-cyan-400" />
                    AI Detection, Tracking &amp; Re-ID Parameters
                  </h3>
                  {selectedVideo.latest_session_id && (
                    <Link
                      to={`/tracks?videoId=${selectedVideo.id}`}
                      className="inline-flex items-center gap-1.5 text-xs font-semibold text-cyan-400 hover:text-cyan-300"
                    >
                      <Eye className="h-3.5 w-3.5" /> Inspect Tracks &amp; Memory
                    </Link>
                  )}
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-slate-400">
                      YOLO Model
                    </label>
                    <select
                      value={modelName}
                      onChange={(e) => setModelName(e.target.value)}
                      className="argus-input"
                    >
                      {availableModels.map((m) => (
                        <option key={m} value={m}>
                          {m}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-slate-400">
                      Detection Conf ({confThreshold.toFixed(2)})
                    </label>
                    <input
                      type="range"
                      min="0.15"
                      max="0.85"
                      step="0.05"
                      value={confThreshold}
                      onChange={(e) => setConfThreshold(parseFloat(e.target.value))}
                      className="mt-2 w-full accent-cyan-400"
                    />
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-slate-400">
                      Re-ID Threshold ({reidThreshold.toFixed(2)})
                    </label>
                    <input
                      type="range"
                      min="0.45"
                      max="0.92"
                      step="0.02"
                      value={reidThreshold}
                      onChange={(e) => setReidThreshold(parseFloat(e.target.value))}
                      className="mt-2 w-full accent-cyan-400"
                    />
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-slate-400">
                      Uncertain Floor ({uncertainThreshold.toFixed(2)})
                    </label>
                    <input
                      type="range"
                      min="0.25"
                      max="0.75"
                      step="0.02"
                      value={uncertainThreshold}
                      onChange={(e) => setUncertainThreshold(parseFloat(e.target.value))}
                      className="mt-2 w-full accent-amber-400"
                    />
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-slate-400">
                      Max Lost Memory (frames)
                    </label>
                    <input
                      type="number"
                      min={10}
                      max={600}
                      value={maxLostFrames}
                      onChange={(e) => setMaxLostFrames(parseInt(e.target.value, 10) || 90)}
                      className="argus-input"
                    />
                  </div>
                </div>

                <div className="mt-5 flex flex-wrap items-center gap-3">
                  <button
                    onClick={handleStartProcessing}
                    disabled={actionBusy || selectedVideo.status === "processing"}
                    className="argus-btn-primary"
                  >
                    {selectedVideo.status === "processing" ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin" /> Processing...
                      </>
                    ) : (
                      <>
                        <Play className="h-4 w-4" /> Start ARGUS-X Tracking
                      </>
                    )}
                  </button>

                  <button
                    onClick={handleStopProcessing}
                    disabled={actionBusy || selectedVideo.status !== "processing"}
                    className="argus-btn-danger"
                  >
                    <Square className="h-4 w-4" /> Stop Processing
                  </button>
                </div>
              </div>
            </>
          ) : (
            <div className="argus-card flex h-96 flex-col items-center justify-center p-8 text-center">
              <Film className="mb-3 h-10 w-10 text-slate-500" />
              <p className="text-base font-semibold text-slate-200">Select or Upload a Video</p>
              <p className="mt-1 max-w-md text-xs text-slate-400">
                Upload an MP4, AVI, MOV, MKV, or WebM video on the left to preview, configure thresholds, and run YOLOv8 + Kalman + Re-ID tracking.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
