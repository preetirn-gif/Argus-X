"""CSV and PDF analytical report generator for ARGUS-X."""

import csv
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.config import REPORTS_DIR
from app.models import IdentityMemory, ObjectTrack, ProcessingSession, UploadedVideo


def build_report_summary(
    video: UploadedVideo,
    session: ProcessingSession,
    tracks: List[ObjectTrack],
    memories: List[IdentityMemory],
) -> Dict[str, Any]:
    reid_events: List[Dict[str, Any]] = []
    for mem in memories:
        events = json.loads(mem.reid_history_json) if mem.reid_history_json else []
        for ev in events:
            reid_events.append(
                {
                    "track_number": mem.track_number,
                    "letter_label": mem.letter_label,
                    "color_name": mem.color_name,
                    "category": mem.category,
                    **ev,
                }
            )

    return {
        "video": {
            "id": video.id,
            "filename": video.original_filename,
            "resolution": f"{video.width}x{video.height}",
            "fps": video.fps,
            "duration_sec": video.duration_sec,
            "total_frames": video.total_frames,
        },
        "session": {
            "id": session.id,
            "status": session.status,
            "model_name": session.model_name,
            "tracker_type": session.tracker_type,
            "conf_threshold": session.conf_threshold,
            "reid_threshold": session.reid_threshold,
            "uncertain_threshold": session.uncertain_threshold,
            "frames_processed": session.total_frames_processed,
            "avg_fps": session.avg_fps,
            "avg_confidence": session.avg_confidence,
            "total_detections": session.total_detections,
            "total_tracks": session.total_tracks,
            "active_tracks": session.active_tracks,
            "lost_tracks": session.lost_tracks,
            "recovered_tracks": session.recovered_tracks,
            "uncertain_tracks": session.uncertain_tracks,
            "id_switches": session.id_switches,
        },
        "reid_events": reid_events,
        "track_count": len(tracks),
    }


def generate_csv_report(
    video: UploadedVideo,
    session: ProcessingSession,
    tracks: List[ObjectTrack],
    memories: List[IdentityMemory],
    summary: Dict[str, Any],
) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = REPORTS_DIR / f"argus_x_report_v{video.id}_s{session.id}_{stamp}.csv"

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["ARGUS-X MULTI-OBJECT TRACKING & IDENTITY RECOVERY REPORT"])
        writer.writerow(["Generated UTC", datetime.now(timezone.utc).isoformat()])
        writer.writerow([])

        writer.writerow(["VIDEO INFORMATION"])
        for k, v in summary["video"].items():
            writer.writerow([k, v])
        writer.writerow([])

        writer.writerow(["DETECTION & TRACKING STATISTICS"])
        for k, v in summary["session"].items():
            writer.writerow([k, v])
        writer.writerow([])

        writer.writerow(["OBJECT TRACKS & IDENTITY MEMORY"])
        writer.writerow(
            [
                "Track ID",
                "Letter Label",
                "Assigned Color",
                "Category",
                "Status",
                "First Frame",
                "Last Frame",
                "Frames Seen",
                "Duration (s)",
                "Avg Confidence",
                "Max Confidence",
                "Re-ID Count",
            ]
        )
        for t in tracks:
            writer.writerow(
                [
                    f"{t.track_number:02d}",
                    t.letter_label,
                    t.color_name,
                    t.category,
                    t.status,
                    t.first_frame,
                    t.last_frame,
                    t.total_frames_seen,
                    t.duration_sec,
                    round(t.avg_confidence * 100, 2),
                    round(t.max_confidence * 100, 2),
                    t.reid_count,
                ]
            )
        writer.writerow([])

        writer.writerow(["RE-IDENTIFICATION RECOVERY LOG"])
        writer.writerow(
            [
                "Track ID",
                "Letter",
                "Color",
                "Category",
                "Recovered Frame",
                "Time (s)",
                "Lost Frames",
                "Combined Score",
                "Appearance Sim",
                "Motion Sim",
            ]
        )
        for ev in summary["reid_events"]:
            writer.writerow(
                [
                    f"{ev['track_number']:02d}",
                    ev["letter_label"],
                    ev["color_name"],
                    ev["category"],
                    ev.get("recovered_at_frame"),
                    ev.get("recovered_at_sec"),
                    ev.get("lost_for_frames"),
                    ev.get("combined_score"),
                    ev.get("appearance_similarity"),
                    ev.get("motion_feasibility"),
                ]
            )
    return path


