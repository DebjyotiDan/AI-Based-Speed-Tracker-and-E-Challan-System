
import os
import uuid
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from fastapi import (
    FastAPI, File, UploadFile, BackgroundTasks,
    Depends, HTTPException, Query, WebSocket, WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from config import UPLOAD_DIR, SNAPSHOTS_DIR, ALLOWED_ORIGINS, SPEED_LIMIT_KMH
from database import create_tables, get_db, Challan, ProcessingJob
from schemas import ChallanOut, ChallanListOut, JobOut, AnalyticsOut
from detection import process_video, camera_frame_generator

# ── bootstrap ────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(name)s  %(message)s")
logger = logging.getLogger(__name__)

os.makedirs(UPLOAD_DIR,    exist_ok=True)
os.makedirs(SNAPSHOTS_DIR, exist_ok=True)
create_tables()

app = FastAPI(
    title="AI Smart E-Challan System",
    description="Automated traffic violation detection using YOLOv8 + ByteTrack",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── static files ──────────────────────────────────────────────────────────────
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/app", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

app.mount("/snapshots", StaticFiles(directory=SNAPSHOTS_DIR), name="snapshots")


# ── WebSocket manager ─────────────────────────────────────────────────────────
class WSManager:
    def __init__(self):
        self._sockets: List[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self._sockets.append(ws)

    def disconnect(self, ws: WebSocket):
        self._sockets.remove(ws)

    async def broadcast(self, data: dict):
        dead = []
        for ws in self._sockets:
            try:
                await ws.send_json(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._sockets.remove(ws)


ws_manager = WSManager()


# ── background job runner ─────────────────────────────────────────────────────

def _run_video_job(job_id: str, video_path: str, filename: str):
    """Executed in a background thread by FastAPI BackgroundTasks."""
    db = next(get_db())
    try:
        job = db.query(ProcessingJob).filter_by(job_id=job_id).first()
        if not job:
            return
        job.status = "processing"
        db.commit()

        # ── progress callback ──────────────────────────────────────────
        def on_progress(jid, processed, total, n_veh, n_ch):
            try:
                j = db.query(ProcessingJob).filter_by(job_id=jid).first()
                if j:
                    j.processed_frames  = processed
                    j.total_frames      = total
                    j.vehicles_detected = n_veh
                    j.challans_issued   = n_ch
                    j.progress          = round(processed / max(total, 1) * 100, 1)
                    db.commit()
            except Exception as exc:
                logger.warning("Progress update error: %s", exc)

        # ── challan callback ───────────────────────────────────────────
        def on_challan(challan_dict: dict):
            try:
                row = Challan(**challan_dict)
                db.add(row)
                db.commit()
            except Exception as exc:
                db.rollback()
                logger.error("DB challan insert error: %s", exc)

        result = process_video(
            video_path=video_path,
            job_id=job_id,
            on_progress=on_progress,
            on_challan=on_challan,
        )

        job.status           = "completed"
        job.progress         = 100.0
        job.total_frames     = result["total_frames"]
        job.processed_frames = result["processed_frames"]
        job.vehicles_detected = result["vehicles_detected"]
        job.challans_issued  = result["challans_issued"]
        job.completed_at     = datetime.utcnow()
        db.commit()

    except Exception as exc:
        logger.exception("Job %s failed", job_id)
        try:
            job = db.query(ProcessingJob).filter_by(job_id=job_id).first()
            if job:
                job.status        = "failed"
                job.error_message = str(exc)
                db.commit()
        except Exception:
            pass
    finally:
        db.close()
        # Clean up uploaded file
        if os.path.exists(video_path):
            os.remove(video_path)


# ── routes ────────────────────────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
def root():
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/app/index.html")


@app.get("/app", include_in_schema=False)
def app_root():
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/app/index.html")


# ---------- video upload -------------------------------------------------

@app.post("/api/upload", response_model=JobOut, summary="Upload a video for processing")
async def upload_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(400, "No file provided")

    ext = os.path.splitext(file.filename)[-1].lower()
    if ext not in {".mp4", ".avi", ".mov", ".mkv", ".webm"}:
        raise HTTPException(400, f"Unsupported file type: {ext}")

    job_id    = uuid.uuid4().hex
    save_name = f"{job_id}{ext}"
    save_path = os.path.join(UPLOAD_DIR, save_name)

    # Stream file to disk
    with open(save_path, "wb") as f:
        while chunk := await file.read(1 << 20):  # 1 MB chunks
            f.write(chunk)

    # Create DB job record
    job = ProcessingJob(
        job_id   = job_id,
        filename = file.filename,
        status   = "queued",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    background_tasks.add_task(_run_video_job, job_id, save_path, file.filename)
    return JobOut.model_validate(job)


# ---------- job status ---------------------------------------------------

@app.get("/api/jobs/{job_id}", response_model=JobOut, summary="Get video processing job status")
def get_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ProcessingJob).filter_by(job_id=job_id).first()
    if not job:
        raise HTTPException(404, "Job not found")
    return JobOut.model_validate(job)


@app.get("/api/jobs", response_model=List[JobOut], summary="List all processing jobs")
def list_jobs(db: Session = Depends(get_db)):
    jobs = db.query(ProcessingJob).order_by(desc(ProcessingJob.created_at)).limit(50).all()
    return [JobOut.model_validate(j) for j in jobs]


# ---------- challans -----------------------------------------------------

@app.get("/api/challans", response_model=ChallanListOut, summary="List challans (paginated)")
def list_challans(
    page:    int = Query(1,  ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status:  Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(Challan)
    if status:
        q = q.filter(Challan.status == status)
    total    = q.count()
    challans = (
        q.order_by(desc(Challan.timestamp))
         .offset((page - 1) * per_page)
         .limit(per_page)
         .all()
    )
    return ChallanListOut(
        total=total, page=page, per_page=per_page,
        challans=[ChallanOut.model_validate(c) for c in challans],
    )


@app.get("/api/challans/{challan_id}", response_model=ChallanOut, summary="Get a single challan")
def get_challan(challan_id: str, db: Session = Depends(get_db)):
    c = db.query(Challan).filter_by(challan_id=challan_id).first()
    if not c:
        raise HTTPException(404, "Challan not found")
    return ChallanOut.model_validate(c)


@app.patch("/api/challans/{challan_id}/status", response_model=ChallanOut)
def update_challan_status(
    challan_id: str,
    status: str = Query(..., regex="^(issued|paid|pending)$"),
    db: Session = Depends(get_db),
):
    c = db.query(Challan).filter_by(challan_id=challan_id).first()
    if not c:
        raise HTTPException(404, "Challan not found")
    c.status = status
    db.commit()
    db.refresh(c)
    return ChallanOut.model_validate(c)


# ---------- analytics ----------------------------------------------------

@app.get("/api/analytics", response_model=AnalyticsOut, summary="Aggregate statistics")
def get_analytics(db: Session = Depends(get_db)):
    total     = db.query(func.count(Challan.id)).scalar() or 0
    total_fine = db.query(func.sum(Challan.fine_amount)).scalar() or 0.0
    avg_speed = db.query(func.avg(Challan.detected_speed)).scalar() or 0.0
    max_speed = db.query(func.max(Challan.detected_speed)).scalar() or 0.0

    # Speed distribution buckets
    speed_dist = {"<60": 0, "60-80": 0, "80-100": 0, "100+": 0}
    for (spd,) in db.query(Challan.detected_speed).all():
        if spd < 60:
            speed_dist["<60"] += 1
        elif spd < 80:
            speed_dist["60-80"] += 1
        elif spd < 100:
            speed_dist["80-100"] += 1
        else:
            speed_dist["100+"] += 1

    # Vehicle type breakdown
    vtype_rows = (
        db.query(Challan.vehicle_type, func.count(Challan.id))
          .group_by(Challan.vehicle_type)
          .all()
    )
    vtype_breakdown = {r[0]: r[1] for r in vtype_rows}

    # Hourly violations (hour 0-23)
    hourly: dict = {str(h): 0 for h in range(24)}
    for (ts,) in db.query(Challan.timestamp).all():
        if ts:
            hourly[str(ts.hour)] = hourly.get(str(ts.hour), 0) + 1

    recent = (
        db.query(Challan).order_by(desc(Challan.timestamp)).limit(10).all()
    )

    return AnalyticsOut(
        total_challans        = total,
        total_fine_collected  = round(total_fine, 2),
        avg_speed             = round(avg_speed, 2),
        max_speed             = round(max_speed, 2),
        speed_distribution    = speed_dist,
        vehicle_type_breakdown= vtype_breakdown,
        hourly_violations     = hourly,
        recent_challans       = [ChallanOut.model_validate(c) for c in recent],
    )


# ---------- live camera --------------------------------------------------

@app.get("/api/camera/stream", summary="MJPEG stream from camera/webcam")
def camera_stream(source: int = Query(0, description="Camera index (0 = default webcam)")):
    return StreamingResponse(
        camera_frame_generator(source),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


# ---------- snapshot file ------------------------------------------------

@app.get("/api/snapshot/{filename}", summary="Serve a challan snapshot image")
def serve_snapshot(filename: str):
    path = os.path.join(SNAPSHOTS_DIR, filename)
    if not os.path.exists(path):
        raise HTTPException(404, "Snapshot not found")
    return FileResponse(path, media_type="image/jpeg")


# ---------- WebSocket live feed ------------------------------------------

@app.websocket("/ws/events")
async def ws_events(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            # Keep-alive: echo pings from client
            data = await websocket.receive_text()
            await websocket.send_text(f"pong:{data}")
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)


# ── entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
