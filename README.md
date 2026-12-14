# Proxy Scraper and Checker

Collect public HTTP, HTTPS, SOCKS4, and SOCKS5 proxy addresses from multiple sources. This fork adds a script that tests HTTP proxies against `https://www.youtube.com/` and ranks the ones that respond.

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

### Run the original checker

```bash
cp output.txt checked.txt
python proxyChecker.py -p http -t 20 -s example.com -l checked.txt
```

The original checker replaces the file passed with `-l` with the entries that passed, so use a copy to keep the scraped list. For HTTP or HTTPS, pass the site without a URL scheme; the checker adds it. Run either script with `--help` to see its options.

## Upstream and license

Based on [iw4p/proxy-scraper](https://github.com/iw4p/proxy-scraper) by Nima Akbarzadeh. The original scraper and checker are also distributed as [proxyz](https://pypi.org/project/proxyz/), with the `proxy_scraper` and `proxy_checker` commands.

Released under the [MIT License](LICENSE).
