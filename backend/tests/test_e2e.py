"""End-to-end integration test for ARGUS-X backend, YOLOv8, Kalman Re-ID, DB, and Reports."""

import os
from pathlib import Path
import sys
import tempfile
import time
import cv2
import numpy as np
from fastapi.testclient import TestClient

# Add backend/ to sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.main import app  # noqa: E402
from app.database import init_db  # noqa: E402


def build_realistic_test_video(out_path: Path) -> None:
    """
    Create a 60-frame 640x480 MP4 using Ultralytics sample asset (zidane.jpg / bus.jpg)
    moving smoothly across a dark backdrop with a 12-frame full occlusion gap
    to exercise detection, tracking, Lost transition, and Re-Identification.
    """
    import ultralytics

    assets_dir = Path(ultralytics.__file__).resolve().parent / "assets"
    zidane_path = assets_dir / "zidane.jpg"
    img = cv2.imread(str(zidane_path))
    assert img is not None, f"Missing ultralytics sample image at {zidane_path}"

    # Resize person scene crop so it can translate across a 960x540 canvas
    sprite = cv2.resize(img, (420, 260))

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out_path), fourcc, 15.0, (960, 540))
    assert writer.isOpened(), "Failed to create synthetic test video"

    for f in range(55):
        canvas = np.full((540, 960, 3), 24, dtype=np.uint8)
        # Frames 24..33: complete occlusion (object disappears behind barrier)
        if 24 <= f <= 33:
            cv2.rectangle(canvas, (300, 100), (660, 440), (45, 55, 70), -1)
        else:
            x = int(40 + f * 8)
            y = 140
            x2 = min(960, x + sprite.shape[1])
            w_fit = x2 - x
            if w_fit > 20:
                canvas[y : y + sprite.shape[0], x:x2] = sprite[:, :w_fit]
        writer.write(canvas)

    writer.release()


