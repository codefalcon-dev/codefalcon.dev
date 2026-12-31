<!-- Copyright (c) 2026 CodeFalcon | SPDX-License-Identifier: MIT -->
<div align="center">

<img src="static/assets/products/codefalcon.png" width="68" alt="CodeFalcon">

# CodeFalcon · Pool, Explorers & Software

**Live pool statistics, a single search across 13 block explorers and two open-source mining tools.**

[![Website](https://img.shields.io/badge/codefalcon.dev-Visit_site-4df2ff?style=flat-square)](https://codefalcon.dev/)
[![Version](https://img.shields.io/github/v/tag/codefalcon-dev/codefalcon.dev?label=version&color=54e8b5&style=flat-square)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-54e8b5?style=flat-square)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.12-5bcaff?style=flat-square)
![Django](https://img.shields.io/badge/Django-5.2-54e8b5?style=flat-square)

[**Pool**](https://codefalcon.dev/#pool) · [**Explorers**](https://codefalcon.dev/#explorers) · [**Software**](https://codefalcon.dev/#software) · [**Tangem**](https://codefalcon.dev/#tangem) · [**FalconLink**](https://codefalcon.dev/falconlink/) · [**FalconMiner**](https://codefalcon.dev/falconminer/) · [**Mining pool**](https://pool.codefalcon.dev/) · [**Changelog**](CHANGELOG.md)

[![CodeFalcon homepage with the mining pool slide](docs/homepage.jpg)](https://codefalcon.dev/)

</div>

## Find an address

Open **Explorers** and paste a **public wallet address** into the search box. The browser checks its format and identifies compatible networks. Some networks share address formats, so a single address can produce several matches. Choose a result to open it in the corresponding explorer.

Balances come from explorer APIs. Some requests go directly from the browser, others through a read-only Django endpoint. BTC and DOGE may use fallback providers when an index is unavailable. Never enter a seed phrase or private key.

| Network | Explorer | Network | Explorer |
| :--- | :--- | :--- | :--- |
| BTC · Bitcoin | [btcblocks.net](https://btcblocks.net/) | BCH · Bitcoin Cash | [bchblocks.net](https://bchblocks.net/) |
| FJAR · FJARCODE | [explorer.fjarcode.com](https://explorer.fjarcode.com/) | XBTC · Bitcoin Knots Cash | [xbtcexplorer.com](https://xbtcexplorer.com/) |
| DOGE · Dogecoin | [dogecoinexplorer.com](https://dogecoinexplorer.com/) | PEP · Pepecoin | [pepecoinexplorer.com](https://pepecoinexplorer.com/) |
| XRO · XeroCoin | [xerocoinexplorer.com](https://xerocoinexplorer.com/) | ESF · ElevenSeventyFive | [1175explorer.com](https://1175explorer.com/) |
| AUR · Auroracoin | [aurexplorer.com](https://aurexplorer.com/) | BC3 · Bitcoin III | [bc3explorer.com](https://bc3explorer.com/) |
| BCH2 · Bitcoin Cash II | [bch2explorer.com](https://bch2explorer.com/) | DORK · Dorkcoin | [dorkexplorer.com](https://dorkexplorer.com/) |
| XBT · Bitcoin Knots | [xbtexplorer.com](https://xbtexplorer.com/) | | |

## Mining tools

| Project | What it does | Source |
| --- | --- | --- |
| [FalconLink](https://codefalcon.dev/falconlink/) | Build block templates with your own node. Preview the gateway setup for XBT, XBTC, ESF or FJAR. | [FalconLink-Gateway](https://github.com/codefalcon-dev/falconlink-gateway) |
| [FalconMiner](https://codefalcon.dev/falconminer/) | Mine FJAR or BC3 on NVIDIA GPUs. Choose a payout mode and copy the matching Stratum settings. | [FalconMiner](https://github.com/codefalcon-dev/falconminer) |

The website displays connection settings and links to releases. It does not run a miner, access wallet keys or process payouts.

## Run locally

Use Python 3.12 on Linux. No blockchain node, PHP runtime or SQL server is needed for the homepage.

```bash
git clone https://github.com/codefalcon-dev/codefalcon.dev.git
cd codefalcon.dev
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export STATE_DIRECTORY="$(mktemp -d)"
export CREDENTIALS_DIRECTORY="$(mktemp -d)"
python -c 'import secrets; print(secrets.token_hex(48))' > "$CREDENTIALS_DIRECTORY/secret"
python network.py
python products.py
python dev.py
```

Open [localhost:8000](http://localhost:8000/). The development server serves local assets and is bound to loopback only. Keep the two exported directories available when running the collectors or tests in another shell.

### How the data stays current

- **Network data** · Run `python network.py` every 30 seconds. The collector fetches explorer and pool data concurrently and atomically replaces a local JSON snapshot. A failed upstream does not erase the previous reading. After two minutes, stale metrics disappear; the last confirmed pool directory stays available. Set CF_POOL_LOGOS to the pool’s local PNG logo directory to refresh thumbnails by content. No fixed coin list is required.
- **Friends** · Every five minutes the collector reads Crypto-Éire’s public menu data and visibility settings without executing JavaScript. If their site format changes, the last good catalog remains in use. Approved image origins are fetched server-side and thumbnails are cached locally.
- **Product data** · Run `python products.py` hourly. It reads stable FalconLink tags and FalconMiner releases, locates screenshots in the tagged READMEs and caches the images locally. A failed fetch leaves the last valid cache in place.
- **Production** · Serve `app:application` with a WSGI server and map `/assets/` to `static/assets/`. Keep credentials and state outside the web root. Set `CF_EXTRA_HOSTS` to a comma-separated list of additional hostnames if needed. The optional `CF_ORIGINS` points to a private JSON file mapping coin tickers and `pool` to an origin URL and Host header. Public endpoints are the default.
- **Legacy routes** · Legacy stats, balance and price links still resolve in Django. Historical price charts require an optional read-only SQLite archive, which is not included.

- **Homepage counters** · Only fixed destination labels are counted. DNT and Global Privacy Control opt out. Counts use a daily keyed digest of the client IP to estimate distinct visitors per destination. Shared networks may undercount visitors. Old digests are removed on the next day’s activity; daily totals remain. No cookies, addresses or full URLs are stored by this counter. Give the application write access to its private state directory. A local reverse proxy must overwrite `X-Home-Client` with a trusted client address and rate-limit the endpoint.

| Endpoint | Purpose |
| --- | --- |
| `GET /health/` | Version, fresh explorer count and pool availability. Returns 503 if the snapshot is unusable. |
| `GET /api/stats/` | Latest network heights, prices and pool statistics. |
| `POST /api/home-event/` | Count a predefined homepage event; no public reporting endpoint. |
| `POST /api/balance/` | Read a balance for a supported network using form fields `network` and `address`. |

Run `python -m unittest` for offline checks. Website versions come from [VERSION](VERSION), with release notes in [CHANGELOG.md](CHANGELOG.md) and matching annotated Git tags. The two mining projects are versioned independently.

## License and credits

Original CodeFalcon website code is released under the [MIT License](LICENSE). This license does not cover branding, logos or artwork. Third-party components retain their own licenses.

CodeFalcon branding and artwork belong to CodeFalcon. Third-party names and marks belong to their respective owners. See the bundled notices for [address libraries](static/assets/address-licenses.txt), [Chakra Petch](static/assets/chakra-license.txt) and [Space Grotesk](static/assets/products/OFL.txt).

The FalconLink and FalconMiner product pages and product metadata collector are adapted from CodeFalcon Pool under its [MIT license](docs/pool-LICENSE.txt).
