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


def measure(proxy):
    proxy_url = proxy if "://" in proxy else f"http://{proxy}"
    is_connect_proxy = proxy_url.startswith(("http://", "https://"))
    result = subprocess.run(
        [
            "curl", "-q", "--silent", "--head", "--connect-timeout", "5", "--max-time", "10",
            "--noproxy", "", "--proxy", proxy_url, "--output", "/dev/null",
            "--write-out", "%{http_connect} %{http_code} %{time_total} %{url_effective}",
            YOUTUBE_URL,
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode:
        return None
    tunnel, status, elapsed, url = result.stdout.split(maxsplit=3)
    if (not is_connect_proxy or tunnel == "200") and status == "200" and urlsplit(url).hostname in YOUTUBE_HOSTS:
        return float(elapsed) * 1_000
    return None


def retest(proxy, initial):
    samples = [initial]
    for _ in range(2):
        elapsed = measure(proxy)
        if elapsed is not None:
            samples.append(elapsed)
    return median(samples), len(samples), proxy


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

    passed = {}
    print(f"Testing {len(proxies)} proxies against {YOUTUBE_URL}", flush=True)
    with ThreadPoolExecutor(max_workers=96) as pool:
        pending = {pool.submit(measure, proxy): proxy for proxy in proxies}
        for count, future in enumerate(as_completed(pending), 1):
            elapsed = future.result()
            if elapsed is not None:
                passed[pending[future]] = elapsed
            if count % 500 == 0 or count == len(proxies):
                print(f"Checked {count}/{len(proxies)}; {len(passed)} passed", flush=True)

    print(f"Retesting {len(passed)} proxies twice", flush=True)
    with ThreadPoolExecutor(max_workers=16) as pool:
        pending = [pool.submit(retest, proxy, initial) for proxy, initial in passed.items()]
        ranked = sorted(
            (future.result() for future in as_completed(pending)),
            key=lambda row: (round(row[0], 3), -row[1], row[2]),
        )
    write_results(args.output, ranked)
    reliable = sum(successes == 3 for _, successes, _ in ranked)
    print(f"Saved {len(ranked)} proxies to {args.output}; {reliable} passed all three attempts")


if __name__ == "__main__":
    main()
