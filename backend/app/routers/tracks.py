"""Tracks, trajectory history, and Identity Memory API endpoints."""

import json
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import IdentityMemory, ObjectTrack, ProcessingSession, TrackingHistory

router = APIRouter(prefix="/api", tags=["tracks"])


@router.get("/tracks")
def list_tracks(
    video_id: Optional[int] = Query(default=None),
    session_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    query = db.query(ObjectTrack)

    resolved_session_id = session_id
    if resolved_session_id is None and video_id is not None:
        latest = (
            db.query(ProcessingSession)
            .filter(ProcessingSession.video_id == video_id)
            .order_by(desc(ProcessingSession.id))
            .first()
        )
        if latest:
            resolved_session_id = latest.id

    if resolved_session_id is not None:
        query = query.filter(ObjectTrack.session_id == resolved_session_id)
    elif video_id is not None:
        query = query.filter(ObjectTrack.video_id == video_id)

    if status and status.lower() != "all":
        query = query.filter(ObjectTrack.status == status)
    if category and category.lower() != "all":
        query = query.filter(ObjectTrack.category == category)

    tracks = query.order_by(ObjectTrack.session_id.desc(), ObjectTrack.track_number.asc()).all()
    items = []
    for t in tracks:
        items.append(
            {
                "id": t.id,
                "video_id": t.video_id,
                "session_id": t.session_id,
                "track_number": t.track_number,
                "letter_label": t.letter_label,
                "color_name": t.color_name,
                "color_hex": t.color_hex,
                "category": t.category,
                "status": t.status,
                "first_frame": t.first_frame,
                "last_frame": t.last_frame,
                "total_frames_seen": t.total_frames_seen,
                "avg_confidence": t.avg_confidence,
                "max_confidence": t.max_confidence,
                "duration_sec": t.duration_sec,
                "last_bbox": json.loads(t.last_bbox_json) if t.last_bbox_json else None,
                "last_velocity": json.loads(t.last_velocity_json) if t.last_velocity_json else None,
                "reid_count": t.reid_count,
            }
        )
    return {"tracks": items, "session_id": resolved_session_id}


@router.get("/tracks/{track_id}/history")
def get_track_history(track_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    track = db.query(ObjectTrack).filter(ObjectTrack.id == track_id).first()
    if not track:
        raise HTTPException(status_code=404, detail="Track not found.")

    history = (
        db.query(TrackingHistory)
        .filter(TrackingHistory.track_id == track_id)
        .order_by(TrackingHistory.frame_index.asc())
        .all()
    )
    mem = db.query(IdentityMemory).filter(IdentityMemory.track_id == track_id).first()

    return {
        "track": {
            "id": track.id,
            "video_id": track.video_id,
            "session_id": track.session_id,
            "track_number": track.track_number,
            "letter_label": track.letter_label,
            "color_name": track.color_name,
            "color_hex": track.color_hex,
            "category": track.category,
            "status": track.status,
            "first_frame": track.first_frame,
            "last_frame": track.last_frame,
            "total_frames_seen": track.total_frames_seen,
            "avg_confidence": track.avg_confidence,
            "max_confidence": track.max_confidence,
            "duration_sec": track.duration_sec,
            "reid_count": track.reid_count,
        },
        "history": [
            {
                "frame_index": h.frame_index,
                "timestamp_sec": h.timestamp_sec,
                "bbox": json.loads(h.bbox_json),
                "center_x": h.center_x,
                "center_y": h.center_y,
                "velocity_x": h.velocity_x,
                "velocity_y": h.velocity_y,
                "speed": h.speed,
                "confidence": h.confidence,
                "state": h.state,
                "is_predicted": h.is_predicted,
            }
            for h in history
        ],
        "identity_memory": (
            {
                "id": mem.id,
                "first_observed_frame": mem.first_observed_frame,
                "last_observed_frame": mem.last_observed_frame,
                "last_known_bbox": json.loads(mem.last_known_bbox_json) if mem.last_known_bbox_json else None,
                "predicted_bbox": json.loads(mem.predicted_bbox_json) if mem.predicted_bbox_json else None,
                "velocity": json.loads(mem.velocity_json) if mem.velocity_json else None,
                "appearance_summary": json.loads(mem.appearance_summary_json) if mem.appearance_summary_json else None,
                "status": mem.status,
                "reid_history": json.loads(mem.reid_history_json) if mem.reid_history_json else [],
                "uncertainty_note": mem.uncertainty_note,
            }
            if mem
            else None
        ),
    }


@router.get("/identity-memory")
def list_identity_memory(
    video_id: Optional[int] = Query(default=None),
    session_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    resolved_session_id = session_id
    if resolved_session_id is None and video_id is not None:
        latest = (
            db.query(ProcessingSession)
            .filter(ProcessingSession.video_id == video_id)
            .order_by(desc(ProcessingSession.id))
            .first()
        )
        if latest:
            resolved_session_id = latest.id

    query = db.query(IdentityMemory)
    if resolved_session_id is not None:
        query = query.filter(IdentityMemory.session_id == resolved_session_id)
    if status and status.lower() != "all":
        query = query.filter(IdentityMemory.status == status)

    memories = query.order_by(IdentityMemory.session_id.desc(), IdentityMemory.track_number.asc()).all()
    return {
        "memories": [
            {
                "id": m.id,
                "session_id": m.session_id,
                "track_id": m.track_id,
                "track_number": m.track_number,
                "letter_label": m.letter_label,
                "color_name": m.color_name,
                "color_hex": m.color_hex,
                "category": m.category,
                "first_observed_frame": m.first_observed_frame,
                "last_observed_frame": m.last_observed_frame,
                "last_known_bbox": json.loads(m.last_known_bbox_json) if m.last_known_bbox_json else None,
                "predicted_bbox": json.loads(m.predicted_bbox_json) if m.predicted_bbox_json else None,
                "velocity": json.loads(m.velocity_json) if m.velocity_json else None,
                "appearance_summary": json.loads(m.appearance_summary_json) if m.appearance_summary_json else None,
                "status": m.status,
                "reid_history": json.loads(m.reid_history_json) if m.reid_history_json else [],
                "uncertainty_note": m.uncertainty_note,
                "updated_at": m.updated_at.isoformat(),
            }
            for m in memories
        ],
        "session_id": resolved_session_id,
    }
