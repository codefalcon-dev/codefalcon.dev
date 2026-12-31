# Copyright (c) 2026 CodeFalcon
# SPDX-License-Identifier: MIT
"""CodeFalcon Signature Explorers — Django WSGI application."""
import json
import math
import os
import re
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import requests
from django.conf import settings
from django.core.wsgi import get_wsgi_application
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import render
from django.urls import path, re_path
from django.views.generic import TemplateView
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from click_stats import click
from slides import stories
from catalog import EXPLORERS, BTC_SUPPORT_ADDRESS
from network import get, stats, SITES
from products import CACHE

ROOT = Path(__file__).resolve().parent
VERSION = (ROOT/'VERSION').read_text().strip()
def search_policy(get_response):
    def middleware(request):
        response = get_response(request)
        if (request.path.startswith(('/api/', '/health/', '/_regional/'))
                or request.path in ('/network-stats.php', '/xbtc-balance.php')
                or request.path.endswith('.json')
                or (request.path == '/price.php' and 'data' in request.GET)):
            response['X-Robots-Tag'] = 'noindex'
        return response
    return middleware


settings.configure(
    SECRET_KEY=Path(os.environ['CREDENTIALS_DIRECTORY'],'secret').read_text().strip(),
    ALLOWED_HOSTS=['codefalcon.dev','www.codefalcon.dev','localhost','127.0.0.1',*os.getenv('CF_EXTRA_HOSTS','').split(',')],
    ROOT_URLCONF=__name__, TIME_ZONE='UTC', USE_TZ=True,
    TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','DIRS':[ROOT/'templates']}],
    MIDDLEWARE=[__name__+'.search_policy','django.middleware.security.SecurityMiddleware','django.middleware.common.CommonMiddleware'],
    DATA_UPLOAD_MAX_MEMORY_SIZE=4096, DATA_UPLOAD_MAX_NUMBER_FIELDS=8,
)
CONTEXT = dict(version=VERSION, explorers=EXPLORERS, btc_address=BTC_SUPPORT_ADDRESS)


COIN_LOGOS = ' '.join(sorted(p.name for p in (ROOT/'static/assets/pools').iterdir()
                             if p.suffix in ('.webp', '.png')))


ORIGIN = 'https://codefalcon.dev'
INDEXABLE = ('/', '/falconlink/', '/falconminer/', '/price.php')
ARCHIVE = {'PEP':'Pepecoin', 'SHIC':'Shibacoin', 'BC2':'Bitcoin II',
           'FIX':'Fixedcoin', 'BBLU':'Bitcoin Blu', 'NITO':'Nito'}


@require_safe
def robots(request):
    return HttpResponse(f'User-agent: *\nAllow: /\n\nSitemap: {ORIGIN}/sitemap.xml\n', content_type='text/plain')


@require_safe
def sitemap(request):
    entries = ''.join(f'<url><loc>{ORIGIN}{path}</loc></url>' for path in INDEXABLE)
    return HttpResponse('<?xml version="1.0" encoding="UTF-8"?>'
                        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                        + entries + '</urlset>', content_type='application/xml')


def rate_label(rate):
    if rate is None:
        return ''
    for prefix in ('', 'k', 'M', 'G', 'T', 'P', 'E'):
        if rate < 1000 or prefix == 'E':
            return f'{rate:.2f} {prefix}H/s'
        rate /= 1000


