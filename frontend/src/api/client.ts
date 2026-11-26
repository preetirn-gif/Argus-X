import type {
  AnalyticsResponse,
  DashboardOverview,
  IdentityMemoryItem,
  ObjectTrack,
  ReportRecord,
  TrackDetailResponse,
  VideoRecord,
} from "../types/api";

const API_BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) detail = data.detail;
    } catch {
      // ignore parse failure
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; service: string }>("/health"),

  getDashboard: () => request<DashboardOverview>("/dashboard"),

  listVideos: () =>
    request<{
      videos: VideoRecord[];
      available_models: string[];
      allowed_extensions: string[];
    }>("/videos"),

  uploadVideo: async (file: File): Promise<VideoRecord> => {
    const form = new FormData();
    form.append("file", file);
    return request<VideoRecord>("/videos/upload", {
      method: "POST",
      body: form,
    });
  },

  getVideo: (videoId: number) => request<VideoRecord>(`/videos/${videoId}`),

  startProcessing: (
    videoId: number,
    config: {
      model_name: string;
      conf_threshold: number;
      reid_threshold: number;
      uncertain_threshold: number;
      max_lost_frames: number;
    }
  ) =>
    request<{ message: string; video_id: number; session_id: number; status: string }>(
      `/videos/${videoId}/process`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(config),
      }
    ),

  stopProcessing: (videoId: number) =>
    request<{ message: string; stopped: boolean }>(`/videos/${videoId}/stop`, {
      method: "POST",
    }),

  deleteVideo: (videoId: number) =>
    request<{ deleted: boolean; video_id: number }>(`/videos/${videoId}`, {
      method: "DELETE",
    }),

  originalVideoUrl: (videoId: number) => `${API_BASE}/videos/${videoId}/stream/original`,
  processedVideoUrl: (videoId: number, cacheBust?: number) =>
    `${API_BASE}/videos/${videoId}/stream/processed${cacheBust ? `?t=${cacheBust}` : ""}`,

  listTracks: (params: {
    video_id?: number;
    session_id?: number;
    status?: string;
    category?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params.video_id) qs.set("video_id", String(params.video_id));
    if (params.session_id) qs.set("session_id", String(params.session_id));
    if (params.status && params.status !== "All") qs.set("status", params.status);
    if (params.category && params.category !== "All") qs.set("category", params.category);
    return request<{ tracks: ObjectTrack[]; session_id: number | null }>(
      `/tracks?${qs.toString()}`
    );
  },

  getTrackHistory: (trackId: number) =>
    request<TrackDetailResponse>(`/tracks/${trackId}/history`),

  listIdentityMemory: (params: { video_id?: number; session_id?: number; status?: string }) => {
    const qs = new URLSearchParams();
    if (params.video_id) qs.set("video_id", String(params.video_id));
    if (params.session_id) qs.set("session_id", String(params.session_id));
    if (params.status && params.status !== "All") qs.set("status", params.status);
    return request<{ memories: IdentityMemoryItem[]; session_id: number | null }>(
      `/identity-memory?${qs.toString()}`
    );
  },

  getAnalytics: (params?: { session_id?: number; video_id?: number }) => {
    const qs = new URLSearchParams();
    if (params?.session_id) qs.set("session_id", String(params.session_id));
    if (params?.video_id) qs.set("video_id", String(params.video_id));
    const q = qs.toString();
    return request<AnalyticsResponse>(`/analytics${q ? `?${q}` : ""}`);
  },

  listReports: () => request<{ reports: ReportRecord[] }>("/reports"),

  generateReport: (payload: {
    video_id: number;
    session_id?: number;
    report_format: "csv" | "pdf";
    title?: string;
  }) =>
    request<ReportRecord>("/reports/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  reportDownloadUrl: (reportId: number) => `${API_BASE}/reports/${reportId}/download`,

  deleteReport: (reportId: number) =>
    request<{ deleted: boolean; report_id: number }>(`/reports/${reportId}`, {
      method: "DELETE",
    }),
};
