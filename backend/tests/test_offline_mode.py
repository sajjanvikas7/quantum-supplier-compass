from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def test_offline_assets_exist() -> None:
    """Ensure all cached datasets required for offline demo exist on disk."""
    required_files = [
        Path("data/person_b/observed_network.json"),
        Path("data/person_b/benchmark_results.json"),
        Path("data/person_b/calibration_results.json"),
        Path("data/person_b/coverage_analysis.json"),
        Path("data/person_b/cached_tls_scans.json"),
        Path("app/templates/portal.html"),
    ]
    for path in required_files:
        assert path.exists(), f"Missing offline asset: {path}"


def test_portal_has_no_external_cdn_links() -> None:
    """Ensure portal.html has zero external http(s) script/link dependencies."""
    html = Path("app/templates/portal.html").read_text(encoding="utf-8")
    assert "http://" not in html
    assert "https://" not in html


def test_all_core_endpoints_work_offline() -> None:
    """Smoke test every endpoint offline."""
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/network").status_code == 200
        assert client.get("/partners/P-001/assessment").status_code == 200
        assert client.get("/partners/P-001/downstream").status_code == 200
        assert client.get("/ask-next?k=5").status_code == 200
        assert client.get("/benchmark").status_code == 200
        assert client.get("/sensitivity?n=10").status_code == 200
        assert client.get("/assumptions").status_code == 200
        assert client.get("/portal").status_code == 200
