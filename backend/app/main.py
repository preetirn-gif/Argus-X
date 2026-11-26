"""FastAPI application entrypoint for ARGUS-X."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db
from app.routers import analytics, dashboard, reports, tracks, videos


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="ARGUS-X | Advanced Multi-Object Tracking & Identity Recovery API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router)
app.include_router(videos.router)
app.include_router(tracks.router)
app.include_router(analytics.router)
app.include_router(reports.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": "ARGUS-X"}
