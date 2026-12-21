"""Check the running frontend, API and database over HTTP."""

import argparse
import json
from urllib.request import Request, urlopen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontend", default="http://localhost:5173")
    parser.add_argument("--api", default="http://localhost:8000/api/v1")
    options = parser.parse_args()
    frontend = options.frontend.rstrip("/")
    api = options.api.rstrip("/")

    with urlopen(frontend, timeout=10) as response:
        if b"TenderLens" not in response.read():
            raise RuntimeError("Frontend response does not identify TenderLens")
    with urlopen(f"{api}/health/live", timeout=10) as response:
        if json.load(response)["status"] != "ok":
            raise RuntimeError("API liveness check failed")
    with urlopen(Request(f"{api}/health/ready", headers={"Origin": frontend}), timeout=10) as response:
        if json.load(response)["database"] != "connected":
            raise RuntimeError("MongoDB readiness check failed")
        if response.headers.get("Access-Control-Allow-Origin") != frontend:
            raise RuntimeError("The API did not allow requests from the frontend origin")
    print("Frontend, API, MongoDB and CORS checks passed.")


if __name__ == "__main__":
    main()
