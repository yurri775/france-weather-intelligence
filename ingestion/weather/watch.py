"""Refresh modeled current weather every ten minutes with the shared budget."""

import logging
import time

from ingestion.weather.postgres import main

INTERVAL_SECONDS = 600


def watch():
    while True:
        result = main()
        if result:
            logging.warning("Current-weather collection exited with code=%s; next run in %ss",
                            result, INTERVAL_SECONDS)
        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    watch()
