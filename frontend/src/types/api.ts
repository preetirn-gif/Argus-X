export type TrackStatus = "Active" | "Lost" | "Re-identified" | "Uncertain";

export interface DashboardKPIs {
  total_detected_objects: number;
  active_tracks: number;
  lost_tracks: number;
  reidentified_tracks: number;
  uncertain_tracks: number;
  avg_confidence: number;
  processing_fps: number;
  total_videos: number;
  total_tracks: number;
}

export interface FrameMetric {
  frame: number;
  time_sec: number;
  detections: number;
  active: number;
  lost: number;
  reidentified: number;
  uncertain: number;
  total_reid_events: number;
}

export interface RecentActivityItem {
  id: string;
  type: string;
  identity: string;
  color_name: string;
  color_hex: string;
  status: string;
  message: string;
  timestamp: string;
}

export interface RecentVideoItem {
  id: number;
  original_filename: string;
  status: string;
  progress_pct: number;
  duration_sec: number;
  resolution: string;
  total_tracks: number;
  recovered_tracks: number;
  avg_fps: number;
  created_at: string;
}

export interface DashboardOverview {
  kpis: DashboardKPIs;
  tracking_activity: FrameMetric[];
  tracking_activity_video_id: number | null;
  object_distribution: { category: string; count: number }[];
  recent_activity: RecentActivityItem[];
  recent_videos: RecentVideoItem[];
}

export interface SessionSummary {
  id: number;
  status: string;
  model_name: string;
  conf_threshold: number;
  reid_threshold: number;
  uncertain_threshold: number;
  max_lost_frames: number;
  total_frames_processed: number;
  avg_fps: number;
  avg_confidence: number;
  total_detections: number;
  total_tracks: number;
  active_tracks: number;
  lost_tracks: number;
  recovered_tracks: number;
  uncertain_tracks: number;
  id_switches: number;
}

export interface VideoRecord {
  id: number;
  filename: string;
  original_filename: string;
  file_size_bytes: number;
  mime_type: string | null;
  duration_sec: number;
  fps: number;
  width: number;
  height: number;
  total_frames: number;
  status: "uploaded" | "processing" | "completed" | "stopped" | "failed";
  progress_pct: number;
  error_message: string | null;
  has_processed_video: boolean;
  latest_session_id: number | null;
  latest_session: SessionSummary | null;
  created_at: string;
  updated_at: string;
}

export interface VelocityInfo {
  vx: number;
  vy: number;
  speed: number;
  heading_deg: number;
}

export interface ObjectTrack {
  id: number;
  video_id: number;
  session_id: number;
  track_number: number;
  letter_label: string;
  color_name: string;
  color_hex: string;
  category: string;
  status: TrackStatus;
  first_frame: number;
  last_frame: number;
  total_frames_seen: number;
  avg_confidence: number;
  max_confidence: number;
  duration_sec: number;
  last_bbox: number[] | null;
  last_velocity: VelocityInfo | null;
  reid_count: number;
}

export interface TrackHistoryPoint {
  frame_index: number;
  timestamp_sec: number;
  bbox: number[];
  center_x: number;
  center_y: number;
  velocity_x: number;
  velocity_y: number;
  speed: number;
  confidence: number;
  state: TrackStatus;
  is_predicted: boolean;
}

export interface ReidEvent {
  recovered_at_frame: number;
  recovered_at_sec: number;
  lost_for_frames: number;
  lost_for_sec: number;
  combined_score: number;
  appearance_similarity: number;
  motion_feasibility: number;
  detection_confidence: number;
  previous_status: string;
  track_number?: number;
  letter_label?: string;
  color_name?: string;
  color_hex?: string;
  category?: string;
  session_id?: number;
}

export interface IdentityMemoryItem {
  id: number;
  session_id: number;
  track_id: number;
  track_number: number;
  letter_label: string;
  color_name: string;
  color_hex: string;
  category: string;
  first_observed_frame: number;
  last_observed_frame: number;
  last_known_bbox: number[] | null;
  predicted_bbox: number[] | null;
  velocity: VelocityInfo | null;
  appearance_summary: {
    dominant_rgb?: number[];
    aspect_ratio?: number;
    crop_size?: number[];
    brightness?: number;
    feature_dims?: number;
    signature_preview?: number[];
  } | null;
  status: TrackStatus;
  reid_history: ReidEvent[];
  uncertainty_note: string | null;
  updated_at?: string;
}

export interface TrackDetailResponse {
  track: ObjectTrack;
  history: TrackHistoryPoint[];
  identity_memory: IdentityMemoryItem | null;
}

export interface AnalyticsResponse {
  metrics: {
    total_tracks: number;
    active_tracks: number;
    lost_tracks: number;
    recovered_tracks: number;
    uncertain_tracks: number;
    id_switches: number;
    avg_confidence: number;
    fps: number;
    avg_duration_sec: number;
  };
  frame_metrics: FrameMetric[];
  duration_distribution: {
    label: string;
    duration_sec: number;
    frames_seen: number;
    avg_confidence_pct: number;
    color_hex: string;
    status: TrackStatus;
    reid_count: number;
  }[];
  category_breakdown: {
    category: string;
    tracks: number;
    reidentified: number;
    avg_confidence_pct: number;
  }[];
  reid_events: ReidEvent[];
  sessions: {
    id: number;
    video_id: number;
    video_name: string;
    status: string;
    model_name: string;
    total_tracks: number;
    recovered_tracks: number;
    avg_fps: number;
    started_at: string;
  }[];
}

export interface ReportRecord {
  id: number;
  video_id: number;
  video_name?: string;
  session_id: number;
  title: string;
  report_format: "csv" | "pdf";
  summary: Record<string, any>;
  file_exists?: boolean;
  created_at: string;
}
