"""Video upload, validation, streaming, and processing control endpoints."""

import json
from pathlib import Path
import shutil
import uuid
from typing import Any, Dict, List
import cv2
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import (
    ALLOWED_VIDEO_EXTENSIONS,
    AVAILABLE_MODELS,
    MAX_UPLOAD_SIZE_BYTES,
    UPLOAD_DIR,
)
from app.database import get_db
from app.models import ProcessingSession, UploadedVideo
from app.schemas import ProcessVideoRequest
from app.vision.processor import processing_manager

router = APIRouter(prefix="/api/videos", tags=["videos"])


def _serialize_video(video: UploadedVideo, db: Session) -> Dict[str, Any]:
    latest_session = (
        db.query(ProcessingSession)
        .filter(ProcessingSession.video_id == video.id)
        .order_by(desc(ProcessingSession.id))
        .first()
    )
    has_processed = bool(
        video.processed_video_path and Path(video.processed_video_path).exists()
    )
    return {
        "id": video.id,
        "filename": video.filename,
        "original_filename": video.original_filename,
        "file_size_bytes": video.file_size_bytes,
        "mime_type": video.mime_type,
        "duration_sec": video.duration_sec,
        "fps": video.fps,
        "width": video.width,
        "height": video.height,
        "total_frames": video.total_frames,
        "status": video.status,
        "progress_pct": video.progress_pct,
        "error_message": video.error_message,
        "has_processed_video": has_processed,
        "latest_session_id": latest_session.id if latest_session else None,
        "latest_session": (
            {
                "id": latest_session.id,
                "status": latest_session.status,
                "model_name": latest_session.model_name,
                "conf_threshold": latest_session.conf_threshold,
                "reid_threshold": latest_session.reid_threshold,
                "uncertain_threshold": latest_session.uncertain_threshold,
                "max_lost_frames": latest_session.max_lost_frames,
                "total_frames_processed": latest_session.total_frames_processed,
                "avg_fps": latest_session.avg_fps,
                "avg_confidence": latest_session.avg_confidence,
                "total_detections": latest_session.total_detections,
                "total_tracks": latest_session.total_tracks,
                "active_tracks": latest_session.active_tracks,
                "lost_tracks": latest_session.lost_tracks,
                "recovered_tracks": latest_session.recovered_tracks,
                "uncertain_tracks": latest_session.uncertain_tracks,
                "id_switches": latest_session.id_switches,
            }
            if latest_session
            else None
        ),
        "created_at": video.created_at.isoformat(),
        "updated_at": video.updated_at.isoformat(),
    }


@router.get("")
def list_videos(db: Session = Depends(get_db)) -> Dict[str, Any]:
    videos = db.query(UploadedVideo).order_by(desc(UploadedVideo.created_at)).all()
    return {
        "videos": [_serialize_video(v, db) for v in videos],
        "available_models": AVAILABLE_MODELS,
        "allowed_extensions": sorted(ALLOWED_VIDEO_EXTENSIONS),
    }


@router.post("/upload")
async def upload_video(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported video format '{ext}'. Supported formats: {', '.join(sorted(ALLOWED_VIDEO_EXTENSIONS))}",
        )

    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest_path = UPLOAD_DIR / stored_name

    total_bytes = 0
    try:
        with open(dest_path, "wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_SIZE_BYTES:
                    out.close()
                    dest_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds maximum allowed size of {MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB.",
                    )
                out.write(chunk)
    except HTTPException:
        raise
    except Exception as exc:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Failed to store uploaded file: {exc}")

    if total_bytes == 0:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    # Validate actual video stream with OpenCV
    cap = cv2.VideoCapture(str(dest_path))
    if not cap.isOpened():
        cap.release()
        dest_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail="Uploaded file could not be decoded as a valid video stream.",
        )

    fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
    if fps <= 0 or fps > 120:
        fps = 25.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    ret, _ = cap.read()
    cap.release()

    if not ret or width <= 0 or height <= 0:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail="Video stream contains no readable frames.",
        )

    duration_sec = round(total_frames / fps, 2) if total_frames > 0 else 0.0

    video = UploadedVideo(
        filename=stored_name,
        original_filename=file.filename,
        file_path=str(dest_path),
        file_size_bytes=total_bytes,
        mime_type=file.content_type or "video/mp4",
        duration_sec=duration_sec,
        fps=round(fps, 2),
        width=width,
        height=height,
        total_frames=total_frames,
        status="uploaded",
        progress_pct=0.0,
    )
    db.add(video)
    db.commit()
    db.refresh(video)
    return _serialize_video(video, db)


