"""Books Tracker v1.1 backend (CR-001) entry point.

FR/NFR trace: see docs/Books_Tracker_PRD_v1.0.md and api/API_Spec_v1.0.md.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import init_db
from .errors import register_error_handlers
from .routers import auth, books, shelves, goals, stats, health, dev, loans


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Books Tracker API",
    version="1.1.0",
    description="Single-user reading tracker: books, status/progress, ratings, shelves/tags, yearly goal, stats.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_error_handlers(app)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(books.router)
app.include_router(shelves.router)
app.include_router(loans.router)
app.include_router(goals.router)
app.include_router(stats.router)
app.include_router(dev.router)
