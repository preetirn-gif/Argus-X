"""Report generation and download endpoints (CSV and PDF)."""

import json
from pathlib import Path
from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    GeneratedReport,
    IdentityMemory,
    ObjectTrack,
    ProcessingSession,
    UploadedVideo,
)
from app.reports.generator import (
    build_report_summary,
    generate_csv_report,
    generate_pdf_report,
)
from app.schemas import ReportGenerateRequest

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("")
def list_reports(db: Session = Depends(get_db)) -> Dict[str, Any]:
    reports = db.query(GeneratedReport).order_by(desc(GeneratedReport.created_at)).all()
    videos = {v.id: v.original_filename for v in db.query(UploadedVideo).all()}
    return {
        "reports": [
            {
                "id": r.id,
                "video_id": r.video_id,
                "video_name": videos.get(r.video_id, f"Video #{r.video_id}"),
                "session_id": r.session_id,
                "title": r.title,
                "report_format": r.report_format,
                "summary": json.loads(r.summary_json) if r.summary_json else {},
                "file_exists": Path(r.file_path).exists(),
                "created_at": r.created_at.isoformat(),
            }
            for r in reports
        ]
    }


@router.post("/generate")
def create_report(payload: ReportGenerateRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    video = db.query(UploadedVideo).filter(UploadedVideo.id == payload.video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found.")

    if payload.session_id:
        session = (
            db.query(ProcessingSession)
            .filter(
                ProcessingSession.id == payload.session_id,
                ProcessingSession.video_id == payload.video_id,
            )
            .first()
        )
    else:
        session = (
            db.query(ProcessingSession)
            .filter(ProcessingSession.video_id == payload.video_id)
            .order_by(desc(ProcessingSession.id))
            .first()
        )

    if not session:
        raise HTTPException(
            status_code=400,
            detail="No processing session found for this video. Process the video before generating a report.",
        )

    tracks = (
        db.query(ObjectTrack)
        .filter(ObjectTrack.session_id == session.id)
        .order_by(ObjectTrack.track_number.asc())
        .all()
    )
    memories = (
        db.query(IdentityMemory)
        .filter(IdentityMemory.session_id == session.id)
        .order_by(IdentityMemory.track_number.asc())
        .all()
    )

    summary = build_report_summary(video, session, tracks, memories)
    if payload.report_format == "csv":
        out_path = generate_csv_report(video, session, tracks, memories, summary)
    else:
        out_path = generate_pdf_report(video, session, tracks, memories, summary)

    title = payload.title or f"ARGUS-X Report · {video.original_filename} (Session #{session.id})"
    report = GeneratedReport(
        video_id=video.id,
        session_id=session.id,
        title=title,
        report_format=payload.report_format,
        file_path=str(out_path),
        summary_json=json.dumps(summary),
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return {
        "id": report.id,
        "video_id": report.video_id,
        "video_name": video.original_filename,
        "session_id": report.session_id,
        "title": report.title,
        "report_format": report.report_format,
        "summary": summary,
        "created_at": report.created_at.isoformat(),
    }


@router.get("/{report_id}/download")
def download_report(report_id: int, db: Session = Depends(get_db)):
    report = db.query(GeneratedReport).filter(GeneratedReport.id == report_id).first()
    if not report or not Path(report.file_path).exists():
        raise HTTPException(status_code=404, detail="Report file not found.")

    media_type = "text/csv" if report.report_format == "csv" else "application/pdf"
    return FileResponse(
        path=report.file_path,
        media_type=media_type,
        filename=Path(report.file_path).name,
    )


@router.delete("/{report_id}")
def delete_report(report_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    report = db.query(GeneratedReport).filter(GeneratedReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")

    if report.file_path and Path(report.file_path).exists():
        Path(report.file_path).unlink(missing_ok=True)
    db.delete(report)
    db.commit()
    return {"deleted": True, "report_id": report_id}
