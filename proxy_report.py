import argparse
import asyncio
from collections import defaultdict
import csv
from datetime import datetime, timezone
from ipaddress import IPv4Address
from pathlib import Path
import random
import re
from urllib.parse import urlsplit


SOURCE_SCHEMES = {
    "http": ("http",),
    "https": ("http", "https"),
    "socks": ("socks4a", "socks5h"),
    "socks4": ("socks4a",),
    "socks5": ("socks5h",),
}
REPORT_START = "<!-- proxy-report:start -->"
REPORT_END = "<!-- proxy-report:end -->"
ENDPOINT = re.compile(r"(?:(?:https|socks4a|socks5h)://)?[0-9.]+:[0-9]+")


def public_endpoints(candidates):
    for candidate in candidates:
        try:
            address, port_text = candidate.split(":")
            address = IPv4Address(address)
            port = int(port_text)
        except ValueError:
            continue
        if address.is_global and not address.is_multicast and 1 <= port <= 65535:
            yield f"{address}:{port}"


async def scrape_all(output, limit_per_protocol, fallback_proxy):
    import httpx
    from proxyScraper import scrapers

    async def collect(scraper, client):
        try:
            endpoints = set(public_endpoints(await scraper.scrape(client)))
            return endpoints, "no usable entries"
        except httpx.HTTPStatusError as error:
            return set(), f"HTTP {error.response.status_code}"
        except (httpx.HTTPError, AttributeError, TypeError, ValueError) as error:
            return set(), type(error).__name__

    endpoints = set()
    options = {"follow_redirects": True, "trust_env": False}
    async with httpx.AsyncClient(timeout=6.0, **options) as direct:
        batches = await asyncio.gather(*(collect(scraper, direct) for scraper in scrapers))
    fallback = {}
    if fallback_proxy:
        retries = [index for index, (batch, _) in enumerate(batches) if not batch]
        host_locks = defaultdict(asyncio.Lock)

        async def retry(scraper, client):
            host = urlsplit(scraper.get_url()).hostname
            async with host_locks[host]:
                batch, reason = await collect(scraper, client)
                if not batch and reason in {"ConnectTimeout", "ReadTimeout", "RemoteProtocolError"}:
                    return await collect(scraper, client)
                return batch, reason

        async with httpx.AsyncClient(proxy=fallback_proxy, timeout=15.0, **options) as client:
            fallback = dict(zip(retries, await asyncio.gather(*(retry(scrapers[index], client) for index in retries))))

    unavailable = 0
    for index, (scraper, (batch, reason)) in enumerate(zip(scrapers, batches)):
        source = f"{scraper.method} {scraper.get_url()}"
        route = "direct"
        if not batch and index in fallback:
            print(f"{source}: direct fetch returned {reason}; tried SOCKS fallback")
            batch, reason = fallback[index]
            route = "SOCKS fallback"
        if not batch:
            unavailable += 1
            print(f"{source}: unavailable ({reason})")
            continue
        print(f"{source}: {len(batch)} usable addresses via {route}")
        endpoints.update(f"{scheme}://{endpoint}" for scheme in SOURCE_SCHEMES[scraper.method] for endpoint in batch)
    print(f"Sources available: {len(scrapers) - unavailable}/{len(scrapers)}")
    if not endpoints:
        raise SystemExit("No usable proxy candidates were scraped")
    print(f"Scraped {len(endpoints)} unique proxy and protocol combinations")
    if limit_per_protocol:
        grouped = defaultdict(list)
        for endpoint in sorted(endpoints):
            grouped[endpoint.partition("://")[0]].append(endpoint)
        generator = random.Random(42)
        endpoints = {
            endpoint for group in grouped.values()
            for endpoint in generator.sample(group, min(len(group), limit_per_protocol))
        }
        print(f"Selected {len(endpoints)} candidates across {len(grouped)} protocols for the smoke test")
    output.write_text("\n".join(sorted(endpoints)) + "\n", encoding="utf-8")


def render_report(results, sample):
    with results.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    ranked = []
    for row in rows:
        proxy, latency, successes = (row[key] for key in ("proxy", "median_ms", "successes"))
        if not (ENDPOINT.fullmatch(proxy) and re.fullmatch(r"[0-9]+\.[0-9]{3}", latency)
                and successes in {"1/3", "2/3", "3/3"}):
            raise ValueError("Malformed proxy result")
        if successes == "3/3":
            ranked.append((float(latency), proxy, successes))
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"Updated {stamp}. Median homepage download time to `www.youtube.com`.", ""]
    if sample:
        lines.extend(["Smoke test on a sample of scraped candidates.", ""])
    if ranked:
        lines.extend(["| Rank | Proxy | Median (ms) | Successes |", "| ---: | --- | ---: | ---: |"])
        for rank, (latency, proxy, successes) in enumerate(sorted(ranked)[:5], 1):
            url = proxy if "://" in proxy else f"http://{proxy}"
            lines.append(f"| {rank} | `{url}` | {latency:.3f} | {successes} |")
    else:
        lines.append("No proxy passed all three YouTube homepage checks in this run.")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Scrape all proxy types or print a YouTube latency report.")
    parser.add_argument("operation", choices=("scrape", "report"))
    parser.add_argument("file", type=Path)
    parser.add_argument("--readme", type=Path)
    parser.add_argument("--limit-per-protocol", type=int)
    parser.add_argument("--fallback-proxy", help="Proxy used for sources that fail the direct fetch")
    parser.add_argument("--sample", action="store_true")
    args = parser.parse_args()
    if args.operation == "scrape":
        if args.limit_per_protocol is not None and args.limit_per_protocol < 1:
            parser.error("--limit-per-protocol must be positive")
        asyncio.run(scrape_all(args.file, args.limit_per_protocol, args.fallback_proxy))
        return
    report = render_report(args.file, args.sample)
    print(report)
    if args.readme:
        readme = args.readme.read_text(encoding="utf-8")
        before, start, rest = readme.partition(REPORT_START)
        _, end, after = rest.partition(REPORT_END)
        if not start or not end:
            raise SystemExit("README report markers are missing")
        args.readme.write_text(f"{before}{start}\n{report}\n{end}{after}", encoding="utf-8")


if __name__ == "__main__":
    main()
