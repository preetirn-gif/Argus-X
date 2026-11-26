"""Dashboard aggregation endpoints backed by live SQLite data."""

import json
from typing import Any, Dict, List
from fastapi import APIRouter, Depends
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import IdentityMemory, ObjectTrack, ProcessingSession, UploadedVideo

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("")
def get_dashboard_overview(db: Session = Depends(get_db)) -> Dict[str, Any]:
    videos = db.query(UploadedVideo).order_by(desc(UploadedVideo.created_at)).all()
    sessions = db.query(ProcessingSession).order_by(desc(ProcessingSession.started_at)).all()
    tracks = db.query(ObjectTrack).order_by(desc(ObjectTrack.updated_at)).all()
    memories = db.query(IdentityMemory).order_by(desc(IdentityMemory.updated_at)).limit(40).all()

    total_detected_objects = sum(s.total_detections for s in sessions)
    active_tracks = sum(1 for t in tracks if t.status == "Active")
    lost_tracks = sum(1 for t in tracks if t.status == "Lost")
    reidentified_tracks = sum(s.recovered_tracks for s in sessions)
    uncertain_tracks = sum(1 for t in tracks if t.status == "Uncertain")

    # Also include live running session counts if tracks haven't been flushed yet
    running_sessions = [s for s in sessions if s.status == "running"]
    for rs in running_sessions:
        active_tracks += rs.active_tracks
        lost_tracks += rs.lost_tracks
        uncertain_tracks += rs.uncertain_tracks

    valid_conf_sessions = [s for s in sessions if s.avg_confidence > 0]
    avg_confidence = (
        round(sum(s.avg_confidence for s in valid_conf_sessions) / len(valid_conf_sessions), 4)
        if valid_conf_sessions
        else 0.0
    )

    valid_fps_sessions = [s for s in sessions if s.avg_fps > 0]
    processing_fps = (
        round(sum(s.avg_fps for s in valid_fps_sessions) / len(valid_fps_sessions), 2)
        if valid_fps_sessions
        else 0.0
    )

    # Tracking activity chart from latest completed/stopped session with frame_metrics
    tracking_activity: List[Dict[str, Any]] = []
    latest_with_metrics = next((s for s in sessions if s.frame_metrics_json), None)
    if latest_with_metrics and latest_with_metrics.frame_metrics_json:
        tracking_activity = json.loads(latest_with_metrics.frame_metrics_json)

    # Object category distribution across all tracks
    category_map: Dict[str, int] = {}
    for t in tracks:
        category_map[t.category] = category_map.get(t.category, 0) + 1
    object_distribution = [
        {"category": k, "count": v}
        for k, v in sorted(category_map.items(), key=lambda x: x[1], reverse=True)
    ]

    # Recent tracking & Re-ID activity feed
    recent_activity: List[Dict[str, Any]] = []
    for mem in memories[:15]:
        events = json.loads(mem.reid_history_json) if mem.reid_history_json else []
        if events:
            last_ev = events[-1]
            recent_activity.append(
                {
                    "id": f"reid-{mem.id}",
                    "type": "reidentified",
                    "identity": f"{mem.category} {mem.letter_label} - ID {mem.track_number:02d}",
                    "color_name": mem.color_name,
                    "color_hex": mem.color_hex,
                    "status": mem.status,
                    "message": (
                        f"Identity recovered at frame #{last_ev.get('recovered_at_frame')} "
                        f"after {last_ev.get('lost_for_frames')}f gap (score {last_ev.get('combined_score', 0):.2f})"
                    ),
                    "timestamp": mem.updated_at.isoformat(),
                }
            )
        else:
            recent_activity.append(
                {
                    "id": f"trk-{mem.id}",
                    "type": mem.status.lower(),
                    "identity": f"{mem.category} {mem.letter_label} - ID {mem.track_number:02d}",
                    "color_name": mem.color_name,
                    "color_hex": mem.color_hex,
                    "status": mem.status,
                    "message": (
                        mem.uncertainty_note
                        if mem.uncertainty_note
                        else f"Observed frames #{mem.first_observed_frame} -> #{mem.last_observed_frame}"
                    ),
                    "timestamp": mem.updated_at.isoformat(),
                }
            )

    recent_videos = []
    for v in videos[:8]:
        v_sessions = [s for s in sessions if s.video_id == v.id]
        latest_s = v_sessions[0] if v_sessions else None
        recent_videos.append(
            {
                "id": v.id,
                "original_filename": v.original_filename,
                "status": v.status,
                "progress_pct": v.progress_pct,
                "duration_sec": v.duration_sec,
                "resolution": f"{v.width}x{v.height}" if v.width else "N/A",
                "total_tracks": latest_s.total_tracks if latest_s else 0,
                "recovered_tracks": latest_s.recovered_tracks if latest_s else 0,
                "avg_fps": latest_s.avg_fps if latest_s else 0.0,
                "created_at": v.created_at.isoformat(),
            }
        )

    return {
        "kpis": {
            "total_detected_objects": total_detected_objects,
            "active_tracks": active_tracks,
            "lost_tracks": lost_tracks,
            "reidentified_tracks": reidentified_tracks,
            "uncertain_tracks": uncertain_tracks,
            "avg_confidence": avg_confidence,
            "processing_fps": processing_fps,
            "total_videos": len(videos),
            "total_tracks": len(tracks),
        },
        "tracking_activity": tracking_activity,
        "tracking_activity_video_id": latest_with_metrics.video_id if latest_with_metrics else None,
        "object_distribution": object_distribution,
        "recent_activity": recent_activity,
        "recent_videos": recent_videos,
    }