def run_e2e():
    print("[1/10] Initializing DB...", flush=True)
    init_db()
    tmp_root = BACKEND_DIR / "data"
    tmp_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=str(tmp_root)) as tmpdir:
        tmp = Path(tmpdir)
        video_path = tmp / "argus_test_sequence.mp4"
        bad_path = tmp / "not_a_video.txt"
        bad_path.write_text("invalid content", encoding="utf-8")

        print("[2/10] Building test video...", flush=True)
        build_realistic_test_video(video_path)

        with TestClient(app) as client:
            print("[3/10] Health check...", flush=True)
            # 1. Health check
            r = client.get("/api/health")
            assert r.status_code == 200 and r.json()["status"] == "ok", r.text

            # 2. Invalid upload rejection
            print("[4/10] Testing invalid upload rejection...", flush=True)
            with open(bad_path, "rb") as bf:
                r_bad = client.post(
                    "/api/videos/upload",
                    files={"file": ("not_a_video.txt", bf, "text/plain")},
                )
            assert r_bad.status_code == 400, f"Expected 400 for .txt upload, got {r_bad.status_code}"

            # 3. Valid upload
            print("[5/10] Uploading test video...", flush=True)
            with open(video_path, "rb") as vf:
                r_up = client.post(
                    "/api/videos/upload",
                    files={"file": ("argus_test_sequence.mp4", vf, "video/mp4")},
                )
            assert r_up.status_code == 200, r_up.text
            vid = r_up.json()
            video_id = vid["id"]
            assert vid["width"] == 960 and vid["height"] == 540
            assert vid["total_frames"] >= 50

            # 4. Start processing
            print(f"[6/10] Starting processing for video_id={video_id}...", flush=True)
            r_proc = client.post(
                f"/api/videos/{video_id}/process",
                json={
                    "model_name": "yolov8n.pt",
                    "conf_threshold": 0.35,
                    "reid_threshold": 0.62,
                    "uncertain_threshold": 0.45,
                    "max_lost_frames": 60,
                },
            )
            assert r_proc.status_code == 200, r_proc.text
            session_id = r_proc.json()["session_id"]

            # 5. Poll until completion
            print(f"[7/10] Polling session_id={session_id}...", flush=True)
            deadline = time.time() + 120
            latest_vid = None
            while time.time() < deadline:
                rv = client.get(f"/api/videos/{video_id}")
                assert rv.status_code == 200
                latest_vid = rv.json()
                print(
                    f"  status={latest_vid['status']} progress={latest_vid['progress_pct']}%",
                    flush=True,
                )
                if latest_vid["status"] in ("completed", "failed", "stopped"):
                    break
                time.sleep(1.5)

            assert latest_vid is not None
            assert latest_vid["status"] == "completed", f"Processing failed: {latest_vid}"
            assert latest_vid["has_processed_video"] is True

            # 6. Stream original & processed video
            r_orig = client.get(f"/api/videos/{video_id}/stream/original")
            assert r_orig.status_code == 200 and len(r_orig.content) > 1000
            r_out = client.get(f"/api/videos/{video_id}/stream/processed")
            assert r_out.status_code == 200 and len(r_out.content) > 1000

            # 7. Tracks, trajectory history & Identity Memory
            r_tracks = client.get(f"/api/tracks?video_id={video_id}")
            assert r_tracks.status_code == 200
            tracks = r_tracks.json()["tracks"]
            assert len(tracks) >= 1, f"Expected >= 1 track, got {tracks}"
            first_track = tracks[0]
            assert first_track["track_number"] >= 1
            assert len(first_track["letter_label"]) >= 1
            assert first_track["color_name"] and first_track["color_hex"].startswith("#")

            r_hist = client.get(f"/api/tracks/{first_track['id']}/history")
            assert r_hist.status_code == 200
            hist_data = r_hist.json()
            assert len(hist_data["history"]) >= 1
            assert hist_data["identity_memory"] is not None

            r_mem = client.get(f"/api/identity-memory?video_id={video_id}")
            assert r_mem.status_code == 200
            assert len(r_mem.json()["memories"]) >= 1

            # 8. Dashboard & Analytics
            r_dash = client.get("/api/dashboard")
            assert r_dash.status_code == 200
            dash = r_dash.json()
            assert dash["kpis"]["total_detected_objects"] >= 1
            assert dash["kpis"]["processing_fps"] > 0

            r_ana = client.get(f"/api/analytics?session_id={session_id}")
            assert r_ana.status_code == 200
            ana = r_ana.json()
            assert ana["metrics"]["total_tracks"] >= 1
            assert ana["metrics"]["fps"] > 0

            # 9. Report Generation (CSV & PDF)
            r_csv = client.post(
                "/api/reports/generate",
                json={"video_id": video_id, "session_id": session_id, "report_format": "csv"},
            )
            assert r_csv.status_code == 200, r_csv.text
            csv_id = r_csv.json()["id"]
            r_csv_dl = client.get(f"/api/reports/{csv_id}/download")
            assert r_csv_dl.status_code == 200 and b"ARGUS-X" in r_csv_dl.content

            r_pdf = client.post(
                "/api/reports/generate",
                json={"video_id": video_id, "session_id": session_id, "report_format": "pdf"},
            )
            assert r_pdf.status_code == 200, r_pdf.text
            pdf_id = r_pdf.json()["id"]
            r_pdf_dl = client.get(f"/api/reports/{pdf_id}/download")
            assert r_pdf_dl.status_code == 200 and r_pdf_dl.content.startswith(b"%PDF")

            print(
                f"E2E PASSED | Tracks={len(tracks)} | Re-IDs={ana['metrics']['recovered_tracks']} | "
                f"AvgFPS={ana['metrics']['fps']} | AvgConf={ana['metrics']['avg_confidence']:.2f}"
            )

            # 10. Clean up test artifacts from DB & disk
            client.delete(f"/api/reports/{csv_id}")
            client.delete(f"/api/reports/{pdf_id}")
            client.delete(f"/api/videos/{video_id}")


if __name__ == "__main__":
    run_e2e()