def landing_stats():
    # Use only the local collector's public snapshot; never call a node on page load.
    try:
        data = stats()
    except (OSError, ValueError, KeyError, TypeError):
        data = {}
    explorers = []
    for name, ticker, logo, url, accent in EXPLORERS:
        price = data.get('prices', {}).get(ticker)
        height = data.get(ticker)
        explorers.append((name, ticker, logo, url, accent,
                          f'{height:,}' if isinstance(height, int) else '',
                          f'${price:,.8f}' if price and price >= 1e-8 else '<$0.00000001' if price else ''))
    pools = []
    fresh = 'pools' in data and not data.get('poolsStale')
    for row in data.get('pools', []):
        coin = row['coin']
        if not re.fullmatch('[a-z0-9_-]{1,24}', coin):
            continue
        modes = [m for m,n in row.get('modeMiners', {}).items() if n>0]
        logo = row.get('logo') or ''
        image = ('/products/cache/'+logo if re.fullmatch(r'coin-[0-9a-f]{24}\.png',logo)
                 else f'https://pool.codefalcon.dev/logos/{coin}.png')
        rate = 'Syncing' if row.get('syncing') else 'Offline' if not row.get('online') else rate_label(row.get('rate'))
        pools.append(dict(row, image=image, mode=modes[0].lower() if len(modes)==1 else '',
                          speed=rate if fresh else '', active=fresh and row.get('online') and
                          not row.get('syncing') and bool(row.get('rate'))))
    friend = data.get('bc3pool', {})
    return dict(explorers=explorers, pools=pools, fresh=fresh, miners=data.get('minersOnline'),
                updated=int(data.get('poolsUpdated',0)),
                active=sum(bool(p['active']) for p in pools), friend_rate=rate_label(friend.get('rate')),
                friend_miners=friend.get('miners'), eire=data.get('eire', {}).get('coins', []))


def home(request):
    if request.method == 'POST':
        return HttpResponse(status=303,headers={'Location':request.get_full_path(),'Cache-Control':'no-store'})
    return render(request,'index.html',{**CONTEXT, **landing_stats(), 'coin_logos':COIN_LOGOS, 'slides':stories(len(EXPLORERS))})


@require_safe
@never_cache
def networks(request):
    try:
        data = stats()
    except (OSError,ValueError):
        return JsonResponse({},status=503)
    return JsonResponse(data)


@require_safe
@never_cache
def health(request):
    try:
        data = stats()
    except (OSError,ValueError):
        data = {}
    count = len(SITES.keys() & data.keys())
    ready = bool(data.get('pools')) and not data.get('poolsStale') and count>0
    return JsonResponse(dict(site='codefalcon.dev',version=VERSION,ok=ready,explorers=count,
                             pools=len(data.get('pools',[])),updated=data.get('poolsUpdated')),status=200 if ready else 503)


PATTERNS = {
    'BCH2': r'bitcoincashii:[ac-hj-np-z02-9]{42,112}',
    'BCH': r'bitcoincash:[ac-hj-np-z02-9]{42,112}',
    'AUR': r'aur1[ac-hj-np-z02-9]{11,86}|[A3][1-9A-HJ-NP-Za-km-z]{25,34}',
    'DOGE': r'[DA9][1-9A-HJ-NP-Za-km-z]{25,34}',
    'DORK': r'[D-E][1-9A-HJ-NP-Za-km-z]{25,34}',
    **dict.fromkeys(('BTC','BC3','XBTC'),r'bc1[ac-hj-np-z02-9]{11,87}'),
}


@require_POST
@never_cache
def balance(request):
    coin = request.POST.get('network','XBTC')
    address = request.POST.get('address','')
    legacy = coin not in ('DOGE','AUR','BCH2','DORK') and re.fullmatch('[13][1-9A-HJ-NP-Za-km-z]{25,34}',address)
    if coin not in PATTERNS or not (legacy or re.fullmatch(PATTERNS[coin],address)):
        return HttpResponse(status=400)
    confirmed = coin in ('BTC','DOGE')
    try:
        if confirmed and not stats().get('ready:'+coin):
            return HttpResponse(status=204)
        endpoint = 'address' if confirmed else 'balance'
        amount = get(coin,f'/api/v1/{endpoint}/{address}/')
        if confirmed or coin in ('BCH','AUR','BC3'):
            data = json.loads(amount)
            if confirmed and data.get('address') != address:
                raise ValueError
            units = data.get('confirmed_sats',data.get('confirmed_koinu')) if confirmed else data['balance_sats']
            if not re.fullmatch('[0-9]{1,32}',str(units)):
                raise ValueError
            whole, fraction = divmod(int(units),100000000)
            amount = f'{whole}.{fraction:08d}'
        if not re.fullmatch(r'[0-9]{1,24}(?:\.[0-9]{1,8})?',amount):
            raise ValueError
        return HttpResponse(amount,content_type='text/plain')
    except (requests.RequestException,OSError,ValueError,LookupError,TypeError,AttributeError):
        return HttpResponse(status=502)


