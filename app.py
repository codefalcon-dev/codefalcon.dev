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

from catalog import EXPLORERS, DONATIONS
from network import get, stats, SITES
from products import CACHE

ROOT = Path(__file__).resolve().parent
VERSION = (ROOT/'VERSION').read_text().strip()
settings.configure(
    SECRET_KEY=Path(os.environ['CREDENTIALS_DIRECTORY'],'secret').read_text().strip(),
    ALLOWED_HOSTS=['codefalcon.dev','www.codefalcon.dev','localhost','127.0.0.1',*os.getenv('CF_EXTRA_HOSTS','').split(',')],
    ROOT_URLCONF=__name__, TIME_ZONE='UTC', USE_TZ=True,
    TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','DIRS':[ROOT/'templates']}],
    MIDDLEWARE=['django.middleware.security.SecurityMiddleware','django.middleware.common.CommonMiddleware'],
    DATA_UPLOAD_MAX_MEMORY_SIZE=4096, DATA_UPLOAD_MAX_NUMBER_FIELDS=8,
)
CONTEXT = dict(version=VERSION, explorers=EXPLORERS, donations=DONATIONS, coins=('btc','fjar','xbtc'),
               waves=[(25+i*4,72+i*3,100-i*3,52+i*5,53+i*3,84-i*4) for i in range(18)])


def home(request):
    if request.method == 'POST':
        return HttpResponse(status=303,headers={'Location':request.get_full_path(),'Cache-Control':'no-store'})
    return render(request,'index.html',CONTEXT)


@require_safe
@never_cache
def networks(request):
    try:
        data = stats()
    except (OSError,ValueError):
        return JsonResponse({},status=503)
    data.pop('blocktime',None)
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
    **dict.fromkeys(('BTC','BC3','XBTC'),r'bc1[ac-hj-np-z02-9]{11,87}'),
}


@require_POST
@never_cache
def balance(request):
    coin = request.POST.get('network','XBTC')
    address = request.POST.get('address','')
    legacy = coin not in ('DOGE','AUR','BCH2') and re.fullmatch('[13][1-9A-HJ-NP-Za-km-z]{25,34}',address)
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
        return render(request,'price.html',{'days':days})
    ticker = request.GET.get('ticker','').strip().upper()
    if ticker not in ('PEP','SHIC','BC2','FIX','BBLU','NITO'):
        return JsonResponse(dict(ok=False,error='unknown_ticker'),status=400)
    if not (ROOT/'prices.sqlite').is_file():
        return JsonResponse(dict(ok=False,error='archive_unavailable'),status=503)
    params = (ticker,int(time.time())-86400*days)
    with closing(sqlite3.connect(f'file:{ROOT}/prices.sqlite?mode=ro&immutable=1',uri=True)) as db:
        clause = ' FROM prices WHERE coin=? AND ts>=?'
        count = db.execute('SELECT count(*)'+clause,params).fetchone()[0]
        step = max(1,math.ceil(count/2000))
        rows = db.execute('SELECT ts,price'+clause+' ORDER BY ts',params)
        points = [dict(t=iso(ts),y=val) for i,(ts,val) in enumerate(rows) if i%step==0 or i==count-1]
    return JsonResponse(dict(ok=True,ticker=ticker,points=points))


@require_safe
def countdown(request):
    raw = request.GET.get('target','53200')
    target = int(raw) if re.fullmatch('[0-9]{1,9}',raw) else 53200
    try:
        data = stats()
        height,avg = data['BCH2'],data['blocktime']
    except (KeyError,OSError,ValueError):
        return JsonResponse(dict(ok=False),status=503)
    left = target-height
    seconds = round(max(0,left)*avg)
    now = int(time.time())
    eta = now+seconds
    return JsonResponse(dict(ok=True,coin='BCH2 / Bitcoin Cash II',current_height=height,
        target_height=target,remaining_blocks=left,remaining_blocks_clamped=max(0,left),
        avg_block_time_s=avg,eta_seconds=seconds,eta_unix=eta,eta_iso_utc=iso(eta),
        eta_human=f'{seconds//86400}d {seconds//3600%24}h',status='reached' if left<=0 else 'counting',
        _ts=iso(now),_cached_at=now))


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
    re_path(r'^products/cache/(?P<filename>falcon(?:miner|link)(?:-[0-9a-f]{16}\.png|\.json))$',product_cache),
    *[path(name+'/',TemplateView.as_view(template_name=name+'.html',extra_context={'version':VERSION}))
      for name in ('falconlink','falconminer')],
    path('',home),path('index.php',home),path('health/',health),
    path('api/stats/',networks),path('network-stats.php',networks),
    path('api/balance/',balance),path('xbtc-balance.php',balance),
    path('bch2.php',lambda request:render(request,'bch2.html')),path('bch2_api.php',countdown),
    path('price.php',prices),
]
application = get_wsgi_application()
