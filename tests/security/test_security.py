"""Security tests: input validation, limits, headers, rate limiting, and log safety."""

import logging
from datetime import UTC, datetime, timedelta

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from saans.main import create_app
from saans.settings import Settings


def _sample_aq() -> dict[str, object]:
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    times = [(now - timedelta(hours=24 - i)).strftime("%Y-%m-%dT%H:%M") for i in range(48)]
    return {
        "timezone": "Asia/Kolkata",
        "utc_offset_seconds": 19800,
        "hourly": {"time": times, "pm2_5": [110.0 for _ in range(48)]},
    }


def _assert_security_headers(response: httpx.Response | object) -> None:
    headers = response.headers  # type: ignore[attr-defined]
    csp = headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "script-src 'self'" in csp
    assert "style-src 'self'" in csp
    assert "base-uri 'none'" in csp
    assert "frame-ancestors 'self' https://huggingface.co" in csp
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Referrer-Policy"] == "no-referrer"
    assert "geolocation=()" in headers["Permissions-Policy"]
    assert "access-control-allow-origin" not in {k.lower() for k in headers}


def test_security_headers_present_on_success_and_error_routes(client: TestClient) -> None:
    _assert_security_headers(client.get("/healthz"))
    meta_resp = client.get("/api/v1/meta")
    assert meta_resp.headers["Cache-Control"] == "no-store"
    _assert_security_headers(meta_resp)
    root_resp = client.get("/")
    assert root_resp.headers["Cache-Control"] == "no-cache"
    _assert_security_headers(root_resp)

    bad_resp = client.post("/api/v1/plan", json={"lat": 200, "lon": 77})
    assert bad_resp.status_code == 422
    assert bad_resp.headers["Cache-Control"] == "no-store"
    _assert_security_headers(bad_resp)


def test_rejects_unknown_fields_bad_coords_bad_lang_and_bad_geocode(client: TestClient) -> None:
    # Unknown top-level field
    r1 = client.post("/api/v1/plan", json={"lat": 28.6, "lon": 77.2, "injected": "x"})
    assert r1.status_code == 422

    # Unknown nested profile field
    r2 = client.post(
        "/api/v1/plan",
        json={"lat": 28.6, "lon": 77.2, "profile": {"extra_field": True}},
    )
    assert r2.status_code == 422

    # Out-of-range lat/lon
    assert client.post("/api/v1/plan", json={"lat": -91.0, "lon": 77.2}).status_code == 422
    assert client.post("/api/v1/plan", json={"lat": 28.6, "lon": 181.0}).status_code == 422

    # Unsupported lang
    assert (
        client.post("/api/v1/plan", json={"lat": 28.6, "lon": 77.2, "lang": "fr"}).status_code
        == 422
    )

    # Bad geocode query characters and length
    assert client.get("/api/v1/geocode", params={"q": "a"}).status_code == 422
    assert client.get("/api/v1/geocode", params={"q": "<script>"}).status_code == 422

    # Unknown intervention ID on whatif
    assert (
        client.post(
            "/api/v1/whatif",
            json={"lat": 28.6, "lon": 77.2, "changes": ["unknown_hack"]},
        ).status_code
        == 422
    )


