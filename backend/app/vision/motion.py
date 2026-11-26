"""Kalman Filter motion estimation, trajectory prediction, and IoU utilities."""

from collections import deque
from typing import Deque, Dict, List, Tuple
import math
import numpy as np


def bbox_to_z(bbox: List[float]) -> np.ndarray:
    """Convert [x1, y1, x2, y2] to [cx, cy, w, h] column vector."""
    x1, y1, x2, y2 = bbox
    w = max(1.0, x2 - x1)
    h = max(1.0, y2 - y1)
    cx = x1 + w * 0.5
    cy = y1 + h * 0.5
    return np.array([cx, cy, w, h], dtype=np.float32).reshape((4, 1))


def x_to_bbox(state: np.ndarray) -> List[float]:
    """Convert state vector [cx, cy, w, h, ...] to [x1, y1, x2, y2]."""
    cx, cy, w, h = float(state[0, 0]), float(state[1, 0]), max(2.0, float(state[2, 0])), max(2.0, float(state[3, 0]))
    return [cx - w * 0.5, cy - h * 0.5, cx + w * 0.5, cy + h * 0.5]


def compute_iou_matrix(boxes_a: np.ndarray, boxes_b: np.ndarray) -> np.ndarray:
    """Compute pairwise IoU matrix between boxes_a (N, 4) and boxes_b (M, 4)."""
    if len(boxes_a) == 0 or len(boxes_b) == 0:
        return np.zeros((len(boxes_a), len(boxes_b)), dtype=np.float32)

    ax1, ay1, ax2, ay2 = boxes_a[:, 0:1], boxes_a[:, 1:2], boxes_a[:, 2:3], boxes_a[:, 3:4]
    bx1, by1, bx2, by2 = boxes_b[:, 0], boxes_b[:, 1], boxes_b[:, 2], boxes_b[:, 3]

    inter_x1 = np.maximum(ax1, bx1)
    inter_y1 = np.maximum(ay1, by1)
    inter_x2 = np.minimum(ax2, bx2)
    inter_y2 = np.minimum(ay2, by2)

    inter_w = np.maximum(0.0, inter_x2 - inter_x1)
    inter_h = np.maximum(0.0, inter_y2 - inter_y1)
    inter_area = inter_w * inter_h

    area_a = np.maximum(1.0, (ax2 - ax1) * (ay2 - ay1))
    area_b = np.maximum(1.0, (bx2 - bx1) * (by2 - by1))
    union = area_a + area_b - inter_area + 1e-6
    return (inter_area / union).astype(np.float32)


class KalmanBoxTracker:
    """8-state Constant Velocity Kalman Filter for 2D bounding boxes."""

    def __init__(self, initial_bbox: List[float], max_history: int = 45):
        # State: [cx, cy, w, h, vx, vy, vw, vh]
        self.x = np.zeros((8, 1), dtype=np.float32)
        self.x[:4, :] = bbox_to_z(initial_bbox)

        self.F = np.eye(8, dtype=np.float32)
        for i in range(4):
            self.F[i, i + 4] = 1.0

        self.H = np.zeros((4, 8), dtype=np.float32)
        for i in range(4):
            self.H[i, i] = 1.0

        # Covariance matrices tuned for visual MOT
        self.P = np.eye(8, dtype=np.float32) * 10.0
        self.P[4:, 4:] *= 50.0

        self.Q = np.eye(8, dtype=np.float32) * 0.5
        self.Q[4:, 4:] *= 0.25

        self.R = np.eye(4, dtype=np.float32) * 4.0
        self.R[2:, 2:] *= 2.5

        self.time_since_update = 0
        self.trajectory: Deque[Tuple[float, float]] = deque(maxlen=max_history)
        self.trajectory.append((float(self.x[0, 0]), float(self.x[1, 0])))

    def predict(self) -> List[float]:
        """Advance state by 1 frame and return predicted [x1, y1, x2, y2]."""
        # Damp velocity slightly if lost for many frames to prevent runaway drift
        if self.time_since_update > 5:
            self.x[4:, 0] *= 0.92

        self.x = self.F @ self.x
        self.x[2, 0] = max(4.0, self.x[2, 0])
        self.x[3, 0] = max(4.0, self.x[3, 0])
        self.P = self.F @ self.P @ self.F.T + self.Q
        self.time_since_update += 1
        return x_to_bbox(self.x)

    def update(self, bbox: List[float]) -> List[float]:
        """Update state with observed [x1, y1, x2, y2]."""
        z = bbox_to_z(bbox)
        y = z - (self.H @ self.x)
        S = self.H @ self.P @ self.H.T + self.R
        K = self.P @ self.H.T @ np.linalg.inv(S)
        self.x = self.x + K @ y
        I = np.eye(8, dtype=np.float32)
        self.P = (I - K @ self.H) @ self.P
        self.time_since_update = 0

        cx, cy = float(self.x[0, 0]), float(self.x[1, 0])
        self.trajectory.append((cx, cy))
        return x_to_bbox(self.x)

    @property
    def current_bbox(self) -> List[float]:
        return x_to_bbox(self.x)

    @property
    def center(self) -> Tuple[float, float]:
        return float(self.x[0, 0]), float(self.x[1, 0])

    @property
    def velocity(self) -> Dict[str, float]:
        vx = float(self.x[4, 0])
        vy = float(self.x[5, 0])
        speed = math.hypot(vx, vy)
        heading_deg = math.degrees(math.atan2(vy, vx)) if speed > 0.05 else 0.0
        return {
            "vx": round(vx, 3),
            "vy": round(vy, 3),
            "speed": round(speed, 3),
            "heading_deg": round(heading_deg, 2),
        }

    def predict_future_centers(self, steps: int = 8) -> List[Tuple[float, float]]:
        """Project future center points without mutating internal filter state."""
        sim_x = self.x.copy()
        points: List[Tuple[float, float]] = []
        for _ in range(steps):
            sim_x = self.F @ sim_x
            points.append((float(sim_x[0, 0]), float(sim_x[1, 0])))
        return points


def compute_motion_feasibility(
    kalman: KalmanBoxTracker,
    det_bbox: List[float],
    frame_diag: float,
    frames_lost: int,
) -> float:
    """
    Compute normalized motion proximity score [0, 1] between predicted track
    position and candidate detection. Relaxes spatial radius as frames_lost grows
    and gracefully accounts for camera/object motion.
    """
    pred_cx, pred_cy = kalman.center
    det_cx = (det_bbox[0] + det_bbox[2]) * 0.5
    det_cy = (det_bbox[1] + det_bbox[3]) * 0.5

    dist = math.hypot(det_cx - pred_cx, det_cy - pred_cy)
    # Allowed radius scales with frame diagonal and frames_lost (capped at 0.55 * diag)
    allowed_radius = min(frame_diag * 0.55, frame_diag * (0.08 + 0.012 * max(1, frames_lost)))
    if allowed_radius <= 1.0:
        return 0.0

    # Size consistency check
    pred_w = max(2.0, float(kalman.x[2, 0]))
    pred_h = max(2.0, float(kalman.x[3, 0]))
    det_w = max(2.0, det_bbox[2] - det_bbox[0])
    det_h = max(2.0, det_bbox[3] - det_bbox[1])
    size_ratio = min(pred_w / det_w, det_w / pred_w) * 0.5 + min(pred_h / det_h, det_h / pred_h) * 0.5

    dist_score = math.exp(-((dist / allowed_radius) ** 2) * 1.6)
    return float(max(0.0, min(1.0, 0.72 * dist_score + 0.28 * size_ratio)))
