#!/usr/bin/python3
from base64 import b64encode
from getpass import getpass
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import subprocess
import tempfile


REPOSITORY = "/repos/aKamrani/proxy-scraper"
TOKEN_PATH = Path("/etc/proxy-publisher.token")


def request(host, method, path, authorization, body=None):
    connection = HTTPSConnection(host, timeout=15)
    try:
        connection.request(method, path, body=body, headers={
            "Authorization": authorization,
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "youtube-proxy-token-check",
        })
        response = connection.getresponse()
        return response.status, response.read(16384)
    finally:
        connection.close()


def main():
    if os.geteuid() != 0:
        raise SystemExit("Run with sudo on the runner.")
    token = getpass("Paste the GitHub token: ").strip()
    if not token or not token.isascii() or any(character.isspace() for character in token):
        raise SystemExit("No valid token entered; the current file was not changed.")
    bearer = "Bearer " + token
    status, body = request("api.github.com", "GET", "/user", bearer)
    if status != 200 or json.loads(body).get("login", "").lower() != "akamrani":
        raise SystemExit("GitHub did not authenticate the token as aKamrani.")
    basic = "Basic " + b64encode(("aKamrani:" + token).encode()).decode()
    status, _ = request("github.com", "GET", "/aKamrani/proxy-scraper.git/info/refs?service=git-receive-pack", basic)
    if status != 200:
        raise SystemExit(f"GitHub refused Git writes (HTTP {status}). Grant Contents: Read and write.")
    status, _ = request("api.github.com", "POST", REPOSITORY + "/actions/workflows/proxy-latency.yml/dispatches", bearer, "{}")
    if status != 422:
        raise SystemExit(f"GitHub did not confirm workflow dispatch access (HTTP {status}). Grant Actions: Read and write.")
    with tempfile.NamedTemporaryFile(dir=TOKEN_PATH.parent, delete=False) as stream:
        pending = Path(stream.name)
        try:
            stream.write(token.encode())
            stream.flush()
            pending.replace(TOKEN_PATH)
        finally:
            pending.unlink(missing_ok=True)
    print("Token saved on the runner. Publishing the pending report now.", flush=True)
    subprocess.run(["systemctl", "start", "proxy-publisher.service"], check=True)


if __name__ == "__main__":
    main()
