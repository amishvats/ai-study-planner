from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.llm import LLMError

from app.routers import ai, auth, pyq, schedule, sessions, subjects, syllabus, units, users, videos

app = FastAPI(title="AI Study Planner")

# Without this, the browser refuses to let the React app (port 5173) read responses from this API (port 8000).
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(ai.router)
app.include_router(users.router)
app.include_router(subjects.router)
app.include_router(units.router)
app.include_router(schedule.router)
app.include_router(sessions.router)
app.include_router(syllabus.router)
app.include_router(pyq.router)
app.include_router(videos.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.exception_handler(LLMError)
async def llm_error_handler(_: Request, exc: LLMError) -> JSONResponse:
    """AI failures become a normal {"detail": "..."} error the frontend already knows how to show."""
    return JSONResponse(status_code=exc.status, content={"detail": exc.message})
