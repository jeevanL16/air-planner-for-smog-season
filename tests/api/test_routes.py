"""API route integration tests using TestClient and respx-mocked Open-Meteo."""

from datetime import UTC, datetime, timedelta

import httpx
import respx
from fastapi.testclient import TestClient

from saans.adapters.open_meteo import OpenMeteoAirQualityClient
from saans.main import create_app
from saans.settings import Settings


def _mock_aq_payload(pm25_value: float | None = 135.0) -> dict[str, object]:
    now_hour = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    start = now_hour - timedelta(hours=24)
    times = [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(48)]
    return {
        "timezone": "Asia/Kolkata",
        "utc_offset_seconds": 19800,
        "hourly": {
            "time": times,
            "pm2_5": [
                pm25_value if pm25_value is None else (50.0 if (i % 24) in {14, 15} else pm25_value)
                for i in range(48)
            ],
            "pm10": [220.0 if pm25_value is not None else None for _ in range(48)],
            "nitrogen_dioxide": [42.0 for _ in range(48)],
            "ozone": [38.0 for _ in range(48)],
            "sulphur_dioxide": [11.0 for _ in range(48)],
            "carbon_monoxide": [1100.0 for _ in range(48)],
        },
    }


def test_meta_returns_versions_attribution_and_basic_mode(client: TestClient) -> None:
    response = client.get("/api/v1/meta")
    assert response.status_code == 200
    data = response.json()
    assert data["llm_mode"] == "basic"
    assert data["assumptions_version"] == "0.1.0"
    names = " ".join(item["name"] for item in data["attribution"])
    assert "CAMS" in names
    assert "Open-Meteo" in names


@respx.mock
def test_geocode_plan_and_whatif_happy_paths_with_no_llm() -> None:
    respx.get("https://geocoding-api.open-meteo.com/v1/search").mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": 1273294,
                        "name": "Delhi",
                        "admin1": "Delhi",
                        "country": "India",
                        "latitude": 28.65,
                        "longitude": 77.23,
                    }
                ]
            },
        )
    )
    respx.get("https://air-quality-api.open-meteo.com/v1/air-quality").mock(
        return_value=httpx.Response(200, json=_mock_aq_payload(135.0))
    )

    settings = Settings(app_env="test", llm_providers="none")
    with TestClient(create_app(settings)) as test_client:
        geo = test_client.get("/api/v1/geocode", params={"q": "Delhi"})
        assert geo.status_code == 200
        assert geo.json()["candidates"][0]["name"] == "Delhi"

        plan_en = test_client.post(
            "/api/v1/plan",
            json={
                "lat": 28.65,
                "lon": 77.23,
                "place_name": "Delhi",
                "lang": "en",
                "profile": {
                    "household": {"child_under_5": 1, "adult": 2},
                    "home": {"ventilation": "open", "purifier": "none"},
                    "mobility": {"commute_mode": "car", "commute_minutes": 40},
                },
            },
        )
        assert plan_en.status_code == 200
        body = plan_en.json()
        assert body["narration_mode"] == "basic"
        assert body["stale"] is False
        assert body["aqi"] is not None and body["aqi"] >= 201
        assert body["grap"] is not None
        assert "typically invoked" in body["grap"]["message"]
        assert len(body["hourly_ribbon"]) == 24
        assert len(body["actions"]) == 6
        assert len(body["community"]) >= 1
        assert body["health_note"] is not None

        plan_hi = test_client.post(
            "/api/v1/plan",
            json={"lat": 19.07, "lon": 72.88, "place_name": "Mumbai", "lang": "hi"},
        )
        assert plan_hi.status_code == 200
        assert plan_hi.json()["grap"] is None
        assert plan_hi.json()["narration_mode"] == "basic"

        whatif = test_client.post(
            "/api/v1/whatif",
            json={
                "lat": 28.65,
                "lon": 77.23,
                "profile": {"mobility": {"commute_mode": "car", "commute_minutes": 40}},
                "changes": ["wear_n95_outdoors", "swap_to_metro"],
            },
        )
        assert whatif.status_code == 200
        impact = whatif.json()["impact"]
        assert impact["delta_ugm3"] > 0
        assert impact["co2e_kg_per_day_delta"] > 0


