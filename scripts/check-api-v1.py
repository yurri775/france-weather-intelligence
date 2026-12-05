"""Check the S4.1 HTTP contract against a running API."""

import argparse
import json
from datetime import UTC, datetime
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen


def check_contract(get):
    paths = get("/openapi.json")["paths"]
    expected = {
        "/health", "/ready",
        "/api/v1/cities", "/api/v1/cities/{city_id}",
        "/api/v1/weather/current", "/api/v1/weather/current/{city_id}",
        "/api/v1/weather/history/{city_id}", "/api/v1/weather/forecast/{city_id}",
        "/api/v1/air-quality", "/api/v1/air-quality/{city_id}",
        "/api/v1/analytics/regional",
        "/v1/weather/current", "/v1/weather/current/{city_id}",
        "/v1/weather/history/{city_id}", "/v1/weather/forecast/{city_id}",
        "/v1/weather/air-quality/{city_id}",
    }
    assert expected <= paths.keys()
    for path in ("/api/v1/cities", "/api/v1/weather/current", "/api/v1/air-quality"):
        parameters = {param["name"] for param in paths[path]["get"]["parameters"]}
        assert {"q", "region", "limit", "offset"} <= parameters

    assert get("/health") == {"status": "ok"}
    assert get("/ready") == {"status": "ready"}
    assert len(get("/api/v1/analytics/regional?day=2026-11-25")) == 13

    cities = get("/api/v1/cities?limit=100")
    assert cities["total"] == len(cities["items"]) >= 20
    ids = [row["location_id"] for row in cities["items"]]
    assert ids == sorted(set(ids))
    paris = get("/api/v1/cities/paris")
    assert paris["timezone"] == "Europe/Paris"
    assert 48 < paris["latitude"] < 49 and 2 < paris["longitude"] < 3

    for path in ("/api/v1/cities", "/api/v1/weather/current", "/api/v1/air-quality"):
        first = get(f"{path}?limit=3")
        second = get(f"{path}?limit=3&offset=3")
        beyond = get(f"{path}?limit=3&offset=10000")
        assert first["total"] == second["total"] == beyond["total"] == cities["total"]
        assert first["offset"] == 0 and second["offset"] == 3 and first["limit"] == 3
        assert [row["location_id"] for row in first["items"] + second["items"]] == ids[:6]
        assert beyond["items"] == []
        query = urlencode({"region": "ÎLE-DE-FRANCE", "q": "pAR"})
        filtered = get(f"{path}?{query}")
        assert [row["location_id"] for row in filtered["items"]] == ["paris"]
        assert filtered["total"] == 1
        assert get(f"{path}?q=%25")["total"] == 0
        for invalid in ("limit=0", "limit=101", "offset=-1", "offset=10001", "q=++", "other=x"):
            get(f"{path}?{invalid}", 422)

    compare = (
        ("/api/v1/weather/current/paris", "/v1/weather/current/paris",
         {"units"}, "valid_at"),
        ("/api/v1/weather/forecast/paris", "/v1/weather/forecast/paris",
         {"hourly_units", "daily_units", "status"}, "retrieved_at"),
        ("/api/v1/weather/history/paris", "/v1/weather/history/paris",
         {"source", "model", "coverage", "units"}, None),
        ("/api/v1/air-quality/paris", "/v1/weather/air-quality/paris",
         {"units", "status"}, "current"),
    )
    for new_path, old_path, extras, stamp in compare:
        get(new_path.replace("/paris", "/unknown-city") + (
            "?start=2026-10-27&end=2026-10-27" if stamp is None else ""
        ), 404)
        get(new_path.replace("/paris", "/INVALID") + (
            "?start=2026-10-27&end=2026-10-27" if stamp is None else ""
        ), 422)
        suffix = "?start=2026-10-27&end=2026-10-27" if stamp is None else ""
        new = get(new_path + suffix)
        old = get(old_path + suffix)
        assert set(new) == set(old) | extras
        if stamp is None or new[stamp] == old[stamp]:
            assert {key: value for key, value in new.items() if key not in extras} == old

    current = get("/api/v1/weather/current/paris")
    assert current["units"]["temperature_2m"] == "°C" and current["valid_at"]
    forecast = get("/api/v1/weather/forecast/paris")
    assert len(forecast["hourly"]) == 168 and len(forecast["daily"]) == 7
    assert forecast["daily_units"]["sunrise"] == "ISO 8601 UTC"
    history = "/api/v1/weather/history/paris"
    observed = get(f"{history}?start=2026-10-27&end=2026-10-27")
    assert observed["available_hours"] == observed["expected_hours"] == 24
    assert observed["coverage"] == "complete" and observed["model"] == "era5"
    absent = get(f"{history}?start=2000-01-01&end=2000-01-01")
    assert absent["coverage"] == "unavailable" and not absent["hourly"]
    today = datetime.now(UTC).date()
    for invalid in (
        "start=2026-10-27", "start=bad&end=2026-10-27",
        "start=2026-10-27&end=2026-10-26", "start=2026-10-01&end=2026-11-01",
        f"start={today}&end={today}",
    ):
        get(f"{history}?{invalid}", 422)
    air = get("/api/v1/air-quality?q=paris")
    assert air["domain"] == "cams_europe" and air["units"]["pm2_5"] == "μg/m³"
    assert air["items"][0]["current"]["european_aqi_category"]
    air_detail = get("/api/v1/air-quality/paris")
    assert len(air_detail["hourly"]) == 72 and air_detail["attribution"]["CAMS Europe"]
    get("/api/v1/cities/unknown-city", 404)
    get("/api/v1/cities/INVALID", 422)
    print(f"OpenAPI, compatibility, filters and pagination verified for {cities['total']} cities.")


def check_empty_warehouse(get):
    assert get("/health") == {"status": "ok"}
    assert get("/ready", 503) == {"detail": "Warehouse unavailable"}
    city = get("/api/v1/cities/test-city")
    assert city["location_id"] == "test-city"
    get("/api/v1/cities/inactive-city", 404)
    current = get("/api/v1/weather/current/test-city")
    assert current["status"] == "unavailable" and current["readings"] is None
    air = get("/api/v1/air-quality/test-city")
    assert air["status"] == "unavailable" and air["current"] is None and air["hourly"] == []
    air_list = get("/api/v1/air-quality")
    assert air_list["total"] == 1 and air_list["items"][0]["current"] is None
    assert get("/api/v1/weather/forecast/test-city", 404) == {"detail": "Forecast not yet available"}
    print("Missing measurements, inactive cities and readiness before dbt are handled.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8001")
    parser.add_argument("--scenario", choices=["live", "empty", "offline"], default="live")
    args = parser.parse_args()

    def get(path: str, expected: int = 200):
        try:
            with urlopen(args.url.rstrip("/") + path, timeout=10) as response:
                assert response.status == expected, path
                return json.load(response)
        except HTTPError as exc:
            assert exc.code == expected, f"{path}: expected {expected}, got {exc.code}: {exc.read().decode(errors='replace')}"
            return json.load(exc)

    if args.scenario == "empty":
        check_empty_warehouse(get)
    elif args.scenario == "offline":
        for path in ("/health", "/ready", "/api/v1/cities", "/v1/weather/current"):
            assert get(path, 503) == {"detail": "Warehouse unavailable"}
        print("Database failures return HTTP 503 on new and legacy routes.")
    else:
        check_contract(get)


if __name__ == "__main__":
    main()
