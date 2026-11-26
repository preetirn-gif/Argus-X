# ARGUS-X — Advanced Multi-Object Tracking & Identity Recovery System

ARGUS-X is a full-stack computer vision platform for multi-object detection, Kalman motion estimation, persistent identity memory, appearance-based long-term re-identification, and confidence-aware track management.

## Architecture & Technology Stack

- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS, Recharts, Lucide Icons (`frontend/`)
- **Backend**: Python 3.11, FastAPI, Uvicorn, SQLAlchemy 2.0 (`backend/`)
- **Computer Vision & AI Engine**:
  - **Object Detection**: Ultralytics YOLOv8 (`yolov8n.pt`, `yolov8s.pt`, `yolov8m.pt`) with configurable confidence threshold
  - **Motion Estimation**: 8-state Constant Velocity Kalman Filter (`[cx, cy, w, h, vx, vy, vw, vh]`) with future trajectory projection & velocity vectors
  - **Multi-Object Tracking**: Two-stage ByteTrack-style association (high-confidence + low-confidence occlusion recovery) via Hungarian linear assignment
  - **Long-Term Re-Identification**: Multi-part spatial HSV color histogram + Lab color moments + 2x4 Sobel gradient orientation descriptor + EMA & exemplar gallery + motion feasibility gating
  - **Confidence-Aware Track Management**: Explicit `Active`, `Lost`, `Re-identified`, and `Uncertain` states with ambiguity-margin protection to prevent forced ID switches
  - **Combined 3-Feature Identification**: Every object keeps a persistent Numerical ID (`01`), Letter Label (`A`), and Assigned Color (`Red`) across frames and re-identification events
- **Database**: SQLite (`backend/data/argus_x.db`) with tables: `uploaded_videos`, `processing_sessions`, `object_tracks`, `tracking_history`, `identity_memory`, `generated_reports`
- **Reports**: Real database-backed CSV and PDF (`reportlab`) report generation and download
- **Video Output**: Annotated video transcoded to browser-compatible H.264 MP4 via `imageio-ffmpeg`

## Project Structure

```text
Argus-X 05/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI entrypoint & CORS
│   │   ├── config.py               # Paths, thresholds, 3-part identity color palette
│   │   ├── database.py             # SQLite engine & WAL configuration
│   │   ├── models.py               # ORM models (6 tables)
│   │   ├── schemas.py              # Pydantic request/response schemas
│   │   ├── routers/
│   │   │   ├── dashboard.py        # Live dashboard KPIs & charts
│   │   │   ├── videos.py           # Upload, validation, streaming, start/stop
│   │   │   ├── tracks.py           # Tracks, trajectory history & Identity Memory
│   │   │   ├── analytics.py        # Measured session metrics & Re-ID audit
│   │   │   └── reports.py          # CSV & PDF generation and download
│   │   ├── vision/
│   │   │   ├── detector.py         # YOLOv8 object detector
│   │   │   ├── motion.py           # 8-state Kalman Filter & motion feasibility
│   │   │   ├── reid.py             # Spatial appearance extractor & EMA gallery
│   │   │   ├── tracker.py          # ByteTrack + Identity Memory + Re-ID + HUD renderer
│   │   │   └── processor.py        # Background job runner & H.264 transcoder
│   │   └── reports/
│   │       └── generator.py        # CSV & PDF builder
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/client.ts           # Typed REST API client
│   │   ├── components/             # Layout, CombinedIdentityBadge, TrajectoryViewer
│   │   └── pages/                  # Dashboard, Video Studio, Identity Memory, Analytics, Reports
│   └── package.json
└── README.md
```

## Installation & Running

### 1. Backend Setup

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

> Note: On first inference run, Ultralytics automatically downloads `yolov8n.pt` (unless already cached).

### 2. Frontend Setup

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.
