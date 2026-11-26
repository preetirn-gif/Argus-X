"""Analytics endpoints returning real measured tracking and Re-ID telemetry."""

import json
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import IdentityMemory, ObjectTrack, ProcessingSession, UploadedVideo

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("")
def get_analytics(
    session_id: Optional[int] = Query(default=None),
    video_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    sessions = db.query(ProcessingSession).order_by(desc(ProcessingSession.id)).all()
    videos_by_id = {v.id: v for v in db.query(UploadedVideo).all()}

    target_sessions: List[ProcessingSession] = []
    if session_id is not None:
        target_sessions = [s for s in sessions if s.id == session_id]
    elif video_id is not None:
        target_sessions = [s for s in sessions if s.video_id == video_id]
    else:
        target_sessions = sessions

    session_ids = [s.id for s in target_sessions]
    tracks = (
        db.query(ObjectTrack).filter(ObjectTrack.session_id.in_(session_ids)).all()
        if session_ids
        else []
    )
    memories = (
        db.query(IdentityMemory).filter(IdentityMemory.session_id.in_(session_ids)).all()
        if session_ids
        else []
    )

    total_tracks = len(tracks)
    active_tracks = sum(1 for t in tracks if t.status == "Active")
    lost_tracks = sum(1 for t in tracks if t.status == "Lost")
    recovered_tracks = sum(s.recovered_tracks for s in target_sessions)
    uncertain_tracks = sum(1 for t in tracks if t.status == "Uncertain")
    id_switches = sum(s.id_switches for s in target_sessions)

    avg_conf = (
        round(sum(t.avg_confidence for t in tracks) / len(tracks), 4)
        if tracks
        else (
            round(
                sum(s.avg_confidence for s in target_sessions if s.avg_confidence > 0)
                / max(1, len([s for s in target_sessions if s.avg_confidence > 0])),
                4,
            )
            if any(s.avg_confidence > 0 for s in target_sessions)
            else 0.0
        )
    )
    fps_vals = [s.avg_fps for s in target_sessions if s.avg_fps > 0]
    avg_fps = round(sum(fps_vals) / len(fps_vals), 2) if fps_vals else 0.0
    avg_duration_sec = round(sum(t.duration_sec for t in tracks) / len(tracks), 2) if tracks else 0.0

    # Duration per track (top 20 longest or chronological)
    duration_distribution = [
        {
            "label": f"{t.category} {t.letter_label} (ID {t.track_number:02d})",
            "duration_sec": t.duration_sec,
            "frames_seen": t.total_frames_seen,
            "avg_confidence_pct": round(t.avg_confidence * 100, 1),
            "color_hex": t.color_hex,
            "status": t.status,
            "reid_count": t.reid_count,
        }
        for t in sorted(tracks, key=lambda item: item.track_number)[:25]
    ]

    # Category breakdown
    category_stats: Dict[str, Dict[str, Any]] = {}
    for t in tracks:
        bucket = category_stats.setdefault(
            t.category,
            {"category": t.category, "tracks": 0, "reidentified": 0, "conf_sum": 0.0},
        )
        bucket["tracks"] += 1
        bucket["reidentified"] += t.reid_count
        bucket["conf_sum"] += t.avg_confidence

    category_breakdown = [
        {
            "category": b["category"],
            "tracks": b["tracks"],
            "reidentified": b["reidentified"],
            "avg_confidence_pct": round((b["conf_sum"] / b["tracks"]) * 100, 1),
        }
        for b in category_stats.values()
    ]

    # Frame timeline from the primary selected session (or latest session with metrics)
    primary = next((s for s in target_sessions if s.frame_metrics_json), None)
    frame_metrics = json.loads(primary.frame_metrics_json) if primary and primary.frame_metrics_json else []

    reid_events: List[Dict[str, Any]] = []
    for m in memories:
        events = json.loads(m.reid_history_json) if m.reid_history_json else []
        for ev in events:
            reid_events.append(
                {
                    "session_id": m.session_id,
                    "track_number": m.track_number,
                    "letter_label": m.letter_label,
                    "color_name": m.color_name,
                    "color_hex": m.color_hex,
                    "category": m.category,
                    **ev,
                }
            )

    sessions_list = [
        {
            "id": s.id,
            "video_id": s.video_id,
            "video_name": videos_by_id[s.video_id].original_filename if s.video_id in videos_by_id else f"Video #{s.video_id}",
            "status": s.status,
            "model_name": s.model_name,
            "total_tracks": s.total_tracks,
            "recovered_tracks": s.recovered_tracks,
            "avg_fps": s.avg_fps,
            "started_at": s.started_at.isoformat(),
        }
        for s in sessions
    ]

    return {
        "metrics": {
            "total_tracks": total_tracks,
            "active_tracks": active_tracks,
            "lost_tracks": lost_tracks,
            "recovered_tracks": recovered_tracks,
            "uncertain_tracks": uncertain_tracks,
            "id_switches": id_switches,
            "avg_confidence": avg_conf,
            "fps": avg_fps,
            "avg_duration_sec": avg_duration_sec,
        },
        "frame_metrics": frame_metrics,
        "duration_distribution": duration_distribution,
        "category_breakdown": category_breakdown,
        "reid_events": reid_events,
        "sessions": sessions_list,
    }
