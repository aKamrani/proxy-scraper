#!/usr/bin/python3
from http.client import HTTPSConnection
import json
import os
from pathlib import Path


def main():
    token = (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "github-token").read_text().strip()
    connection = HTTPSConnection("api.github.com", timeout=20)
    try:
        connection.request(
            "POST",
            "/repos/aKamrani/proxy-scraper/actions/workflows/proxy-latency.yml/dispatches",
            body=json.dumps({"ref": "master", "inputs": {"scheduled": True}}),
            headers={
                "Authorization": "Bearer " + token,
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
                "User-Agent": "youtube-proxy-scheduler",
            },
        )
        response = connection.getresponse()
        if response.status not in (200, 204):
            raise SystemExit(f"GitHub rejected benchmark dispatch (HTTP {response.status})")
        print("GitHub accepted the scheduled benchmark.")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
