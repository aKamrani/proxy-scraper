import argparse
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from ipaddress import IPv4Address
from pathlib import Path
from statistics import median
from urllib.parse import urlsplit


YOUTUBE_URL = "https://www.youtube.com/"
YOUTUBE_HOSTS = {"www.youtube.com"}
PROXY_SCHEMES = {"http", "https", "socks4a", "socks5h"}


def load_proxies(path):
    proxies = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            scheme, separator, endpoint = line.strip().partition("://")
            if not separator:
                endpoint, scheme = scheme, "http"
            address, port_text = endpoint.split(":")
            ip = IPv4Address(address)
            port = int(port_text)
            if scheme not in PROXY_SCHEMES or not ip.is_global or ip.is_multicast or not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            raise ValueError(f"{path}:{number}: expected a public IPv4 address and port") from None
        key = f"{ip}:{port}"
        proxies[key if scheme == "http" else f"{scheme}://{key}"] = None
    return list(proxies)


def measure(proxy, download=False):
    proxy_url = proxy if "://" in proxy else f"http://{proxy}"
    is_connect_proxy = proxy_url.startswith(("http://", "https://"))
    result = subprocess.run(
        [
            "curl", "-q", "--silent", "--connect-timeout", "5", "--max-time", "10",
            *(["--max-filesize", "4194304"] if download else ["--head"]),
            "--noproxy", "", "--proxy", proxy_url, "--output", "/dev/null",
            "--write-out", "%{http_connect}\n%{http_code}\n%{time_total}\n%{url_effective}\n%{size_download}\n%{content_type}",
            YOUTUBE_URL,
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode:
        return None
    tunnel, status, elapsed, url, size, content_type = result.stdout.split("\n", 5)
    if (is_connect_proxy and tunnel != "200") or status != "200" or urlsplit(url).hostname not in YOUTUBE_HOSTS:
        return None
    if download and (int(size) == 0 or content_type.split(";", 1)[0].strip().lower() != "text/html"):
        return None
    return float(elapsed) * 1_000


def retest(proxy):
    downloads = []
    for _ in range(2):
        elapsed = measure(proxy, download=True)
        if elapsed is None:
            return None
        downloads.append(elapsed)
    return median(downloads), 3, proxy


def write_results(path, ranked):
    lines = ["proxy\tmedian_ms\tsuccesses"]
    lines.extend(
        f"{proxy}\t{latency:.3f}\t{successes}/3"
        for latency, successes, proxy in ranked
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Rank proxies by HTTPS response time to YouTube.")
    parser.add_argument("-i", "--input", type=Path, default=Path("output.txt"))
    parser.add_argument("-o", "--output", type=Path, default=Path("results.txt"))
    args = parser.parse_args()
    if not shutil.which("curl"):
        parser.error("curl is required on PATH")
    if args.input.resolve() == args.output.resolve():
        parser.error("input and output must be different files")
    try:
        proxies = load_proxies(args.input)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if not proxies:
        parser.error("input has no proxies")

    passed = set()
    print(f"Testing {len(proxies)} proxies against {YOUTUBE_URL}", flush=True)
    with ThreadPoolExecutor(max_workers=96) as pool:
        pending = {pool.submit(measure, proxy): proxy for proxy in proxies}
        for count, future in enumerate(as_completed(pending), 1):
            elapsed = future.result()
            if elapsed is not None:
                passed.add(pending[future])
            if count % 500 == 0 or count == len(proxies):
                print(f"Checked {count}/{len(proxies)}; {len(passed)} passed", flush=True)

    print(f"Retesting {len(passed)} proxies twice", flush=True)
    with ThreadPoolExecutor(max_workers=16) as pool:
        pending = [pool.submit(retest, proxy) for proxy in passed]
        ranked = sorted(
            (row for row in (future.result() for future in as_completed(pending)) if row is not None),
            key=lambda row: (round(row[0], 3), -row[1], row[2]),
        )
    write_results(args.output, ranked)
    print(f"Saved {len(ranked)} proxies to {args.output}; each passed HEAD and both GET requests")


if __name__ == "__main__":
    main()
