from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

web_router = APIRouter()

DASHBOARD_FILE = Path(__file__).resolve().parents[2] / "dashboard.html"


@web_router.get("/dashboard", include_in_schema=False)
async def dashboard():
    if not DASHBOARD_FILE.is_file():
        raise HTTPException(status_code=404, detail="Dashboard file not found")

    return FileResponse(
        DASHBOARD_FILE,
        media_type="text/html",
        headers={"Cache-Control": "no-cache"},
    )
