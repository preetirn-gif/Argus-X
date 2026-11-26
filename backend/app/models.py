"""SQLAlchemy ORM models for ARGUS-X."""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class UploadedVideo(Base):
    __tablename__ = "uploaded_videos"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)
    processed_video_path = Column(String(512), nullable=True)
    file_size_bytes = Column(Integer, nullable=False, default=0)
    mime_type = Column(String(100), nullable=True)
    duration_sec = Column(Float, nullable=False, default=0.0)
    fps = Column(Float, nullable=False, default=0.0)
    width = Column(Integer, nullable=False, default=0)
    height = Column(Integer, nullable=False, default=0)
    total_frames = Column(Integer, nullable=False, default=0)
    status = Column(String(40), nullable=False, default="uploaded")  # uploaded, processing, completed, stopped, failed
    progress_pct = Column(Float, nullable=False, default=0.0)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    sessions = relationship("ProcessingSession", back_populates="video", cascade="all, delete-orphan")
    tracks = relationship("ObjectTrack", back_populates="video", cascade="all, delete-orphan")
    reports = relationship("GeneratedReport", back_populates="video", cascade="all, delete-orphan")


class ProcessingSession(Base):
    __tablename__ = "processing_sessions"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("uploaded_videos.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(40), nullable=False, default="pending")  # pending, running, completed, stopped, failed
    model_name = Column(String(80), nullable=False, default="yolov8n.pt")
    tracker_type = Column(String(80), nullable=False, default="ARGUS-Kalman-ByteReID")
    conf_threshold = Column(Float, nullable=False, default=0.35)
    reid_threshold = Column(Float, nullable=False, default=0.68)
    uncertain_threshold = Column(Float, nullable=False, default=0.48)
    max_lost_frames = Column(Integer, nullable=False, default=90)
    total_frames_processed = Column(Integer, nullable=False, default=0)
    avg_fps = Column(Float, nullable=False, default=0.0)
    avg_confidence = Column(Float, nullable=False, default=0.0)
    total_detections = Column(Integer, nullable=False, default=0)
    total_tracks = Column(Integer, nullable=False, default=0)
    active_tracks = Column(Integer, nullable=False, default=0)
    lost_tracks = Column(Integer, nullable=False, default=0)
    recovered_tracks = Column(Integer, nullable=False, default=0)
    uncertain_tracks = Column(Integer, nullable=False, default=0)
    id_switches = Column(Integer, nullable=False, default=0)
    frame_metrics_json = Column(Text, nullable=True)  # Time-series per sampled frame
    category_counts_json = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    error_message = Column(Text, nullable=True)

    video = relationship("UploadedVideo", back_populates="sessions")
    tracks = relationship("ObjectTrack", back_populates="session", cascade="all, delete-orphan")
    history_entries = relationship("TrackingHistory", back_populates="session", cascade="all, delete-orphan")
    identity_memories = relationship("IdentityMemory", back_populates="session", cascade="all, delete-orphan")
    reports = relationship("GeneratedReport", back_populates="session", cascade="all, delete-orphan")


class ObjectTrack(Base):
    __tablename__ = "object_tracks"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("uploaded_videos.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("processing_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    track_number = Column(Integer, nullable=False, index=True)
    letter_label = Column(String(16), nullable=False)
    color_name = Column(String(32), nullable=False)
    color_hex = Column(String(16), nullable=False)
    category = Column(String(64), nullable=False)
    status = Column(String(32), nullable=False, default="Active")  # Active, Lost, Re-identified, Uncertain
    first_frame = Column(Integer, nullable=False, default=0)
    last_frame = Column(Integer, nullable=False, default=0)
    total_frames_seen = Column(Integer, nullable=False, default=0)
    avg_confidence = Column(Float, nullable=False, default=0.0)
    max_confidence = Column(Float, nullable=False, default=0.0)
    duration_sec = Column(Float, nullable=False, default=0.0)
    last_bbox_json = Column(Text, nullable=True)
    last_velocity_json = Column(Text, nullable=True)
    reid_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    video = relationship("UploadedVideo", back_populates="tracks")
    session = relationship("ProcessingSession", back_populates="tracks")
    history = relationship("TrackingHistory", back_populates="track", cascade="all, delete-orphan")
    memory = relationship("IdentityMemory", back_populates="track", uselist=False, cascade="all, delete-orphan")


class TrackingHistory(Base):
    __tablename__ = "tracking_history"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("processing_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    track_id = Column(Integer, ForeignKey("object_tracks.id", ondelete="CASCADE"), nullable=False, index=True)
    frame_index = Column(Integer, nullable=False, index=True)
    timestamp_sec = Column(Float, nullable=False, default=0.0)
    bbox_json = Column(Text, nullable=False)
    center_x = Column(Float, nullable=False)
    center_y = Column(Float, nullable=False)
    velocity_x = Column(Float, nullable=False, default=0.0)
    velocity_y = Column(Float, nullable=False, default=0.0)
    speed = Column(Float, nullable=False, default=0.0)
    confidence = Column(Float, nullable=False, default=0.0)
    state = Column(String(32), nullable=False, default="Active")
    is_predicted = Column(Boolean, nullable=False, default=False)

    session = relationship("ProcessingSession", back_populates="history_entries")
    track = relationship("ObjectTrack", back_populates="history")


class IdentityMemory(Base):
    __tablename__ = "identity_memory"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("processing_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    track_id = Column(Integer, ForeignKey("object_tracks.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    track_number = Column(Integer, nullable=False)
    letter_label = Column(String(16), nullable=False)
    color_name = Column(String(32), nullable=False)
    color_hex = Column(String(16), nullable=False)
    category = Column(String(64), nullable=False)
    first_observed_frame = Column(Integer, nullable=False)
    last_observed_frame = Column(Integer, nullable=False)
    last_known_bbox_json = Column(Text, nullable=True)
    predicted_bbox_json = Column(Text, nullable=True)
    velocity_json = Column(Text, nullable=True)
    appearance_summary_json = Column(Text, nullable=True)
    status = Column(String(32), nullable=False, default="Active")
    reid_history_json = Column(Text, nullable=True)
    uncertainty_note = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    session = relationship("ProcessingSession", back_populates="identity_memories")
    track = relationship("ObjectTrack", back_populates="memory")


class GeneratedReport(Base):
    __tablename__ = "generated_reports"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("uploaded_videos.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("processing_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    report_format = Column(String(16), nullable=False)  # csv, pdf
    file_path = Column(String(512), nullable=False)
    summary_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    video = relationship("UploadedVideo", back_populates="reports")
    session = relationship("ProcessingSession", back_populates="reports")