def generate_pdf_report(
    video: UploadedVideo,
    session: ProcessingSession,
    tracks: List[ObjectTrack],
    memories: List[IdentityMemory],
    summary: Dict[str, Any],
) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = REPORTS_DIR / f"argus_x_report_v{video.id}_s{session.id}_{stamp}.pdf"

    doc = SimpleDocTemplate(
        str(path),
        pagesize=letter,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.55 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ArgusTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#0B1E3D"),
        spaceAfter=6,
    )
    section_style = ParagraphStyle(
        "ArgusSection",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#1D4ED8"),
        spaceBefore=12,
        spaceAfter=6,
    )
    meta_style = ParagraphStyle(
        "ArgusMeta",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#475569"),
    )

    story = [
        Paragraph("ARGUS-X | Multi-Object Tracking & Identity Recovery Report", title_style),
        Paragraph(
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')} | "
            f"Session #{session.id} | Model: {session.model_name}",
            meta_style,
        ),
        Spacer(1, 10),
    ]

    # Video Info & Performance Metrics Table
    story.append(Paragraph("1. Video Information & Performance Metrics", section_style))
    overview_data = [
        ["Video Filename", video.original_filename, "Tracker Engine", session.tracker_type],
        ["Resolution", f"{video.width} x {video.height}", "Processed Frames", str(session.total_frames_processed)],
        ["Source FPS / Duration", f"{video.fps} FPS / {video.duration_sec}s", "Processing Speed", f"{session.avg_fps} FPS"],
        ["Detection Threshold", f"{session.conf_threshold:.2f}", "Re-ID / Uncertain", f"{session.reid_threshold:.2f} / {session.uncertain_threshold:.2f}"],
    ]
    t1 = Table(overview_data, colWidths=[1.45 * inch, 2.05 * inch, 1.45 * inch, 2.05 * inch])
    t1.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EFF6FF")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#EFF6FF")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(t1)

    # Detection & Tracking Summary
    story.append(Paragraph("2. Detection & Tracking Statistics", section_style))
    stats_data = [
        ["Total Detections", "Total Tracks", "Active", "Lost", "Recovered (Re-ID)", "Uncertain", "ID Switches", "Avg Conf"],
        [
            str(session.total_detections),
            str(session.total_tracks),
            str(session.active_tracks),
            str(session.lost_tracks),
            str(session.recovered_tracks),
            str(session.uncertain_tracks),
            str(session.id_switches),
            f"{session.avg_confidence * 100:.1f}%",
        ],
    ]
    t2 = Table(stats_data, colWidths=[0.95 * inch, 0.85 * inch, 0.7 * inch, 0.65 * inch, 1.15 * inch, 0.8 * inch, 0.85 * inch, 0.8 * inch])
    t2.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(t2)

    # Object Track History Table
    story.append(Paragraph("3. Object Tracking History & Combined Identities", section_style))
    track_rows = [["Identity", "Color", "Category", "Status", "Frames", "Duration", "Avg Conf", "Re-IDs"]]
    for trk in tracks[:40]:
        track_rows.append(
            [
                f"{trk.letter_label} - ID {trk.track_number:02d}",
                trk.color_name,
                trk.category,
                trk.status,
                f"{trk.first_frame}->{trk.last_frame} ({trk.total_frames_seen})",
                f"{trk.duration_sec:.2f}s",
                f"{trk.avg_confidence * 100:.1f}%",
                str(trk.reid_count),
            ]
        )
    t3 = Table(track_rows, colWidths=[1.15 * inch, 0.75 * inch, 0.85 * inch, 0.9 * inch, 1.35 * inch, 0.7 * inch, 0.7 * inch, 0.6 * inch])
    t3.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t3)

    # Re-Identification Results
    story.append(Paragraph("4. Re-Identification Recovery Results", section_style))
    if summary["reid_events"]:
        reid_rows = [["Identity", "Category", "Recovered Frame", "Lost Gap", "Combined", "Appearance", "Motion"]]
        for ev in summary["reid_events"][:30]:
            reid_rows.append(
                [
                    f"{ev['letter_label']} - ID {ev['track_number']:02d} ({ev['color_name']})",
                    ev["category"],
                    f"#{ev.get('recovered_at_frame')} ({ev.get('recovered_at_sec')}s)",
                    f"{ev.get('lost_for_frames')}f",
                    f"{ev.get('combined_score', 0):.3f}",
                    f"{ev.get('appearance_similarity', 0):.3f}",
                    f"{ev.get('motion_feasibility', 0):.3f}",
                ]
            )
        t4 = Table(reid_rows, colWidths=[1.65 * inch, 0.85 * inch, 1.2 * inch, 0.75 * inch, 0.85 * inch, 0.85 * inch, 0.85 * inch])
        t4.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0E7490")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(t4)
    else:
        story.append(Paragraph("No lost tracks required identity recovery during this session.", meta_style))

    doc.build(story)
    return path
