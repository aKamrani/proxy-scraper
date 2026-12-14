# Proxy Scraper and Checker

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

### Rank proxies by YouTube response time

With `curl` installed, run:

```bash
python test-and-sort-by-latency.py --input output.txt --output results.txt
```

The script sends an HTTPS HEAD request through each HTTP proxy, with certificate verification enabled, and retests each success twice. It writes the proxy address, median time in milliseconds across successful requests, and success count out of three. The results are ordered from fastest to slowest. This measures homepage response time; video playback is outside the test.

### Latest latency report

The planned schedule is 06:00, 09:00, 12:00, 15:00, 18:00, and 21:00 Tehran time. Scheduled runs are pending runner setup.

<!-- proxy-report:start -->
Local smoke test, December 14, 2026 at 09:13 UTC. Of 80 sampled candidates, 7 reached the YouTube homepage and 4 passed all three attempts. Median times are for successful requests.

| Rank | Proxy | Median (ms) | Successes |
| ---: | --- | ---: | ---: |
| 1 | `http://54.37.231.212:42313` | 1129.534 | 3/3 |
| 2 | `http://185.191.239.248:3128` | 1239.729 | 3/3 |
| 3 | `http://20.235.56.94:8080` | 1352.060 | 3/3 |
| 4 | `http://203.86.122.227:3128` | 1452.172 | 3/3 |
| 5 | `http://159.195.246.123:3128` | 1873.593 | 2/3 |
<!-- proxy-report:end -->

### Run the original checker

```bash
cp output.txt checked.txt
python proxyChecker.py -p http -t 20 -s example.com -l checked.txt
```

The original checker replaces the file passed with `-l` with the entries that passed, so use a copy to keep the scraped list. For HTTP or HTTPS, pass the site without a URL scheme; the checker adds it. Run either script with `--help` to see its options.
