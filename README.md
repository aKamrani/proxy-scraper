# Proxy Scraper and Checker

## Latest latency report

<!-- proxy-report:start -->
| Rank | Proxy | Median (ms) | Successes |
| ---: | --- | ---: | ---: |
| 1 | `socks5h://158.220.121.155:1080` | 3082.118 | 3/3 |
| 2 | `http://185.238.238.137:58080` | 4301.028 | 3/3 |
| 3 | `socks5h://82.180.146.251:10800` | 4500.132 | 3/3 |
| 4 | `http://203.177.217.222:8082` | 6200.825 | 3/3 |
| 5 | `socks5h://193.218.118.128:1080` | 6378.605 | 3/3 |

Measured 2026-12-30 19:48 UTC (2026-12-30 23:18 Tehran time, `Asia/Tehran`) on the self-hosted runner. Median homepage download time to `www.youtube.com`.
<!-- proxy-report:end -->

The runner's systemd timer triggers the GitHub Actions benchmark hourly from 05:00 through 23:00 Tehran time. Scheduled testing stops at 23:59 Tehran time. The timer uses a local token with **Actions: Read and write** access to this repository.
On the self-hosted runner, the scraper retries unavailable sources through `socks5h://127.0.0.1:10808`. The checker tests every unique public address and protocol it collects. Its YouTube requests use the candidate proxies directly.

The workflow logs the five fastest proxies and waits for the runner's publisher to confirm the README update. The publisher pushes as `aKamrani`. Its token stays on the runner and needs **Contents: Read and write** in addition to the timer's **Actions: Read and write**. On the runner, use `sudo /usr/local/libexec/proxy-publisher/configure-proxy-token.py` to validate and install a replacement.

Collect public HTTP, HTTPS, SOCKS4, and SOCKS5 proxy addresses from multiple sources. Use the latency checker to test HTTP proxies against `https://www.youtube.com/` and rank the ones that respond.

## Quick start

From the repository directory, use Python 3 to create a virtual environment and install the dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### Scrape proxies

```bash
python proxyScraper.py -p http -o output.txt -v
```

The scraper writes one address per line in `IP:port` format and removes duplicates. Choose `http`, `https`, `socks`, `socks4`, or `socks5` with `-p`. The `socks` option also queries SOCKS4 and SOCKS5 sources.

### Proxy sources

Types below describe how this project uses each source. Some providers offer additional types that the scraper does not request.

| Source | Proxy types used |
| --- | --- |
| sslproxies.org | HTTP, HTTPS |
| free-proxy-list.net | HTTP |
| us-proxy.org | HTTP |
| socks-proxy.net | SOCKS4, SOCKS5 |
| proxyscrape.com | HTTP, SOCKS4, SOCKS5 |
| proxy-list.download | HTTP, HTTPS |
| geonode.com | SOCKS4, SOCKS5 (the scraper checks the general feed as SOCKS candidates) |
| spys.me | HTTP, SOCKS4, SOCKS5 |
| freeproxy.lunaproxy.com | HTTP |
| GitHub: `proxifly/free-proxy-list` | HTTP, SOCKS4, SOCKS5 |
| GitHub: `monosans/proxy-list` | HTTP, SOCKS4, SOCKS5 |
| GitHub: `zloi-user/hideip.me` | HTTP, HTTPS, SOCKS4, SOCKS5 |

### Rank proxies by YouTube response time

With `curl` installed, run:

```bash
python test-and-sort-by-latency.py --input output.txt --output results.txt
```

The checker screens each proxy with an HTTPS HEAD request, then tries to download the YouTube homepage twice through each proxy that passes. It only ranks proxies that pass all three checks, using the median of the two completed downloads. The results reflect the runner's network at the time of testing. Video playback is outside the test.

### Run the original checker

```bash
cp output.txt checked.txt
python proxyChecker.py -p http -t 20 -s example.com -l checked.txt
```

The original checker replaces the file passed with `-l` with the entries that passed, so use a copy to keep the scraped list. For HTTP or HTTPS, pass the site without a URL scheme; the checker adds it. Run either script with `--help` to see its options.
