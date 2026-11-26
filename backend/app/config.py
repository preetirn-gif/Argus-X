"""Configuration settings and color/identity palette for ARGUS-X."""

from pathlib import Path
from typing import List, Dict
import os

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
PROCESSED_DIR = DATA_DIR / "processed"
REPORTS_DIR = DATA_DIR / "reports"
ULTRALYTICS_DIR = DATA_DIR / "ultralytics"
DB_PATH = DATA_DIR / "argus_x.db"

for _dir in (DATA_DIR, UPLOAD_DIR, PROCESSED_DIR, REPORTS_DIR, ULTRALYTICS_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

os.environ.setdefault("YOLO_CONFIG_DIR", str(ULTRALYTICS_DIR))

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v"}
ALLOWED_MIME_PREFIXES = ("video/", "application/octet-stream")
MAX_UPLOAD_SIZE_BYTES = 500 * 1024 * 1024  # 500 MB

DEFAULT_MODEL_NAME = "yolov8n.pt"
AVAILABLE_MODELS = ["yolov8n.pt", "yolov8s.pt", "yolov8m.pt"]

# High-contrast, distinct identity color palette (BGR for OpenCV, HEX for Web UI)
IDENTITY_COLOR_PALETTE: List[Dict[str, str]] = [
    {"name": "Red", "hex": "#EF4444", "bgr": (68, 68, 239)},
    {"name": "Blue", "hex": "#3B82F6", "bgr": (246, 130, 59)},
    {"name": "Green", "hex": "#10B981", "bgr": (129, 185, 16)},
    {"name": "Yellow", "hex": "#FACC15", "bgr": (21, 204, 250)},
    {"name": "Cyan", "hex": "#06B6D4", "bgr": (212, 182, 6)},
    {"name": "Magenta", "hex": "#EC4899", "bgr": (153, 72, 236)},
    {"name": "Orange", "hex": "#F97316", "bgr": (22, 115, 249)},
    {"name": "Purple", "hex": "#8B5CF6", "bgr": (246, 92, 139)},
    {"name": "Lime", "hex": "#84CC16", "bgr": (22, 204, 132)},
    {"name": "Teal", "hex": "#14B8A6", "bgr": (166, 184, 20)},
    {"name": "Amber", "hex": "#F59E0B", "bgr": (11, 158, 245)},
    {"name": "Rose", "hex": "#F43F5E", "bgr": (94, 63, 244)},
    {"name": "Indigo", "hex": "#6366F1", "bgr": (241, 102, 99)},
    {"name": "Sky", "hex": "#0EA5E9", "bgr": (233, 165, 14)},
    {"name": "Emerald", "hex": "#059669", "bgr": (105, 150, 5)},
    {"name": "Violet", "hex": "#A855F7", "bgr": (247, 85, 168)},
]


def index_to_letter_label(index: int) -> str:
    """Convert 1-based track index to A, B, ..., Z, AA, AB, ..."""
    if index < 1:
        index = 1
    result = []
    n = index
    while n > 0:
        n -= 1
        result.append(chr(ord("A") + (n % 26)))
        n //= 26
    return "".join(reversed(result))


def get_identity_color(index: int) -> Dict[str, object]:
    """Return consistent color metadata for a 1-based track index."""
    return IDENTITY_COLOR_PALETTE[(index - 1) % len(IDENTITY_COLOR_PALETTE)]
