"""ARGUS-X Multi-Object Tracker with Identity Memory, Re-ID, and Confidence-Aware States."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import math
import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment

from app.config import get_identity_color, index_to_letter_label
from app.vision.detector import Detection
from app.vision.motion import (
    KalmanBoxTracker,
    compute_iou_matrix,
    compute_motion_feasibility,
)
from app.vision.reid import AppearanceGallery, extract_appearance_feature


@dataclass
class TrackState:
    track_number: int
    letter_label: str
    color_name: str
    color_hex: str
    color_bgr: Tuple[int, int, int]
    category: str
    kalman: KalmanBoxTracker
    gallery: AppearanceGallery
    first_frame: int
    last_frame: int
    status: str = "Active"  # Active, Lost, Re-identified, Uncertain
    total_frames_seen: int = 1
    missed_frames: int = 0
    reid_recovery_streak: int = 0
    reid_count: int = 0
    confidences: List[float] = field(default_factory=list)
    max_confidence: float = 0.0
    reid_history: List[Dict[str, Any]] = field(default_factory=list)
    uncertainty_note: Optional[str] = None
    history_records: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def avg_confidence(self) -> float:
        return float(sum(self.confidences) / len(self.confidences)) if self.confidences else 0.0


class ArgusTracker:
    """
    Confidence-aware multi-object tracker combining:
    - Kalman Filter motion estimation & future trajectory projection
    - ByteTrack-style two-stage association (high-conf + low-conf occlusion recovery)
    - Persistent Identity Memory with multi-part appearance + motion Re-Identification
    - Ambiguity detection preventing forced ID switches (Uncertain state)
    - Combined 3-feature identity (Numerical ID + Letter Label + Consistent Color)
    """

    def __init__(
        self,
        frame_width: int,
        frame_height: int,
        fps: float,
        conf_threshold: float = 0.35,
        reid_threshold: float = 0.68,
        uncertain_threshold: float = 0.48,
        max_lost_frames: int = 90,
    ):
        self.frame_width = max(1, frame_width)
        self.frame_height = max(1, frame_height)
        self.frame_diag = math.hypot(self.frame_width, self.frame_height)
        self.fps = max(1.0, fps)
        self.conf_threshold = conf_threshold
        self.reid_threshold = reid_threshold
        self.uncertain_threshold = min(uncertain_threshold, reid_threshold - 0.05)
        self.max_lost_frames = max_lost_frames

        self._next_track_number = 1
        self.tracks: Dict[int, TrackState] = {}
        self.id_switches = 0
        self.total_reidentifications = 0
        self.frame_metrics: List[Dict[str, Any]] = []
        self.category_counts: Dict[str, int] = {}

    def _spawn_track(
        self,
        det: Detection,
        feature: Optional[np.ndarray],
        summary: Dict[str, Any],
        frame_idx: int,
        initial_status: str = "Active",
        uncertainty_note: Optional[str] = None,
    ) -> TrackState:
        num = self._next_track_number
        self._next_track_number += 1

        letter = index_to_letter_label(num)
        color = get_identity_color(num)

        kalman = KalmanBoxTracker(det.bbox)
        gallery = AppearanceGallery(feature, summary)
        track = TrackState(
            track_number=num,
            letter_label=letter,
            color_name=str(color["name"]),
            color_hex=str(color["hex"]),
            color_bgr=tuple(color["bgr"]),  # type: ignore[arg-type]
            category=det.category,
            kalman=kalman,
            gallery=gallery,
            first_frame=frame_idx,
            last_frame=frame_idx,
            status=initial_status,
            total_frames_seen=1,
            confidences=[det.confidence],
            max_confidence=det.confidence,
            uncertainty_note=uncertainty_note,
        )
        self.tracks[num] = track
        self.category_counts[det.category] = self.category_counts.get(det.category, 0) + 1
        self._record_history(track, frame_idx, det.bbox, det.confidence, is_predicted=False)
        return track

    def _record_history(
        self,
        track: TrackState,
        frame_idx: int,
        bbox: List[float],
        confidence: float,
        is_predicted: bool,
    ) -> None:
        cx = (bbox[0] + bbox[2]) * 0.5
        cy = (bbox[1] + bbox[3]) * 0.5
        vel = track.kalman.velocity
        track.history_records.append(
            {
                "frame_index": frame_idx,
                "timestamp_sec": round(frame_idx / self.fps, 3),
                "bbox": [round(float(v), 2) for v in bbox],
                "center_x": round(float(cx), 2),
                "center_y": round(float(cy), 2),
                "velocity_x": vel["vx"],
                "velocity_y": vel["vy"],
                "speed": vel["speed"],
                "confidence": round(float(confidence), 4),
                "state": track.status,
                "is_predicted": is_predicted,
            }
        )

    def update(self, frame_bgr: np.ndarray, detections: List[Detection], frame_idx: int) -> List[TrackState]:
        """Process one video frame and return tracks present/predicted on this frame."""
        # 1. Predict all existing tracks with Kalman Filter
        for track in self.tracks.values():
            track.kalman.predict()

        # Partition detections into high-conf and low-conf (ByteTrack style)
        high_dets = [d for d in detections if d.confidence >= self.conf_threshold]
        low_dets = [d for d in detections if 0.15 <= d.confidence < self.conf_threshold]

        # Extract appearance features for high-confidence detections once
        high_features: List[Tuple[Optional[np.ndarray], Dict[str, Any]]] = [
            extract_appearance_feature(frame_bgr, d.bbox) for d in high_dets
        ]

        active_pool = [
            t for t in self.tracks.values()
            if t.status in ("Active", "Re-identified", "Uncertain") and t.missed_frames <= 6
        ]

        matched_track_nums = set()
        matched_high_indices = set()

        # 2. Stage 1: Associate active tracks with high-confidence detections
        if active_pool and high_dets:
            track_boxes = np.array([t.kalman.current_bbox for t in active_pool], dtype=np.float32)
            det_boxes = np.array([d.bbox for d in high_dets], dtype=np.float32)
            iou_mat = compute_iou_matrix(track_boxes, det_boxes)

            cost_mat = np.ones((len(active_pool), len(high_dets)), dtype=np.float32) * 1e5
            for i, trk in enumerate(active_pool):
                for j, det in enumerate(high_dets):
                    if trk.category != det.category:
                        continue
                    iou = float(iou_mat[i, j])
                    feat, _ = high_features[j]
                    app_sim = trk.gallery.similarity(feat)
                    motion_sim = compute_motion_feasibility(trk.kalman, det.bbox, self.frame_diag, trk.missed_frames)

                    # Gate: either strong IoU OR solid motion + appearance
                    if iou >= 0.18 or (motion_sim >= 0.55 and app_sim >= 0.58):
                        combined_sim = 0.50 * iou + 0.35 * app_sim + 0.15 * motion_sim
                        cost_mat[i, j] = 1.0 - combined_sim

            row_idx, col_idx = linear_sum_assignment(cost_mat)
            for r, c in zip(row_idx, col_idx):
                if cost_mat[r, c] > 0.78:
                    continue
                trk = active_pool[r]
                det = high_dets[c]
                feat, summary = high_features[c]
                self._confirm_match(trk, det, feat, summary, frame_idx, was_reid=False)
                matched_track_nums.add(trk.track_number)
                matched_high_indices.add(c)

        # 3. Stage 2: ByteTrack low-confidence recovery for active tracks still unmatched
        remaining_active = [
            t for t in active_pool if t.track_number not in matched_track_nums
        ]
        if remaining_active and low_dets:
            track_boxes = np.array([t.kalman.current_bbox for t in remaining_active], dtype=np.float32)
            low_boxes = np.array([d.bbox for d in low_dets], dtype=np.float32)
            iou_mat = compute_iou_matrix(track_boxes, low_boxes)

            cost_mat = np.ones((len(remaining_active), len(low_dets)), dtype=np.float32) * 1e5
            for i, trk in enumerate(remaining_active):
                for j, det in enumerate(low_dets):
                    if trk.category != det.category:
                        continue
                    iou = float(iou_mat[i, j])
                    if iou >= 0.28:
                        cost_mat[i, j] = 1.0 - iou

            row_idx, col_idx = linear_sum_assignment(cost_mat)
            for r, c in zip(row_idx, col_idx):
                if cost_mat[r, c] > 0.72:
                    continue
                trk = remaining_active[r]
                det = low_dets[c]
                # Update motion with low-conf detection, keep appearance gallery untouched to avoid pollution
                trk.kalman.update(det.bbox)
                trk.last_frame = frame_idx
                trk.missed_frames = 0
                trk.total_frames_seen += 1
                trk.confidences.append(det.confidence)
                trk.max_confidence = max(trk.max_confidence, det.confidence)
                matched_track_nums.add(trk.track_number)
                self._record_history(trk, frame_idx, det.bbox, det.confidence, is_predicted=False)

        # 4. Stage 3: Long-Term Re-Identification from Identity Memory for unmatched high-conf detections
        unmatched_high_indices = [i for i in range(len(high_dets)) if i not in matched_high_indices]
        memory_candidates = [
            t for t in self.tracks.values()
            if t.track_number not in matched_track_nums
            and t.status in ("Lost", "Uncertain")
            and (frame_idx - t.last_frame) <= max(self.max_lost_frames * 2, 180)
        ]

        reid_claimed_tracks = set()
        for idx in unmatched_high_indices:
            det = high_dets[idx]
            feat, summary = high_features[idx]

            scored_candidates: List[Tuple[float, float, float, TrackState]] = []
            for mem_trk in memory_candidates:
                if mem_trk.track_number in reid_claimed_tracks:
                    continue
                if mem_trk.category != det.category:
                    continue
                frames_lost = max(1, frame_idx - mem_trk.last_frame)
                app_sim = mem_trk.gallery.similarity(feat)
                motion_sim = compute_motion_feasibility(mem_trk.kalman, det.bbox, self.frame_diag, frames_lost)

                # Decay motion weight for long disappearances / camera motion
                motion_weight = max(0.08, 0.30 * math.exp(-frames_lost / 45.0))
                app_weight = 1.0 - motion_weight
                combined = app_weight * app_sim + motion_weight * motion_sim
                scored_candidates.append((combined, app_sim, motion_sim, mem_trk))

            scored_candidates.sort(key=lambda item: item[0], reverse=True)

            if scored_candidates:
                best_score, best_app, best_mot, best_trk = scored_candidates[0]
                second_score = scored_candidates[1][0] if len(scored_candidates) > 1 else 0.0
                margin = best_score - second_score

                # Ambiguity guard: prevent forcing a match among similar-looking objects
                is_ambiguous = len(scored_candidates) > 1 and margin < 0.055 and best_score < (self.reid_threshold + 0.09)

                if best_score >= self.reid_threshold and not is_ambiguous:
                    reid_claimed_tracks.add(best_trk.track_number)
                    matched_track_nums.add(best_trk.track_number)
                    self._recover_identity(
                        best_trk,
                        det,
                        feat,
                        summary,
                        frame_idx,
                        best_score,
                        best_app,
                        best_mot,
                    )
                    continue

                if best_score >= self.uncertain_threshold:
                    reason = (
                        f"Ambiguous similarity ({best_score:.2f}, margin {margin:.2f}) near "
                        f"{best_trk.category} {best_trk.letter_label} (ID {best_trk.track_number:02d})"
                        if is_ambiguous
                        else f"Borderline Re-ID score ({best_score:.2f} < {self.reid_threshold:.2f}) vs "
                        f"{best_trk.category} {best_trk.letter_label} (ID {best_trk.track_number:02d})"
                    )
                    new_trk = self._spawn_track(
                        det,
                        feat,
                        summary,
                        frame_idx,
                        initial_status="Uncertain",
                        uncertainty_note=reason,
                    )
                    matched_track_nums.add(new_trk.track_number)
                    continue

            # No reliable or uncertain match -> assign fresh identity
            new_trk = self._spawn_track(det, feat, summary, frame_idx, initial_status="Active")
            matched_track_nums.add(new_trk.track_number)

        # 5. Update unmatched tracks (transition to Lost after brief prediction grace)
        visible_tracks: List[TrackState] = []
        for trk in self.tracks.values():
            if trk.track_number in matched_track_nums:
                visible_tracks.append(trk)
                continue

            trk.missed_frames += 1
            if trk.missed_frames <= 3 and trk.status in ("Active", "Re-identified"):
                # Short Kalman prediction bridge during 1-3 frame flicker
                pred_bbox = trk.kalman.current_bbox
                self._record_history(trk, frame_idx, pred_bbox, trk.avg_confidence * 0.85, is_predicted=True)
                visible_tracks.append(trk)
            elif trk.status != "Lost":
                trk.status = "Lost"
                trk.reid_recovery_streak = 0

        # Sample frame metrics for charts & analytics
        active_cnt = sum(1 for t in self.tracks.values() if t.status == "Active")
        lost_cnt = sum(1 for t in self.tracks.values() if t.status == "Lost")
        reid_cnt = sum(1 for t in self.tracks.values() if t.status == "Re-identified")
        uncertain_cnt = sum(1 for t in self.tracks.values() if t.status == "Uncertain")

        self.frame_metrics.append(
            {
                "frame": frame_idx,
                "time_sec": round(frame_idx / self.fps, 2),
                "detections": len(high_dets),
                "active": active_cnt,
                "lost": lost_cnt,
                "reidentified": reid_cnt,
                "uncertain": uncertain_cnt,
                "total_reid_events": self.total_reidentifications,
            }
        )
        return visible_tracks

    def _confirm_match(
        self,
        trk: TrackState,
        det: Detection,
        feat: Optional[np.ndarray],
        summary: Dict[str, Any],
        frame_idx: int,
        was_reid: bool,
    ) -> None:
        trk.kalman.update(det.bbox)
        if det.confidence >= self.conf_threshold:
            trk.gallery.update(feat, summary)
        trk.last_frame = frame_idx
        trk.missed_frames = 0
        trk.total_frames_seen += 1
        trk.confidences.append(det.confidence)
        trk.max_confidence = max(trk.max_confidence, det.confidence)

        if trk.status == "Re-identified":
            trk.reid_recovery_streak += 1
            if trk.reid_recovery_streak >= 10:
                trk.status = "Active"
        elif trk.status == "Uncertain":
            if trk.total_frames_seen >= 8 and det.confidence >= max(0.55, self.conf_threshold):
                trk.status = "Active"
                trk.uncertainty_note = None
        else:
            trk.status = "Active"

        self._record_history(trk, frame_idx, det.bbox, det.confidence, is_predicted=False)

    def _recover_identity(
        self,
        trk: TrackState,
        det: Detection,
        feat: Optional[np.ndarray],
        summary: Dict[str, Any],
        frame_idx: int,
        combined_score: float,
        app_sim: float,
        motion_sim: float,
    ) -> None:
        lost_duration_frames = max(1, frame_idx - trk.last_frame)
        event = {
            "recovered_at_frame": frame_idx,
            "recovered_at_sec": round(frame_idx / self.fps, 2),
            "lost_for_frames": lost_duration_frames,
            "lost_for_sec": round(lost_duration_frames / self.fps, 2),
            "combined_score": round(combined_score, 4),
            "appearance_similarity": round(app_sim, 4),
            "motion_feasibility": round(motion_sim, 4),
            "detection_confidence": round(det.confidence, 4),
            "previous_status": trk.status,
        }
        trk.reid_history.append(event)
        trk.reid_count += 1
        self.total_reidentifications += 1

        trk.kalman.update(det.bbox)
        trk.gallery.update(feat, summary, alpha=0.18)
        trk.last_frame = frame_idx
        trk.missed_frames = 0
        trk.total_frames_seen += 1
        trk.reid_recovery_streak = 1
        trk.status = "Re-identified"
        trk.uncertainty_note = None
        trk.confidences.append(det.confidence)
        trk.max_confidence = max(trk.max_confidence, det.confidence)
        self._record_history(trk, frame_idx, det.bbox, det.confidence, is_predicted=False)

    def render_frame(
        self,
        frame_bgr: np.ndarray,
        visible_tracks: List[TrackState],
        frame_idx: int,
        total_frames: int,
        current_fps: float,
    ) -> np.ndarray:
        """Render ARGUS-X HUD bounding boxes, combined 3-part IDs, trajectories, and telemetry."""
        canvas = frame_bgr.copy()
        h, w = canvas.shape[:2]

        for trk in visible_tracks:
            bbox = trk.kalman.current_bbox
            x1 = max(0, min(w - 1, int(round(bbox[0]))))
            y1 = max(0, min(h - 1, int(round(bbox[1]))))
            x2 = max(x1 + 2, min(w - 1, int(round(bbox[2]))))
            y2 = max(y1 + 2, min(h - 1, int(round(bbox[3]))))

            color = trk.color_bgr
            thickness = 2 if trk.status != "Re-identified" else 3

            # Draw trajectory trail
            pts = list(trk.kalman.trajectory)
            if len(pts) >= 2:
                for k in range(1, len(pts)):
                    alpha = k / len(pts)
                    p1 = (int(round(pts[k - 1][0])), int(round(pts[k - 1][1])))
                    p2 = (int(round(pts[k][0])), int(round(pts[k][1])))
                    trail_color = (
                        int(color[0] * (0.4 + 0.6 * alpha)),
                        int(color[1] * (0.4 + 0.6 * alpha)),
                        int(color[2] * (0.4 + 0.6 * alpha)),
                    )
                    cv2.line(canvas, p1, p2, trail_color, 2, cv2.LINE_AA)

            # Draw predicted motion vector arrow
            future_pts = trk.kalman.predict_future_centers(steps=6)
            if future_pts:
                cx, cy = int(round(trk.kalman.center[0])), int(round(trk.kalman.center[1]))
                fx, fy = int(round(future_pts[-1][0])), int(round(future_pts[-1][1]))
                if math.hypot(fx - cx, fy - cy) > 4.0:
                    cv2.arrowedLine(canvas, (cx, cy), (fx, fy), (255, 225, 40), 2, cv2.LINE_AA, tipLength=0.3)

            # Bounding box + corner accents
            cv2.rectangle(canvas, (x1, y1), (x2, y2), color, thickness, cv2.LINE_AA)
            corner = max(8, min(18, (x2 - x1) // 4, (y2 - y1) // 4))
            for cx_p, cy_p, dx, dy in [
                (x1, y1, 1, 1),
                (x2, y1, -1, 1),
                (x1, y2, 1, -1),
                (x2, y2, -1, -1),
            ]:
                cv2.line(canvas, (cx_p, cy_p), (cx_p + dx * corner, cy_p), color, thickness + 1, cv2.LINE_AA)
                cv2.line(canvas, (cx_p, cy_p), (cx_p, cy_p + dy * corner), color, thickness + 1, cv2.LINE_AA)

            # Combined 3-feature label: Category Letter - ID NN | Color | Conf | State
            last_conf = trk.confidences[-1] if trk.confidences else 0.0
            state_tag = {
                "Active": "ACTIVE",
                "Re-identified": "RE-ID",
                "Uncertain": "UNCERTAIN",
                "Lost": "PRED",
            }.get(trk.status, trk.status.upper())

            label = (
                f"{trk.category} {trk.letter_label} - ID {trk.track_number:02d} "
                f"[{trk.color_name}] {int(round(last_conf * 100))}% {state_tag}"
            )
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.48 if w >= 640 else 0.40
            (tw, th), baseline = cv2.getTextSize(label, font, font_scale, 1)

            pill_y1 = max(0, y1 - th - 10)
            pill_y2 = pill_y1 + th + 8
            pill_x2 = min(w - 1, x1 + tw + 18)

            # Color swatch + label pill
            cv2.rectangle(canvas, (x1, pill_y1), (pill_x2, pill_y2), (14, 22, 40), -1)
            cv2.rectangle(canvas, (x1, pill_y1), (x1 + 8, pill_y2), color, -1)
            cv2.rectangle(canvas, (x1, pill_y1), (pill_x2, pill_y2), color, 1)
            cv2.putText(
                canvas,
                label,
                (x1 + 12, pill_y2 - 5),
                font,
                font_scale,
                (240, 248, 255),
                1,
                cv2.LINE_AA,
            )

        # Top HUD telemetry overlay
        active_n = sum(1 for t in self.tracks.values() if t.status == "Active")
        lost_n = sum(1 for t in self.tracks.values() if t.status == "Lost")
        reid_n = sum(1 for t in self.tracks.values() if t.status == "Re-identified")
        unc_n = sum(1 for t in self.tracks.values() if t.status == "Uncertain")

        hud_text = (
            f"ARGUS-X | Frame {frame_idx}/{max(total_frames, frame_idx)} | "
            f"Active:{active_n} Lost:{lost_n} Re-ID:{reid_n} Uncertain:{unc_n} | "
            f"Recovered:{self.total_reidentifications} | {current_fps:.1f} FPS"
        )
        overlay = canvas.copy()
        cv2.rectangle(overlay, (0, 0), (w, 30), (8, 14, 28), -1)
        cv2.addWeighted(overlay, 0.72, canvas, 0.28, 0, canvas)
        cv2.putText(canvas, hud_text, (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (56, 210, 255), 1, cv2.LINE_AA)
        return canvas
