# Copyright (c) 2026 CodeFalcon
# SPDX-License-Identifier: MIT
"""Read public catalog data without executing third-party JavaScript."""
import hashlib
import io
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import json5
import requests
from PIL import Image, ImageOps

from products import CACHE

BASE = 'https://crypto-eire.com/'


class Scripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        src = dict(attrs).get('src') or ''
        if tag == 'script' and re.fullmatch(r'/?assets/index-[\w-]+\.js', src):
            self.urls.append(urljoin(BASE, src))


def download(url, limit, etag=None):
    headers = {'If-None-Match':etag} if etag else {}
    with requests.get(url, headers=headers, timeout=(2, 3), stream=True, allow_redirects=False) as r:
        if r.status_code == 304 and etag:
            return None, etag
        if r.status_code != 200:
            raise ValueError(r.status_code)
        data = bytearray()
        for chunk in r.iter_content(32768):
            data.extend(chunk)
            if len(data) > limit:
                raise ValueError('Oversized response')
        return bytes(data), r.headers.get('ETag')


def parse_menu(source, hidden):
    if not isinstance(hidden, list) or not all(isinstance(c, str) for c in hidden):
        raise ValueError('Invalid hidden coins')
    # Decode only the data array. Never evaluate JS or accept a partial list.
    matches = list(re.finditer(r"""\[\s*\{\s*["']?id["']?\s*:\s*[`'"][\w-]+[`'"]\s*,\s*["']?name["']?\s*:[^{}]{1,160}?\bsymbol""", source))
    if len(matches) != 1:
        raise ValueError('Ambiguous coin menu')
    literal = source[matches[0].start():][:131072]
    rows, error, _ = json5.parse(literal.replace('`','"'), consume_trailing=False, allow_duplicate_keys=False)
    if error or not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        raise ValueError('Invalid coin menu')
    groups = {}
    seen = set()
    for row in rows:
        key, ticker, name = row['id'], row['symbol'].upper(), row['name']
        if (not re.fullmatch(r'[\w-]{1,48}', key) or not re.fullmatch('[A-Z0-9]{1,12}', ticker)
                or ticker in seen or not isinstance(name, str) or not 0 < len(name) <= 90):
            raise ValueError('Invalid coin entry')
        seen.add(ticker)
        if key in hidden or row.get('active') is False or row.get('enabled') is False or row.get('hidden') is True:
            continue
        groups.setdefault(row['algo'], []).append(dict(ticker=ticker, name=name, url=row.get('logo','')))
    return [row for group in groups.values() for row in group]


def thumbnail(data):
    filename = 'coin-' + hashlib.sha256(data).hexdigest()[:24] + '.png'
    path = CACHE / filename
    if not path.exists():
        with Image.open(io.BytesIO(data), formats=['PNG','WEBP','JPEG']) as img:
            if img.width * img.height > 10_000_000:
                raise ValueError('Oversized logo')
            icon = ImageOps.fit(img.convert('RGBA'), (128,128), method=Image.Resampling.LANCZOS)
            tmp = path.with_suffix('.tmp')
            icon.save(tmp, 'PNG')
            tmp.replace(path)
    return filename


def pool_logos(rows, previous):
    folder = os.getenv('CF_POOL_LOGOS')
    if not folder:
        return
    CACHE.mkdir(exist_ok=True, parents=True)
    old = {r['coin']:r.get('logo') for r in previous}
    for row in rows:
        try:
            row['logo'] = thumbnail((Path(folder)/(row['coin']+'.png')).read_bytes())
        except (OSError, ValueError, Image.DecompressionBombError):
            row['logo'] = old.get(row['coin'])


def sync_menu(settings, previous):
    page, _ = download(BASE, 500000)
    scripts = Scripts()
    scripts.feed(page.decode())
    script, = scripts.urls
    source, _ = download(script, 4000000)
    rows = parse_menu(source.decode(), settings['hidden_coins'])
    CACHE.mkdir(exist_ok=True, parents=True)
    old = {r['ticker']:r for r in previous.get('items', [])}
    deadline = time.monotonic() + 7

    def update(row):
        last = old.get(row['ticker'], {})
        url = urljoin(BASE, row.pop('url') or '/')
        parts = urlsplit(url)
        if last.get('logo') and (CACHE/last['logo']).is_file():
            row['logo'] = last['logo']
        if parts.scheme != 'https' or parts.netloc not in ('crypto-eire.com','cryptologos.cc') or not parts.path.startswith(('/coins/','/logos/')):
            return
        if time.monotonic() > deadline:
            return
        try:
            etag = last.get('etag') if last.get('url') == url and row.get('logo') else None
            data, tag = download(url, 5000000, etag)
            if data is not None:
                row['logo'] = thumbnail(data)
            row.update(url=url, etag=tag)
        except (requests.RequestException, OSError, ValueError, Image.DecompressionBombError):
            pass

    with ThreadPoolExecutor(4) as workers:
        list(workers.map(update, rows))
    return dict(items=rows, coins=[r['ticker'] for r in rows], menu=True)
