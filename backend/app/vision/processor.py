"""Background video processing orchestrator for ARGUS-X."""

from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import threading
import time
from typing import Dict, List, Optional
import cv2

from app.config import PROCESSED_DIR
from app.database import SessionLocal
from app.models import (
    IdentityMemory,
    ObjectTrack,
    ProcessingSession,
    TrackingHistory,
    UploadedVideo,
)
from app.vision.detector import YOLODetector
from app.vision.tracker import ArgusTracker


class VideoProcessingManager:
    """Manages active background tracking jobs with safe cancellation."""

    def __init__(self):
        self._lock = threading.Lock()
        self._stop_events: Dict[int, threading.Event] = {}
        self._threads: Dict[int, threading.Thread] = {}

    def is_video_running(self, video_id: int) -> bool:
        with self._lock:
            th = self._threads.get(video_id)
            return th is not None and th.is_alive()

    def start_processing(
        self,
        video_id: int,
        session_id: int,
        model_name: str,
        conf_threshold: float,
        reid_threshold: float,
        uncertain_threshold: float,
        max_lost_frames: int,
        target_classes: Optional[List[str]] = None,
    ) -> None:
        stop_event = threading.Event()
        with self._lock:
            self._stop_events[video_id] = stop_event
            th = threading.Thread(
                target=self._run_job,
                args=(
                    video_id,
                    session_id,
                    stop_event,
                    model_name,
                    conf_threshold,
                    reid_threshold,
                    uncertain_threshold,
                    max_lost_frames,
                    target_classes,
                ),
                daemon=True,
            )
            self._threads[video_id] = th
            th.start()

    def stop_processing(self, video_id: int) -> bool:
        with self._lock:
            ev = self._stop_events.get(video_id)
            if ev is not None:
                ev.set()
                return True
            return False

    def _transcode_to_h264(self, raw_path: Path, final_path: Path) -> Path:
        """Convert OpenCV mp4v output to browser-playable H.264 MP4 via bundled ffmpeg."""
        try:
            import imageio_ffmpeg

            ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
            cmd = [
                ffmpeg_exe,
                "-y",
                "-i",
                str(raw_path),
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(final_path),
            ]
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
            if proc.returncode == 0 and final_path.exists() and final_path.stat().st_size > 0:
                raw_path.unlink(missing_ok=True)
                return final_path
        except Exception:
            pass
        # Fallback: keep raw_path as final_path
        if raw_path.exists():
            raw_path.replace(final_path)
        return final_path

    def _run_job(
        self,
        video_id: int,
        session_id: int,
        stop_event: threading.Event,
        model_name: str,
        conf_threshold: float,
        reid_threshold: float,
        uncertain_threshold: float,
        max_lost_frames: int,
        target_classes: Optional[List[str]],
    ) -> None:
        db = SessionLocal()
        cap: Optional[cv2.VideoCapture] = None
        writer: Optional[cv2.VideoWriter] = None

        try:
            video = db.query(UploadedVideo).filter(UploadedVideo.id == video_id).first()
            session = db.query(ProcessingSession).filter(ProcessingSession.id == session_id).first()
            if not video or not session:
                return

            session.status = "running"
            video.status = "processing"
            video.progress_pct = 0.0
            video.error_message = None
            db.commit()

            cap = cv2.VideoCapture(video.file_path)
            if not cap.isOpened():
                raise RuntimeError(f"Unable to open video file: {video.file_path}")

            fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
            if fps <= 0 or fps > 120:
                fps = 25.0
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0

            video.fps = float(round(fps, 2))
            video.width = width
            video.height = height
            if total_frames > 0:
                video.total_frames = total_frames
                video.duration_sec = round(total_frames / fps, 2)
            db.commit()

            raw_out = PROCESSED_DIR / f"session_{session_id}_raw.mp4"
            final_out = PROCESSED_DIR / f"session_{session_id}_annotated.mp4"

            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(str(raw_out), fourcc, fps, (width, height))
            if not writer.isOpened():
                raise RuntimeError("Failed to initialize VideoWriter for annotated output.")

            detector = YOLODetector(model_name=model_name)
            tracker = ArgusTracker(
                frame_width=width,
                frame_height=height,
                fps=fps,
                conf_threshold=conf_threshold,
                reid_threshold=reid_threshold,
                uncertain_threshold=uncertain_threshold,
                max_lost_frames=max_lost_frames,
            )

            frame_idx = 0
            start_wall = time.perf_counter()
            all_confs: List[float] = []
            total_detections = 0
            was_stopped = False

            while True:
                if stop_event.is_set():
                    was_stopped = True
                    break

                ret, frame = cap.read()
                if not ret:
                    break

                frame_idx += 1
                detections = detector.detect(
                    frame,
                    low_conf_floor=min(0.15, max(0.05, conf_threshold * 0.45)),
                    target_classes=target_classes,
                )
                high_dets = [d for d in detections if d.confidence >= conf_threshold]
                total_detections += len(high_dets)
                all_confs.extend(d.confidence for d in high_dets)

                visible_tracks = tracker.update(frame, detections, frame_idx)

                elapsed = max(1e-4, time.perf_counter() - start_wall)
                current_fps = frame_idx / elapsed
                annotated = tracker.render_frame(
                    frame,
                    visible_tracks,
                    frame_idx=frame_idx,
                    total_frames=total_frames if total_frames > 0 else frame_idx,
                    current_fps=current_fps,
                )
                writer.write(annotated)

                # Update live progress every 5 frames
                if frame_idx % 5 == 0 or (total_frames > 0 and frame_idx == total_frames):
                    pct = (
                        min(96.0, round((frame_idx / total_frames) * 96.0, 1))
                        if total_frames > 0
                        else min(95.0, float(frame_idx % 95))
                    )
                    video.progress_pct = pct
                    session.total_frames_processed = frame_idx
                    session.avg_fps = round(current_fps, 2)
                    session.total_detections = total_detections
                    session.avg_confidence = round(sum(all_confs) / len(all_confs), 4) if all_confs else 0.0
                    session.total_tracks = len(tracker.tracks)
                    session.active_tracks = sum(1 for t in tracker.tracks.values() if t.status == "Active")
                    session.lost_tracks = sum(1 for t in tracker.tracks.values() if t.status == "Lost")
                    session.recovered_tracks = tracker.total_reidentifications
                    session.uncertain_tracks = sum(1 for t in tracker.tracks.values() if t.status == "Uncertain")
                    db.commit()

            writer.release()
            writer = None
            cap.release()
            cap = None

            final_video_path = self._transcode_to_h264(raw_out, final_out)
            total_elapsed = max(1e-4, time.perf_counter() - start_wall)
            avg_fps = round(frame_idx / total_elapsed, 2) if frame_idx > 0 else 0.0

            # Persist tracks, tracking history, and identity memory
            for trk in tracker.tracks.values():
                last_bbox = trk.kalman.current_bbox
                last_vel = trk.kalman.velocity
                duration_sec = round(((trk.last_frame - trk.first_frame + 1) / fps), 2)

                db_track = ObjectTrack(
                    video_id=video.id,
                    session_id=session.id,
                    track_number=trk.track_number,
                    letter_label=trk.letter_label,
                    color_name=trk.color_name,
                    color_hex=trk.color_hex,
                    category=trk.category,
                    status=trk.status,
                    first_frame=trk.first_frame,
                    last_frame=trk.last_frame,
                    total_frames_seen=trk.total_frames_seen,
                    avg_confidence=round(trk.avg_confidence, 4),
                    max_confidence=round(trk.max_confidence, 4),
                    duration_sec=duration_sec,
                    last_bbox_json=json.dumps([round(v, 2) for v in last_bbox]),
                    last_velocity_json=json.dumps(last_vel),
                    reid_count=trk.reid_count,
                )
                db.add(db_track)
                db.flush()  # Get db_track.id

                # Persist sampled/full tracking history (store every frame up to 300 points per track, or stride)
                hist = trk.history_records
                stride = max(1, len(hist) // 250) if len(hist) > 250 else 1
                history_rows = [
                    TrackingHistory(
                        session_id=session.id,
                        track_id=db_track.id,
                        frame_index=h["frame_index"],
                        timestamp_sec=h["timestamp_sec"],
                        bbox_json=json.dumps(h["bbox"]),
                        center_x=h["center_x"],
                        center_y=h["center_y"],
                        velocity_x=h["velocity_x"],
                        velocity_y=h["velocity_y"],
                        speed=h["speed"],
                        confidence=h["confidence"],
                        state=h["state"],
                        is_predicted=h["is_predicted"],
                    )
                    for h in hist[::stride]
                ]
                db.bulk_save_objects(history_rows)

                future_pts = trk.kalman.predict_future_centers(steps=5)
                pred_bbox = trk.kalman.current_bbox
                if future_pts:
                    cx_f, cy_f = future_pts[-1]
                    w_b = last_bbox[2] - last_bbox[0]
                    h_b = last_bbox[3] - last_bbox[1]
                    pred_bbox = [cx_f - w_b * 0.5, cy_f - h_b * 0.5, cx_f + w_b * 0.5, cy_f + h_b * 0.5]

                db_mem = IdentityMemory(
                    session_id=session.id,
                    track_id=db_track.id,
                    track_number=trk.track_number,
                    letter_label=trk.letter_label,
                    color_name=trk.color_name,
                    color_hex=trk.color_hex,
                    category=trk.category,
                    first_observed_frame=trk.first_frame,
                    last_observed_frame=trk.last_frame,
                    last_known_bbox_json=json.dumps([round(v, 2) for v in last_bbox]),
                    predicted_bbox_json=json.dumps([round(v, 2) for v in pred_bbox]),
                    velocity_json=json.dumps(last_vel),
                    appearance_summary_json=json.dumps(trk.gallery.summary),
                    status=trk.status,
                    reid_history_json=json.dumps(trk.reid_history),
                    uncertainty_note=trk.uncertainty_note,
                )
                db.add(db_mem)

            # Downsample frame metrics to max ~240 points for crisp charts
            metrics = tracker.frame_metrics
            if len(metrics) > 240:
                step = max(1, len(metrics) // 240)
                metrics = metrics[::step]

            session.total_frames_processed = frame_idx
            session.avg_fps = avg_fps
            session.avg_confidence = round(sum(all_confs) / len(all_confs), 4) if all_confs else 0.0
            session.total_detections = total_detections
            session.total_tracks = len(tracker.tracks)
            session.active_tracks = sum(1 for t in tracker.tracks.values() if t.status == "Active")
            session.lost_tracks = sum(1 for t in tracker.tracks.values() if t.status == "Lost")
            session.recovered_tracks = tracker.total_reidentifications
            session.uncertain_tracks = sum(1 for t in tracker.tracks.values() if t.status == "Uncertain")
            session.id_switches = tracker.id_switches
            session.frame_metrics_json = json.dumps(metrics)
            session.category_counts_json = json.dumps(tracker.category_counts)
            session.completed_at = datetime.now(timezone.utc)

            if was_stopped:
                session.status = "stopped"
                video.status = "stopped"
                video.progress_pct = round((frame_idx / max(1, total_frames)) * 100.0, 1) if total_frames else 100.0
            else:
                session.status = "completed"
                video.status = "completed"
                video.progress_pct = 100.0
                if frame_idx > 0 and video.total_frames == 0:
                    video.total_frames = frame_idx
                    video.duration_sec = round(frame_idx / fps, 2)

            if final_video_path.exists():
                video.processed_video_path = str(final_video_path)
            db.commit()

        except Exception as exc:
            db.rollback()
            video = db.query(UploadedVideo).filter(UploadedVideo.id == video_id).first()
            session = db.query(ProcessingSession).filter(ProcessingSession.id == session_id).first()
            err = f"{type(exc).__name__}: {exc}"
            if video:
                video.status = "failed"
                video.error_message = err
            if session:
                session.status = "failed"
                session.error_message = err
                session.completed_at = datetime.now(timezone.utc)
            db.commit()
        finally:
            if writer is not None:
                writer.release()
            if cap is not None:
                cap.release()
            db.close()
            with self._lock:
                self._stop_events.pop(video_id, None)
                self._threads.pop(video_id, None)


processing_manager = VideoProcessingManager()