@router.get("/{video_id}")
def get_video(video_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    video = db.query(UploadedVideo).filter(UploadedVideo.id == video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found.")
    return _serialize_video(video, db)


@router.post("/{video_id}/process")
def start_video_processing(
    video_id: int,
    payload: ProcessVideoRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    video = db.query(UploadedVideo).filter(UploadedVideo.id == video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found.")

    if processing_manager.is_video_running(video_id):
        raise HTTPException(status_code=409, detail="Video is already being processed.")

    if payload.model_name not in AVAILABLE_MODELS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported model '{payload.model_name}'. Choose from: {', '.join(AVAILABLE_MODELS)}",
        )

    if payload.uncertain_threshold >= payload.reid_threshold:
        raise HTTPException(
            status_code=400,
            detail="uncertain_threshold must be lower than reid_threshold.",
        )

    session = ProcessingSession(
        video_id=video.id,
        status="pending",
        model_name=payload.model_name,
        tracker_type="ARGUS-Kalman-ByteReID",
        conf_threshold=payload.conf_threshold,
        reid_threshold=payload.reid_threshold,
        uncertain_threshold=payload.uncertain_threshold,
        max_lost_frames=payload.max_lost_frames,
    )
    db.add(session)
    video.status = "processing"
    video.progress_pct = 0.0
    video.error_message = None
    db.commit()
    db.refresh(session)

    processing_manager.start_processing(
        video_id=video.id,
        session_id=session.id,
        model_name=payload.model_name,
        conf_threshold=payload.conf_threshold,
        reid_threshold=payload.reid_threshold,
        uncertain_threshold=payload.uncertain_threshold,
        max_lost_frames=payload.max_lost_frames,
        target_classes=payload.target_classes,
    )

    return {
        "message": "Processing started",
        "video_id": video.id,
        "session_id": session.id,
        "status": "processing",
    }


@router.post("/{video_id}/stop")
def stop_video_processing(video_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    video = db.query(UploadedVideo).filter(UploadedVideo.id == video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found.")

    stopped = processing_manager.stop_processing(video_id)
    if not stopped:
        if video.status == "processing":
            video.status = "stopped"
            db.commit()
        return {"message": "No active processing thread for this video.", "stopped": False}
    return {"message": "Stop signal sent. Finalizing tracked frames...", "stopped": True}


@router.get("/{video_id}/stream/original")
def stream_original_video(video_id: int, db: Session = Depends(get_db)):
    video = db.query(UploadedVideo).filter(UploadedVideo.id == video_id).first()
    if not video or not Path(video.file_path).exists():
        raise HTTPException(status_code=404, detail="Original video file not found.")
    return FileResponse(
        path=video.file_path,
        media_type=video.mime_type or "video/mp4",
        filename=video.original_filename,
    )


@router.get("/{video_id}/stream/processed")
def stream_processed_video(video_id: int, db: Session = Depends(get_db)):
    video = db.query(UploadedVideo).filter(UploadedVideo.id == video_id).first()
    if not video or not video.processed_video_path or not Path(video.processed_video_path).exists():
        raise HTTPException(status_code=404, detail="Processed video not available yet.")
    return FileResponse(
        path=video.processed_video_path,
        media_type="video/mp4",
        filename=f"argus_x_{Path(video.original_filename).stem}.mp4",
    )


@router.delete("/{video_id}")
def delete_video(video_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    video = db.query(UploadedVideo).filter(UploadedVideo.id == video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found.")

    if processing_manager.is_video_running(video_id):
        processing_manager.stop_processing(video_id)

    for p in (video.file_path, video.processed_video_path):
        if p and Path(p).exists():
            Path(p).unlink(missing_ok=True)

    db.delete(video)
    db.commit()
    return {"deleted": True, "video_id": video_id}
