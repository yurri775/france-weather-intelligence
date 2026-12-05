"""Check the local regional API repeatedly while dbt rebuilds the views."""

import json
import subprocess
import tempfile
import time
from urllib.request import urlopen


def check_regional_api():
    url = "http://127.0.0.1:8001/api/v1/analytics/regional?day=2026-11-25"
    with urlopen(url, timeout=5) as response:
        regions = json.load(response)
    if len(regions) != 13 or sum(row["cities_available"] for row in regions) != 20:
        raise ValueError("The regional route did not return 13 regions and 20 cities")


def main():
    check_regional_api()
    command = ["docker", "compose", "run", "-T", "--rm", "--no-deps", "dbt", "build"]
    failures = []
    requests = 0
    with tempfile.TemporaryFile(mode="w+t") as log:
        with subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT) as build:
            deadline = time.monotonic() + 120
            while build.poll() is None and time.monotonic() < deadline:
                requests += 1
                try:
                    check_regional_api()
                except (OSError, ValueError) as error:
                    failures.append(str(error))
                time.sleep(0.1)
            if build.poll() is None:
                build.kill()
                raise RuntimeError("dbt build timed out")
        if build.returncode:
            log.seek(0)
            raise RuntimeError(log.read())
    check_regional_api()
    if requests == 0 or failures:
        raise RuntimeError(f"Regional route failed {len(failures)} of {requests} checks: {failures}")
    print(f"Regional route returned 13 regions and 20 cities in all {requests} requests during dbt build.")


if __name__ == "__main__":
    main()
