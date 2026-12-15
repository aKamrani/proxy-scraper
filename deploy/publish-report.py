#!/usr/bin/python3
import csv
from datetime import datetime, timezone
import hashlib
import io
import ipaddress
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo
from http.client import HTTPSConnection


REMOTE = "https://github.com/aKamrani/proxy-scraper.git"
INBOX = "/var/spool/proxy-publisher/top-five.tsv"
START = "<!-- proxy-report:start -->"
END = "<!-- proxy-report:end -->"
HEADER = ["proxy", "median_ms", "successes"]
PROXY = re.compile(r"(?:(http|https|socks4a|socks5h)://)?([0-9.]+):([0-9]{1,5})")
EMAIL = "65583848+aKamrani@users.noreply.github.com"
MAX_REPORT = 4096


def credential():
    return (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "github-token").read_text().strip()


def verify_account():
    connection = HTTPSConnection("api.github.com", timeout=15)
    try:
        connection.request("GET", "/user", headers={
            "Authorization": "Bearer " + credential(),
            "Accept": "application/vnd.github+json",
            "User-Agent": "youtube-proxy-publisher",
        })
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"GitHub rejected token validation (HTTP {response.status})")
        if json.load(response).get("login", "").lower() != "akamrani":
            raise ValueError("Token must belong to aKamrani")
    finally:
        connection.close()


def render():
    descriptor = os.open(INBOX, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode):
            raise ValueError("Report must be a regular file")
        payload = stream.read(MAX_REPORT + 1)
    if len(payload) > MAX_REPORT:
        raise ValueError("Report is too large")
    rows = list(csv.reader(io.StringIO(payload.decode("ascii")), delimiter="\t"))
    if not rows or rows[0] != HEADER or len(rows) > 6:
        raise ValueError("Invalid report header or row count")
    measured = datetime.fromtimestamp(metadata.st_mtime, timezone.utc)
    utc_time = measured.strftime("%Y-%m-%d %H:%M UTC")
    tehran_time = measured.astimezone(ZoneInfo("Asia/Tehran")).strftime("%Y-%m-%d %H:%M")
    lines = []
    if len(rows) == 1:
        lines.append("No proxy passed all three YouTube homepage checks in this run.")
    else:
        lines.extend(["| Rank | Proxy | Median (ms) | Successes |", "| ---: | --- | ---: | ---: |"])
        for rank, (proxy, latency, successes) in enumerate(rows[1:], 1):
            match = PROXY.fullmatch(proxy)
            if not match or not re.fullmatch(r"[0-9]{1,8}\.[0-9]{3}", latency) or successes != "3/3":
                raise ValueError("Invalid report entry")
            scheme, host, port = match.groups()
            address = ipaddress.IPv4Address(host)
            if not address.is_global or address.is_multicast or not 1 <= int(port) <= 65535:
                raise ValueError("Invalid public proxy endpoint")
            lines.append(f"| {rank} | `{scheme or 'http'}://{address}:{int(port)}` | {latency} | 3/3 |")
    lines.extend((
        "",
        f"Measured {utc_time} ({tehran_time} Tehran time, `Asia/Tehran`) on the self-hosted runner. "
        "Median homepage download time to `www.youtube.com`.",
    ))
    digest = hashlib.sha256(f"{metadata.st_mtime_ns}:".encode() + payload).hexdigest()
    return "\n".join(lines), digest


def publish(report, directory):
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": directory,
        "CREDENTIALS_DIRECTORY": os.environ["CREDENTIALS_DIRECTORY"],
        "GIT_ASKPASS": str(Path(__file__).resolve()),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_AUTHOR_NAME": "aKamrani",
        "GIT_AUTHOR_EMAIL": EMAIL,
        "GIT_COMMITTER_NAME": "aKamrani",
        "GIT_COMMITTER_EMAIL": EMAIL,
    }

    def git(*args, data=None, raw=False):
        output = subprocess.run(
            ["git", "-c", "http.followRedirects=false", *args], cwd=directory, env=env, input=data,
            text=True, stdout=subprocess.PIPE, check=True, timeout=45,
        ).stdout
        return output if raw else output.strip()

    git("init", "--quiet", "--bare", "--template=")
    git("fetch", "--quiet", "--depth=1", "--no-tags", REMOTE, "refs/heads/master")
    parent = git("rev-parse", "FETCH_HEAD")
    old = git("show", f"{parent}:README.md", raw=True)
    before, start, rest = old.partition(START)
    _, end, after = rest.partition(END)
    if not start or not end:
        raise ValueError("README report markers are missing")
    new = f"{before}{start}\n{report}\n{end}{after}"
    if new == old:
        return
    git("read-tree", parent)
    blob = git("hash-object", "-w", "--stdin", data=new)
    git("update-index", "--cacheinfo", f"100644,{blob},README.md")
    tree = git("write-tree")
    commit = git("commit-tree", tree, "-p", parent, "-m", "Update YouTube proxy latency report")
    git("push", "--porcelain", "https://aKamrani@github.com/aKamrani/proxy-scraper.git", f"{commit}:refs/heads/master")
    print(f"Published report as aKamrani: {commit[:7]}", flush=True)


def main():
    if len(sys.argv) == 2 and sys.argv[1].startswith("Password for 'https://aKamrani@github.com"):
        print(credential())
        return
    if len(sys.argv) != 1:
        raise SystemExit(1)
    try:
        report, digest = render()
    except FileNotFoundError:
        return
    state = Path(os.environ["STATE_DIRECTORY"]) / "last-report"
    if not state.exists() or state.read_text() != digest:
        verify_account()
        with tempfile.TemporaryDirectory() as directory:
            publish(report, directory)
        state.write_text(digest)
    receipt = Path(os.environ["RECEIPT_DIRECTORY"]) / "published"
    pending = receipt.with_suffix(".tmp")
    pending.write_text(digest + "\n")
    pending.chmod(0o644)
    pending.replace(receipt)


if __name__ == "__main__":
    main()
