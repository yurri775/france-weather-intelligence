"""Check the running local API against the real warehouse."""

import argparse
import json
from datetime import date
from urllib.error import HTTPError
from urllib.request import urlopen


def get(path):
    with urlopen(f"http://127.0.0.1:8001{path}", timeout=10) as response:
        return json.load(response)


def expect_error(path, code):
    try:
        get(path)
    except HTTPError as exc:
        if exc.code == code:
            return
        raise
    raise AssertionError(f"Expected HTTP {code} for {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history-date", type=date.fromisoformat)
    parser.add_argument("--air-quality", action="store_true")
    args = parser.parse_args()
    assert get("/health") == {"status": "ok"}
    assert get("/version")["version"]
    rows = get("/v1/weather/current")
    assert len({row["location_id"] for row in rows}) >= 20
    paris = get("/v1/weather/current/paris")
    assert paris["location_id"] == "paris"
    assert paris["source"].startswith("https://api.open-meteo.com/")
    assert paris["valid_at"] and paris["retrieved_at"]
    assert isinstance(paris["readings"]["temperature_2m"], (int, float))
    assert paris["status"] in {"fresh", "stale"}
    expect_error("/v1/weather/current/unknown-city", 404)
    expect_error("/v1/weather/current/INVALID", 422)
    forecast = get("/v1/weather/forecast/paris")
    assert len(forecast["hourly"]) == 168
    assert len(forecast["daily"]) == 7
    expect_error("/v1/weather/forecast/unknown-city", 404)
    history_path = "/v1/weather/history/paris"
    expect_error(f"{history_path}?start=2026-01-02&end=2026-01-01", 422)
    expect_error(f"{history_path}?start=2026-01-01&end=2026-02-01", 422)
    if args.history_date:
        day = args.history_date.isoformat()
        history = get(f"{history_path}?start={day}&end={day}")
        assert history["expected_hours"] == history["available_hours"] == 24
        assert all(point["model"] == "era5" for point in history["hourly"])
    if args.air_quality:
        for row in rows:
            city_id = row["location_id"]
            air = get(f"/v1/weather/air-quality/{city_id}")
            assert air["domain"] == "cams_europe"
            assert len(air["hourly"]) == 72
            assert air["current"]["european_aqi_category"] is not None
            assert "pm2_5" in air["current"]["readings"]
        expect_error("/v1/weather/air-quality/unknown-city", 404)
    print(f"API verified for {len(rows)} cities. Paris status={paris['status']}.")


if __name__ == "__main__":
    main()
