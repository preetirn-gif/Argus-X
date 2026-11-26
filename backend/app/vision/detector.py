"""YOLOv8 Object Detection wrapper for ARGUS-X."""

from dataclasses import dataclass
from typing import Dict, List, Optional
import threading
import numpy as np

from pathlib import Path
from app.config import BASE_DIR
from ultralytics import YOLO


@dataclass
class Detection:
    bbox: List[float]  # [x1, y1, x2, y2]
    confidence: float
    class_id: int
    category: str


class YOLODetector:
    """Thread-safe cached YOLOv8 object detector."""

    _model_cache: Dict[str, YOLO] = {}
    _lock = threading.Lock()

    def __init__(self, model_name: str = "yolov8n.pt"):
        self.model_name = model_name
        self.model = self._load_model(model_name)

    @classmethod
    def _load_model(cls, model_name: str) -> YOLO:
        with cls._lock:
            if model_name not in cls._model_cache:
                local_weights = BASE_DIR / model_name
                source = str(local_weights) if local_weights.exists() else model_name
                cls._model_cache[model_name] = YOLO(source)
            return cls._model_cache[model_name]

    def detect(
        self,
        frame_bgr: np.ndarray,
        low_conf_floor: float = 0.15,
        target_classes: Optional[List[str]] = None,
    ) -> List[Detection]:
        """
        Run YOLO inference down to `low_conf_floor` so the tracker can perform
        two-stage ByteTrack-style association (high-conf + low-conf occlusion recovery).
        """
        results = self.model.predict(
            source=frame_bgr,
            conf=low_conf_floor,
            iou=0.55,
            verbose=False,
        )
        detections: List[Detection] = []
        if not results:
            return detections

        res = results[0]
        names = res.names or {}
        if res.boxes is None:
            return detections

        xyxy = res.boxes.xyxy.cpu().numpy()
        confs = res.boxes.conf.cpu().numpy()
        cls_ids = res.boxes.cls.cpu().numpy().astype(int)

        allowed_set = {c.lower().strip() for c in target_classes} if target_classes else None

        for box, conf, cls_id in zip(xyxy, confs, cls_ids):
            category = str(names.get(int(cls_id), f"class_{cls_id}")).capitalize()
            if allowed_set and category.lower() not in allowed_set:
                continue
            detections.append(
                Detection(
                    bbox=[float(box[0]), float(box[1]), float(box[2]), float(box[3])],
                    confidence=float(conf),
                    class_id=int(cls_id),
                    category=category,
                )
            )
        return detections