def iso(ts):
    return datetime.fromtimestamp(ts,timezone.utc).isoformat()


@require_safe
def prices(request):
    raw = request.GET.get('days','30')
    days = max(1,min(1095,int(raw))) if re.fullmatch('[0-9]{1,5}',raw) else 30
    if 'data' not in request.GET:
        cards = [dict(ticker=k,name=v) for k,v in ARCHIVE.items()]
        if (ROOT/'prices.sqlite').is_file():
            try:
                with closing(sqlite3.connect(f'file:{ROOT}/prices.sqlite?mode=ro&immutable=1',uri=True)) as db:
                    for card in cards:
                        row = db.execute('SELECT ts,price FROM prices WHERE coin=? ORDER BY ts DESC LIMIT 1',
                                         (card['ticker'],)).fetchone()
                        if row:
                            card.update(date=datetime.fromtimestamp(row[0],timezone.utc).strftime('%d-%m-%Y'),
                                        price=f'${row[1]:.8f}')
            except sqlite3.Error:
                pass
        return render(request,'price.html',{'days':days,'cards':cards,'version':VERSION})
    ticker = request.GET.get('ticker','').strip().upper()
    if ticker not in ARCHIVE:
        return JsonResponse(dict(ok=False,error='unknown_ticker'),status=400)
    if not (ROOT/'prices.sqlite').is_file():
        return JsonResponse(dict(ok=False,error='archive_unavailable'),status=503)
    params = (ticker,int(time.time())-86400*days)
    with closing(sqlite3.connect(f'file:{ROOT}/prices.sqlite?mode=ro&immutable=1',uri=True)) as db:
        if request.GET.get('archive') == '1':
            last = db.execute('SELECT MAX(ts) FROM prices WHERE coin=?',(ticker,)).fetchone()[0]
            if last is not None:
                params = (ticker,last-86400*days)
        clause = ' FROM prices WHERE coin=? AND ts>=?'
        count = db.execute('SELECT count(*)'+clause,params).fetchone()[0]
        step = max(1,math.ceil(count/2000))
        rows = db.execute('SELECT ts,price'+clause+' ORDER BY ts',params)
        points = [dict(t=iso(ts),y=val) for i,(ts,val) in enumerate(rows) if i%step==0 or i==count-1]
    return JsonResponse(dict(ok=True,ticker=ticker,points=points))


@require_safe
def product_cache(request, filename):
    try:
        stream = (CACHE/filename).open('rb')
    except FileNotFoundError:
        raise Http404
    response = FileResponse(stream)
    response['Cache-Control'] = 'public, max-age=86400' if filename.endswith('.png') else 'no-cache'
    return response


urlpatterns = [
    path('robots.txt',robots),path('sitemap.xml',sitemap),
    path('api/home-event/',click),
    re_path(r'^products/cache/(?P<filename>coin-[0-9a-f]{24}\.png)$', product_cache),
    re_path(r'^products/cache/(?P<filename>falcon(?:miner|link)(?:-[0-9a-f]{16}\.png|\.json))$',product_cache),
    *[path(name+'/',TemplateView.as_view(template_name=name+'.html',extra_context={'version':VERSION}))
      for name in ('falconlink','falconminer')],
    path('',home),path('index.php',home),path('health/',health),
    path('api/stats/',networks),path('network-stats.php',networks),
    path('api/balance/',balance),path('xbtc-balance.php',balance),
    path('price.php',prices),
]
application = get_wsgi_application()
