from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["portal"])

_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
_HUB_HTML_PATH = _TEMPLATES_DIR / "hub.html"
_PORTAL_HTML_PATH = _TEMPLATES_DIR / "portal.html"


@router.get("/", response_class=HTMLResponse)
def get_hub() -> HTMLResponse:
    """Serve the backend integration & testing hub page."""
    return HTMLResponse(content=_HUB_HTML_PATH.read_text(encoding="utf-8"))


@router.get("/portal", response_class=HTMLResponse)
def get_portal() -> HTMLResponse:
    """Serve the single-form supplier attestation portal."""
    return HTMLResponse(content=_PORTAL_HTML_PATH.read_text(encoding="utf-8"))
