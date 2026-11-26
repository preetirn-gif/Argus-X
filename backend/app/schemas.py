"""Pydantic request and response schemas for ARGUS-X API."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ProcessVideoRequest(BaseModel):
    model_name: str = Field(default="yolov8n.pt")
    conf_threshold: float = Field(default=0.35, ge=0.05, le=0.95)
    reid_threshold: float = Field(default=0.68, ge=0.2, le=0.98)
    uncertain_threshold: float = Field(default=0.48, ge=0.1, le=0.90)
    max_lost_frames: int = Field(default=90, ge=5, le=600)
    target_classes: Optional[List[str]] = None


class VideoOut(BaseModel):
    id: int
    filename: str
    original_filename: str
    file_size_bytes: int
    mime_type: Optional[str]
    duration_sec: float
    fps: float
    width: int
    height: int
    total_frames: int
    status: str
    progress_pct: float
    error_message: Optional[str]
    has_processed_video: bool
    latest_session_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SessionOut(BaseModel):
    id: int
    video_id: int
    status: str
    model_name: str
    tracker_type: str
    conf_threshold: float
    reid_threshold: float
    uncertain_threshold: float
    max_lost_frames: int
    total_frames_processed: int
    avg_fps: float
    avg_confidence: float
    total_detections: int
    total_tracks: int
    active_tracks: int
    lost_tracks: int
    recovered_tracks: int
    uncertain_tracks: int
    id_switches: int
    frame_metrics: List[Dict[str, Any]] = []
    category_counts: Dict[str, int] = {}
    started_at: datetime
    completed_at: Optional[datetime]
    error_message: Optional[str]


class TrackOut(BaseModel):
    id: int
    video_id: int
    session_id: int
    track_number: int
    letter_label: str
    color_name: str
    color_hex: str
    category: str
    status: str
    first_frame: int
    last_frame: int
    total_frames_seen: int
    avg_confidence: float
    max_confidence: float
    duration_sec: float
    last_bbox: Optional[List[float]] = None
    last_velocity: Optional[Dict[str, float]] = None
    reid_count: int


class IdentityMemoryOut(BaseModel):
    id: int
    session_id: int
    track_id: int
    track_number: int
    letter_label: str
    color_name: str
    color_hex: str
    category: str
    first_observed_frame: int
    last_observed_frame: int
    last_known_bbox: Optional[List[float]] = None
    predicted_bbox: Optional[List[float]] = None
    velocity: Optional[Dict[str, float]] = None
    appearance_summary: Optional[Dict[str, Any]] = None
    status: str
    reid_history: List[Dict[str, Any]] = []
    uncertainty_note: Optional[str]
    updated_at: datetime


class ReportGenerateRequest(BaseModel):
    video_id: int
    session_id: Optional[int] = None
    report_format: str = Field(default="pdf", pattern="^(csv|pdf)$")
    title: Optional[str] = None


class ReportOut(BaseModel):
    id: int
    video_id: int
    session_id: int
    title: str
    report_format: str
    summary: Dict[str, Any] = {}
    created_at: datetime