@respx.mock
def test_plan_returns_503_problem_json_when_upstream_down_and_cold_cache() -> None:
    respx.get("https://air-quality-api.open-meteo.com/v1/air-quality").mock(
        return_value=httpx.Response(503)
    )
    settings = Settings(app_env="test", llm_providers="none")
    with TestClient(create_app(settings)) as test_client:
        response = test_client.post("/api/v1/plan", json={"lat": 28.65, "lon": 77.23})

    assert response.status_code == 503
    assert response.headers["content-type"].startswith("application/problem+json")
    err = response.json()
    assert err["title"] == "Air-quality data temporarily unavailable"
    assert err["request_id"]
    assert "Traceback" not in response.text


@respx.mock
async def test_plan_serves_stale_flag_on_expired_cache_and_upstream_failure() -> None:
    respx.get("https://air-quality-api.open-meteo.com/v1/air-quality").mock(
        side_effect=[
            httpx.Response(200, json=_mock_aq_payload(120.0)),
            httpx.Response(500),
            httpx.Response(500),
            httpx.Response(500),
        ]
    )
    async with httpx.AsyncClient() as http:
        aq = OpenMeteoAirQualityClient(http, ttl_seconds=0.0, retry_base_delay=0.0)
        settings = Settings(app_env="test", llm_providers="none")
        app = create_app(settings=settings, air_quality_source=aq)
        with TestClient(app) as test_client:
            first = test_client.post("/api/v1/plan", json={"lat": 28.65, "lon": 77.23})
            second = test_client.post("/api/v1/plan", json={"lat": 28.65, "lon": 77.23})

    assert first.status_code == 200 and first.json()["stale"] is False
    assert second.status_code == 200 and second.json()["stale"] is True


@respx.mock
def test_plan_handles_missing_pm_data_gracefully() -> None:
    respx.get("https://air-quality-api.open-meteo.com/v1/air-quality").mock(
        return_value=httpx.Response(200, json=_mock_aq_payload(None))
    )
    with TestClient(create_app(Settings(app_env="test", llm_providers="none"))) as test_client:
        response = test_client.post("/api/v1/plan", json={"lat": 28.65, "lon": 77.23})
    assert response.status_code == 200
    assert response.json()["aqi"] is None
    assert "incomplete" in response.json()["summary"]


@respx.mock
def test_plan_works_with_configured_llm_provider_key() -> None:
    respx.get("https://air-quality-api.open-meteo.com/v1/air-quality").mock(
        return_value=httpx.Response(200, json=_mock_aq_payload(135.0))
    )

    def _llm_reply(request: httpx.Request) -> httpx.Response:
        import json

        payload = json.loads(json.loads(request.content.decode("utf-8"))["messages"][1]["content"])
        aqi = payload["aqi"]
        actions = [
            {
                "id": act["id"],
                "title": f"Step {act['id']}",
                "body": "Follow this step to cut smoke exposure today.",
            }
            for act in payload["actions"]
        ]
        reply = json.dumps({"summary": f"Estimated AQI is {aqi} today.", "actions": actions})
        return httpx.Response(200, json={"choices": [{"message": {"content": reply}}]})

    respx.post("https://api.groq.com/openai/v1/chat/completions").mock(side_effect=_llm_reply)

    settings = Settings(
        app_env="test",
        llm_providers="groq,none",
        groq_api_key="gsk-test-fixture-value",
        groq_model="llama-test",
    )
    with TestClient(create_app(settings)) as test_client:
        meta = test_client.get("/api/v1/meta")
        assert meta.status_code == 200 and meta.json()["llm_mode"] == "llm"
        resp = test_client.post("/api/v1/plan", json={"lat": 28.65, "lon": 77.23, "lang": "en"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["narration_mode"] == "llm"
        assert str(data["aqi"]) in data["summary"]


@respx.mock
def test_headline_category_matches_displayed_aqi_when_pm10_drives_aqi() -> None:
    payload = _mock_aq_payload(25.0)  # PM2.5 is Good
    hourly = payload["hourly"]
    assert isinstance(hourly, dict)
    hourly["pm10"] = [380.0 for _ in range(48)]  # PM10 is Very Poor
    respx.get("https://air-quality-api.open-meteo.com/v1/air-quality").mock(
        return_value=httpx.Response(200, json=payload)
    )
    settings = Settings(app_env="test", llm_providers="none")
    with TestClient(create_app(settings)) as test_client:
        resp = test_client.post("/api/v1/plan", json={"lat": 28.65, "lon": 77.23, "lang": "en"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["dominant_pollutant"] == "pm10"
    assert data["category"] == "very_poor"
    assert "Very Poor" in data["headline"]
    assert all(entry["category"] == "very_poor" for entry in data["hourly_ribbon"])