def test_rejects_oversize_body_over_10kb(client: TestClient) -> None:
    oversize_payload = '{"lat": 28.6, "lon": 77.2, "place_name": "' + ("a" * 11000) + '"}'
    response = client.post(
        "/api/v1/plan",
        content=oversize_payload,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413
    assert response.json()["title"] == "Request body too large"
    _assert_security_headers(response)


@respx.mock
def test_rate_limit_returns_429_with_retry_after_and_respects_trust_proxy() -> None:
    respx.get("https://geocoding-api.open-meteo.com/v1/search").mock(
        return_value=httpx.Response(200, json={"results": []})
    )
    # Without TRUST_PROXY, X-Forwarded-For cannot spoof distinct IPs
    untrusted_app = create_app(
        Settings(app_env="test", rate_limit_geocode_per_min=2, trust_proxy=False)
    )
    with TestClient(untrusted_app) as tc:
        assert (
            tc.get(
                "/api/v1/geocode", params={"q": "Delhi"}, headers={"X-Forwarded-For": "1.1.1.1"}
            ).status_code
            == 200
        )
        assert (
            tc.get(
                "/api/v1/geocode", params={"q": "Delhi"}, headers={"X-Forwarded-For": "2.2.2.2"}
            ).status_code
            == 200
        )
        blocked = tc.get(
            "/api/v1/geocode", params={"q": "Delhi"}, headers={"X-Forwarded-For": "3.3.3.3"}
        )
        assert blocked.status_code == 429
        assert int(blocked.headers["Retry-After"]) >= 1
        _assert_security_headers(blocked)

    # With TRUST_PROXY=1, distinct X-Forwarded-For IPs get separate buckets
    trusted_app = create_app(
        Settings(app_env="test", rate_limit_geocode_per_min=1, trust_proxy=True)
    )
    with TestClient(trusted_app) as tc:
        assert (
            tc.get(
                "/api/v1/geocode", params={"q": "Delhi"}, headers={"X-Forwarded-For": "10.0.0.1"}
            ).status_code
            == 200
        )
        assert (
            tc.get(
                "/api/v1/geocode", params={"q": "Delhi"}, headers={"X-Forwarded-For": "10.0.0.2"}
            ).status_code
            == 200
        )
        assert (
            tc.get(
                "/api/v1/geocode", params={"q": "Delhi"}, headers={"X-Forwarded-For": "10.0.0.1"}
            ).status_code
            == 429
        )


@respx.mock
def test_access_logs_contain_no_secrets_profiles_or_coordinates(
    caplog: pytest.LogCaptureFixture,
) -> None:
    respx.get("https://air-quality-api.open-meteo.com/v1/air-quality").mock(
        return_value=httpx.Response(200, json=_sample_aq())
    )
    marker = "sk-test-token-do-not-emit-9876"
    settings = Settings(
        app_env="test",
        log_level="INFO",
        llm_providers="groq,none",
        groq_api_key=marker,
        groq_model="",
    )
    with caplog.at_level(logging.INFO), TestClient(create_app(settings)) as tc:
        resp = tc.post(
            "/api/v1/plan",
            json={
                "lat": 28.613945,
                "lon": 77.209012,
                "place_name": "SecretHomeTest",
                "profile": {"conditions": {"asthma_or_lung": True}},
            },
        )
        assert resp.status_code == 200

    all_logs = " ".join(r.getMessage() for r in caplog.records)
    assert marker not in all_logs
    assert "28.613945" not in all_logs
    assert "77.209012" not in all_logs
    assert "asthma_or_lung" not in all_logs
    assert "SecretHomeTest" not in all_logs


def test_outbound_http_only_targets_allowed_hosts() -> None:
    """Verify application source code makes outbound HTTP calls only to allowlisted endpoints."""
    import re
    from pathlib import Path

    allowed_domains = {
        "air-quality-api.open-meteo.com",
        "geocoding-api.open-meteo.com",
        "api.groq.com",
        "generativelanguage.googleapis.com",
    }
    src_dir = Path("src/saans")
    url_pattern = re.compile(r"https://([a-zA-Z0-9.-]+)")
    found_domains: set[str] = set()

    for py_file in src_dir.rglob("*.py"):
        text = py_file.read_text(encoding="utf-8")
        for match in url_pattern.finditer(text):
            domain = match.group(1)
            # Ignore schema/urn links or attribution metadata URLs
            if domain in {
                "saans.invalid",
                "huggingface.co",
                "open-meteo.com",
                "atmosphere.copernicus.eu",
            }:
                continue
            found_domains.add(domain)

    unexpected = found_domains - allowed_domains
    assert not unexpected, f"Unexpected outbound HTTP endpoints found in source: {unexpected}"
