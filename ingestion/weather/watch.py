"""Refresh modeled current weather every ten minutes with the shared budget."""

import logging
import time
from datetime import UTC, datetime
from math import ceil

from ingestion.weather.postgres import main
from ingestion.weather.quota import QuotaExceeded

INTERVAL_SECONDS = 600


def watch():
    while True:
        delay = INTERVAL_SECONDS
        try:
            result = main(raise_on_quota=True)
        except QuotaExceeded as exc:
            if exc.resume_at is not None:
                delay = max(delay, ceil((exc.resume_at - datetime.now(UTC)).total_seconds()))
            logging.warning("Current-weather budget blocked; next run in %ss", delay)
        else:
            if result:
                logging.warning("Current-weather collection exited with code=%s; next run in %ss",
                                result, delay)
        time.sleep(delay)


if __name__ == "__main__":
    watch()
