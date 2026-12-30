# Copyright (c) 2026 CodeFalcon
# SPDX-License-Identifier: MIT
"""Cache public product metadata for the pool website, without GitHub credentials."""
import os
import hashlib
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

CACHE = Path(os.getenv('STATE_DIRECTORY','/var/lib/cf-main').split(':')[0]) / 'products'
PROJECTS = {'falconminer': 'falconminer', 'falconlink': 'falconlink-gateway'}
VERSION = re.compile(r'v[0-9]+\.[0-9]+\.[0-9]+')

def fetch(url):
    with urlopen(Request(url, headers={'User-Agent': 'CodeFalcon-Pool'}), timeout=10) as response:
        data = response.read(8_000_001)
    if len(data) > 8_000_000:
        raise ValueError('Oversize response')
    return data

def write(name, data):
    path = CACHE / name
    tmp = path.with_suffix('.tmp')
    tmp.write_bytes(data)
    tmp.chmod(0o644)
    tmp.replace(path)

def refresh(product):
    repo = 'codefalcon-dev/' + PROJECTS[product]
    api = 'https://api.github.com/repos/' + repo
    info = {}
    if product == 'falconminer':
        release = json.loads(fetch(api + '/releases/latest'))
        tag = release['tag_name']
        if not VERSION.fullmatch(tag) or release['draft'] or release['prerelease']:
            raise ValueError('Not a stable release')
        for asset in release['assets']:
            name = asset['name']
            if not re.fullmatch(r'[A-Za-z0-9_.+-]+', name):
                continue
            for key, suffix in [('windows','.exe'),('linux','linux-x86_64.tar.gz'),('checksums','SHA256SUMS')]:
                if name.lower().endswith(suffix.lower()):
                    info[key] = name
    else:
        tags = json.loads(fetch(api + '/tags?per_page=100'))
        tag = max((t['name'] for t in tags if VERSION.fullmatch(t['name'])),
                  key=lambda t: tuple(map(int, t[1:].split('.'))))
    info['version'] = tag
    raw = f'https://raw.githubusercontent.com/{repo}/{tag}/'
    readme = fetch(raw + 'README.md').decode()
    hardware = re.search(r'^\*\*Hardware:\*\* (.{1,600})$', readme, re.M)
    if hardware:
        info['hardware'] = hardware[1]
    pattern = 'desktop' if product == 'falconminer' else 'dashboard'
    image = re.search(r'!\[[^\n]*?\]\((?:\./)?(docs/'+pattern+r'[\w.-]*\.png)\)', readme, re.I)
    if image:
        data = fetch(raw + image[1])
        if not data.startswith(b'\x89PNG\r\n\x1a\n') or not data.endswith(b'IEND\xaeB`\x82'):
            raise ValueError('Invalid screenshot')
        info['image'] = product + '-' + hashlib.sha256(data).hexdigest()[:16] + '.png'
        if not (CACHE / info['image']).exists():
            write(info['image'], data)
    write(product + '.json', json.dumps(info).encode())
    print(product, tag, info.get('image','bundled preview'))

if __name__ == '__main__':
    CACHE.mkdir(exist_ok=True,parents=True)
    for product in PROJECTS:
        try:
            refresh(product)
        except Exception as exc:
            print(product, 'keeping previous cache:', type(exc).__name__)
