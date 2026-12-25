"""Check the S4.1 HTTP contract against a running API."""

import argparse
import json
import subprocess
from datetime import UTC, datetime
from math import isclose
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen


def check_contract(get):
    paths = get("/openapi.json")["paths"]
    expected = {
        "/health", "/ready", "/version",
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
    assert get("/version")["service"] == "api" and get("/version")["version"]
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
    assert get("/version")["version"]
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


def sql_json(statement: str):
    result = subprocess.run(
        ["docker", "compose", "exec", "-T", "postgres", "psql", "-XAt",
         "-v", "ON_ERROR_STOP=1", "-U", "weather_admin", "-d", "weather", "-c", statement],
        capture_output=True, check=True, text=True,
    )
    return json.loads(result.stdout)


def check_metrics(actual: dict, expected: dict):
    assert actual.keys() == expected.keys()
    for key, value in expected.items():
        if isinstance(value, float):
            assert isclose(actual[key], value, rel_tol=1e-12, abs_tol=1e-12), key
        else:
            assert actual[key] == value, key


def check_analytics(get):
    paths = get("/openapi.json")["paths"]
    expected = {
        "/api/v1/weather/compare", "/api/v1/analytics/national",
        "/api/v1/analytics/regional", "/api/v1/analytics/extremes", "/api/v1/analytics/availability",
        "/api/v1/pipeline/status", "/api/v1/data/freshness",
    }
    assert all("get" in paths[path] for path in expected)
    comparison = "/api/v1/weather/compare?city_id=marseille&city_id=lille"
    national = "/api/v1/analytics/national"
    regional = "/api/v1/analytics/regional"
    extremes = "/api/v1/analytics/extremes"
    day = "2026-11-25"

    selected = get(f"{comparison}&day={day}")
    assert selected["start"] == selected["end"] == day
    assert [city["location_id"] for city in selected["cities"]] == ["marseille", "lille"]
    days = sql_json("""
        SELECT jsonb_object_agg(location_id, to_jsonb(d) - ARRAY['location_id', 'city', 'region'])
        FROM analytics.mart_city_comparison d
        WHERE local_date = DATE '2026-11-25' AND location_id IN ('marseille', 'lille')
    """)
    for city in selected["cities"]:
        assert len(city["daily"]) == 1
        check_metrics(city["daily"][0], days[city["location_id"]])
    current_only = get(comparison)
    assert current_only["start"] is None and current_only["end"] is None
    assert all(city["current"]["source"] and city["daily"] == [] for city in current_only["cities"])
    assert all(city["daily"] == [] for city in get(f"{comparison}&day=2000-01-01")["cities"])
    get("/api/v1/weather/compare?city_id=lille", 422)
    get(f"{comparison}&city_id=lille", 422)
    get("/api/v1/weather/compare?city_id=lille&city_id=INVALID", 422)
    get("/api/v1/weather/compare?city_id=lille&city_id=unknown-city", 404)

    aggregate = sql_json("""
        SELECT jsonb_build_object(
            'cities', count(*), 'low', min(min_temperature_c), 'mean', avg(mean_temperature_c),
            'high', max(max_temperature_c)
        )
        FROM analytics.mart_daily_weather
        WHERE local_date = DATE '2026-11-25' AND complete_day AND temperature_hours = hours_available
    """)
    rows = get(f"{national}?day={day}")
    assert len(rows) == 1
    total = rows[0]
    assert total["local_date"] == day and total["cities_available"] == aggregate["cities"] == 20
    assert total["min_temperature_c"] == aggregate["low"] and total["max_temperature_c"] == aggregate["high"]
    assert isclose(total["mean_temperature_c"], aggregate["mean"], rel_tol=1e-12)

    regions = get(f"{regional}?day={day}")
    assert len(regions) == 13 and sum(row["cities_available"] for row in regions) == total["cities_available"]
    assert isclose(
        sum(row["mean_temperature_c"] * row["cities_available"] for row in regions) / total["cities_available"],
        total["mean_temperature_c"], rel_tol=1e-12,
    )
    region = next(row for row in regions if row["region"] == "Hauts-de-France")
    filtered = get(f"{regional}?day={day}&region=HAUTS-de-FRANCE")
    assert len(filtered) == 1
    check_metrics(filtered[0], region)
    assert get(f"{regional}?day={day}&region=unknown") == []
    assert [row["local_date"] for row in get(f"{national}?start={day}&end=2026-11-26")] == [day, "2026-11-26"]
    assert get(f"{national}?day=2000-01-01") == []

    expected_extremes = sql_json("""
        SELECT jsonb_agg(e ORDER BY e.extreme, e.location_id)
        FROM analytics.mart_weather_extremes e
        WHERE local_date = DATE '2026-11-25' AND scope = 'national'
    """)
    observed_extremes = get(f"{extremes}?day={day}")
    assert observed_extremes == expected_extremes
    regional_extremes = get(f"{extremes}?day={day}&region=Hauts-de-France&extreme=hottest")
    assert regional_extremes and all(
        item["scope"] == "regional" and item["region"] == "Hauts-de-France" and item["extreme"] == "hottest"
        for item in regional_extremes
    )
    for path in (national, regional, extremes):
        for invalid in ("", "?start=2026-11-25", "?start=2026-11-26&end=2026-11-25",
                        "?start=2026-10-25&end=2026-11-25", f"?day={day}&end={day}"):
            get(path + invalid, 422)
    get(f"{extremes}?day={day}&scope=national&region=Hauts-de-France", 422)

    runs = get("/api/v1/pipeline/status")
    assert len(runs["pipelines"]) == 4 and runs["status"] in {"ok", "degraded"}
    freshness = get("/api/v1/data/freshness?city_id=lille")
    assert freshness["total"] == 4 and sum(freshness["counts"].values()) == 4
    first = get("/api/v1/data/freshness?city_id=lille&limit=1")
    assert first["total"] == 4 and first["items"][0]["dataset"] == freshness["items"][0]["dataset"]
    assert first["counts"] == freshness["counts"]
    assert get("/api/v1/data/freshness?city_id=lille&offset=5")["items"] == []
    get("/api/v1/data/freshness?city_id=unknown-city", 404)
    get("/api/v1/data/freshness?dataset=unknown", 422)
    print("S4.2 verified against dbt marts: 20 cities, 13 regions, comparison, extremes, pipeline and freshness.")


def check_degraded_warehouse(get):
    assert get("/ready") == {"status": "ready"}
    runs = get("/api/v1/pipeline/status")
    assert runs["status"] == "degraded"
    current_run = next(run for run in runs["pipelines"] if run["pipeline_name"] == "weather_current_ingestion")
    assert current_run["status"] == "partial" and current_run["error_count"] == 1
    assert current_run["finished_at"] and current_run["last_success_at"]
    forecast_run = next(run for run in runs["pipelines"] if run["pipeline_name"] == "weather_forecast_ingestion")
    assert forecast_run["status"] == "interrupted" and forecast_run["duration_seconds"] is None
    assert sum(run["status"] == "not_run" for run in runs["pipelines"]) == 2

    readings = get("/api/v1/data/freshness?dataset=weather_current")
    assert readings["total"] == 4 and readings["counts"] == {"fresh": 1, "stale": 1, "future": 1, "missing": 1}
    states = {row["location_id"]: row["status"] for row in readings["items"]}
    assert states == {"test-city": "missing", "stale-city": "stale", "fresh-city": "fresh", "future-city": "future"}
    current = get("/api/v1/weather/current/future-city")
    assert current["status"] == "fresh" and current["readings"]["temperature_2m"] == 7
    compared = get("/api/v1/weather/compare?city_id=future-city&city_id=stale-city")
    assert compared["cities"][0]["current"]["temperature_c"] == 7
    assert get("/api/v1/analytics/availability") == {"latest_day": "2026-11-25"}

    expected_air = {"test-city": "unavailable", "fresh-city": "fresh", "stale-city": "stale", "future-city": "unavailable"}
    air = get("/api/v1/air-quality")
    assert {row["location_id"]: row["status"] for row in air["items"]} == expected_air
    for city, status in expected_air.items():
        details = get(f"/api/v1/air-quality/{city}")
        assert details["status"] == status
    assert get("/api/v1/air-quality/test-city")["current"] is None
    assert get("/api/v1/air-quality/fresh-city")["current"]["readings"]["european_aqi"] == 0
    air_ops = get("/api/v1/data/freshness?dataset=air_quality")
    assert {row["location_id"]: row["status"] for row in air_ops["items"]} == {
        city: "missing" if state == "unavailable" else state for city, state in expected_air.items()
    }

    stale = get("/api/v1/data/freshness?dataset=weather_current&status=stale&limit=1")
    assert stale["total"] == 1 and stale["items"][0]["location_id"] == "stale-city"
    comparison = get("/api/v1/weather/compare?city_id=test-city&city_id=stale-city&day=2026-11-25")
    assert comparison["cities"][0]["current"] is None and comparison["cities"][1]["current"]["status"] == "stale"
    assert all(city["daily"][0]["complete_day"] for city in comparison["cities"])
    extremes = get("/api/v1/analytics/extremes?day=2026-11-25&extreme=hottest")
    assert [row["location_id"] for row in extremes] == ["stale-city", "test-city"]
    national = get("/api/v1/analytics/national?day=2026-11-25")
    assert national[0]["cities_available"] == 2 and national[0]["mean_temperature_c"] == 8
    print("API fixtures verified: orphaned/partial pipelines, archive availability, current weather fallback, air freshness and ties.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8001")
    parser.add_argument(
        "--scenario", choices=["live", "empty", "offline", "analytics", "degraded"], default="live",
    )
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
    elif args.scenario == "analytics":
        check_analytics(get)
    elif args.scenario == "degraded":
        check_degraded_warehouse(get)
    elif args.scenario == "offline":
        for path in (
            "/health", "/ready", "/api/v1/cities", "/v1/weather/current",
            "/api/v1/weather/compare?city_id=lille&city_id=paris",
            "/api/v1/analytics/national?day=2026-11-25",
            "/api/v1/analytics/regional?day=2026-11-25",
            "/api/v1/analytics/extremes?day=2026-11-25", "/api/v1/analytics/availability",
            "/api/v1/pipeline/status", "/api/v1/data/freshness",
        ):
            assert get(path, 503) == {"detail": "Warehouse unavailable"}
        print("Database failures return HTTP 503 on new and legacy routes.")
    else:
        check_contract(get)


if __name__ == "__main__":
    main()
