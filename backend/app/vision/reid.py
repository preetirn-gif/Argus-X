"""Appearance-based feature extraction and Re-Identification gallery for ARGUS-X."""

from collections import deque
from typing import Any, Deque, Dict, List, Optional, Tuple
import cv2
import numpy as np


def _l2_normalize(vec: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(vec))
    if norm < 1e-8:
        return vec
    return (vec / norm).astype(np.float32)


def extract_appearance_feature(
    frame_bgr: np.ndarray,
    bbox: List[float],
) -> Tuple[Optional[np.ndarray], Dict[str, Any]]:
    """
    Extract a multi-part appearance descriptor combining:
    1. 3-stripe spatial HSV color histograms (robust to vertical layout & partial occlusion)
    2. Global Lab color moments (robust to moderate lighting shifts)
    3. Coarse 2x4 spatial Sobel gradient orientation histogram (structural texture)
    4. Normalized aspect ratio feature

    Returns (feature_vector, summary_dict).
    """
    h_img, w_img = frame_bgr.shape[:2]
    x1 = max(0, min(w_img - 1, int(round(bbox[0]))))
    y1 = max(0, min(h_img - 1, int(round(bbox[1]))))
    x2 = max(x1 + 1, min(w_img, int(round(bbox[2]))))
    y2 = max(y1 + 1, min(h_img, int(round(bbox[3]))))

    crop = frame_bgr[y1:y2, x1:x2]
    if crop.size == 0 or crop.shape[0] < 4 or crop.shape[1] < 4:
        return None, {}

    resized = cv2.resize(crop, (64, 128), interpolation=cv2.INTER_AREA)

    # 1. Three horizontal spatial stripes in HSV
    hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)
    stripes = [hsv[0:42, :], hsv[42:86, :], hsv[86:128, :]]
    hist_parts: List[np.ndarray] = []
    for stripe in stripes:
        # Hue (12 bins) + Saturation (6 bins) + Value (4 bins) -> 22 dims per stripe
        h_hist = cv2.calcHist([stripe], [0], None, [12], [0, 180]).flatten()
        s_hist = cv2.calcHist([stripe], [1], None, [6], [0, 256]).flatten()
        v_hist = cv2.calcHist([stripe], [2], None, [4], [0, 256]).flatten()
        stripe_vec = np.concatenate([
            _l2_normalize(h_hist) * 1.4,
            _l2_normalize(s_hist) * 1.0,
            _l2_normalize(v_hist) * 0.7,
        ])
        hist_parts.append(stripe_vec)

    # 2. Global Lab color moments (6 dims)
    lab = cv2.cvtColor(resized, cv2.COLOR_BGR2LAB).astype(np.float32) / 255.0
    lab_mean = lab.mean(axis=(0, 1))
    lab_std = lab.std(axis=(0, 1))
    lab_vec = _l2_normalize(np.concatenate([lab_mean, lab_std])) * 0.9

    # 3. Spatial Sobel gradient orientation histogram (2x4 cells x 8 bins = 64 dims)
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag, ang = cv2.cartToPolar(gx, gy, angleInDegrees=True)
    bins = np.clip((ang / 45.0).astype(np.int32), 0, 7)

    grad_cells: List[np.ndarray] = []
    cell_h, cell_w = 32, 32
    for r in range(4):
        for c in range(2):
            m_cell = mag[r * cell_h:(r + 1) * cell_h, c * cell_w:(c + 1) * cell_w]
            b_cell = bins[r * cell_h:(r + 1) * cell_h, c * cell_w:(c + 1) * cell_w]
            cell_hist = np.bincount(b_cell.ravel(), weights=m_cell.ravel(), minlength=8).astype(np.float32)
            grad_cells.append(_l2_normalize(cell_hist))
    grad_vec = _l2_normalize(np.concatenate(grad_cells)) * 1.1

    # 4. Aspect ratio cue (2 dims)
    aspect = (x2 - x1) / max(1.0, float(y2 - y1))
    aspect_vec = np.array([min(3.0, aspect) / 3.0, min(3.0, 1.0 / max(0.1, aspect)) / 3.0], dtype=np.float32) * 0.4

    full_feature = _l2_normalize(np.concatenate(hist_parts + [lab_vec, grad_vec, aspect_vec]))

    # Compact human-readable summary for Identity Memory persistence
    mean_bgr = crop.mean(axis=(0, 1))
    summary = {
        "dominant_rgb": [int(mean_bgr[2]), int(mean_bgr[1]), int(mean_bgr[0])],
        "aspect_ratio": round(aspect, 3),
        "crop_size": [int(x2 - x1), int(y2 - y1)],
        "brightness": round(float(gray.mean()), 3),
        "feature_dims": int(full_feature.shape[0]),
        "signature_preview": [round(float(v), 4) for v in full_feature[:12]],
    }
    return full_feature, summary


class AppearanceGallery:
    """Maintains an EMA appearance prototype plus diverse exemplar embeddings for a track."""

    def __init__(self, initial_feature: Optional[np.ndarray], summary: Dict[str, Any]):
        self.ema_feature: Optional[np.ndarray] = initial_feature.copy() if initial_feature is not None else None
        self.exemplars: Deque[np.ndarray] = deque(maxlen=6)
        if initial_feature is not None:
            self.exemplars.append(initial_feature.copy())
        self.summary: Dict[str, Any] = summary

    def update(self, feature: Optional[np.ndarray], summary: Dict[str, Any], alpha: float = 0.22) -> None:
        if feature is None:
            return
        if self.ema_feature is None:
            self.ema_feature = feature.copy()
        else:
            blended = (1.0 - alpha) * self.ema_feature + alpha * feature
            self.ema_feature = _l2_normalize(blended)

        # Store diverse exemplar if sufficiently distinct from last exemplar
        if len(self.exemplars) == 0:
            self.exemplars.append(feature.copy())
        else:
            last_sim = float(np.dot(self.exemplars[-1], feature))
            if last_sim < 0.94 or len(self.exemplars) < 3:
                self.exemplars.append(feature.copy())

        if summary:
            self.summary = summary

    def similarity(self, query_feature: Optional[np.ndarray]) -> float:
        """Compute robust cosine similarity [0, 1] against EMA and exemplar gallery."""
        if query_feature is None or self.ema_feature is None:
            return 0.0

        ema_sim = float(np.dot(self.ema_feature, query_feature))
        if len(self.exemplars) > 0:
            ex_sims = [float(np.dot(ex, query_feature)) for ex in self.exemplars]
            max_ex_sim = max(ex_sims)
            score = 0.55 * ema_sim + 0.45 * max_ex_sim
        else:
            score = ema_sim

        # Map cosine similarity [-1, 1] -> [0, 1] cleanly (positive descriptors live in [0, 1])
        return float(max(0.0, min(1.0, score)))
