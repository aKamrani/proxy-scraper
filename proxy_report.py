import argparse
import asyncio
from collections import defaultdict
import csv
from datetime import datetime, timezone
from ipaddress import IPv4Address
from pathlib import Path
import random
import re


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


async def scrape_all(output, limit_per_protocol):
    import httpx
    from proxyScraper import scrapers

    async def collect(scraper, client):
        try:
            return await scraper.scrape(client)
        except (httpx.HTTPError, AttributeError):
            return []

    async with httpx.AsyncClient(follow_redirects=True) as client:
        batches = await asyncio.gather(*(collect(scraper, client) for scraper in scrapers))
    endpoints = set()
    for scraper, batch in zip(scrapers, batches):
        for candidate in batch:
            try:
                address, port_text = candidate.split(":")
                address = IPv4Address(address)
                port = int(port_text)
            except ValueError:
                continue
            if address.is_global and not address.is_multicast and 1 <= port <= 65535:
                endpoints.update(f"{scheme}://{address}:{port}" for scheme in SOURCE_SCHEMES[scraper.method])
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
        ranked.append((float(latency), proxy, successes))
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"Updated {stamp}. Median HTTPS response time to `www.youtube.com`.", ""]
    if sample:
        lines.extend(["Smoke test on a sample of scraped candidates.", ""])
    if ranked:
        lines.extend(["| Rank | Proxy | Median (ms) | Successes |", "| ---: | --- | ---: | ---: |"])
        for rank, (latency, proxy, successes) in enumerate(sorted(ranked)[:5], 1):
            url = proxy if "://" in proxy else f"http://{proxy}"
            lines.append(f"| {rank} | `{url}` | {latency:.3f} | {successes} |")
    else:
        lines.append("No proxy reached the YouTube homepage in this run.")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Scrape all proxy types or print a YouTube latency report.")
    parser.add_argument("operation", choices=("scrape", "report"))
    parser.add_argument("file", type=Path)
    parser.add_argument("--readme", type=Path)
    parser.add_argument("--limit-per-protocol", type=int)
    parser.add_argument("--sample", action="store_true")
    args = parser.parse_args()
    if args.operation == "scrape":
        if args.limit_per_protocol is not None and args.limit_per_protocol < 1:
            parser.error("--limit-per-protocol must be positive")
        asyncio.run(scrape_all(args.file, args.limit_per_protocol))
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
