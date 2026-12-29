import json
import math
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

import requests

from catalog import EXPLORERS

STATE = Path(os.getenv('STATE_DIRECTORY','/var/lib/cf-main').split(':')[0]) / 'networks.json'
SITES = {row[1]:urlsplit(row[3]).hostname for row in EXPLORERS}
ORIGINS = json.loads(Path(os.environ['CF_ORIGINS']).read_text()) if os.getenv('CF_ORIGINS') else {}


def get(coin, path):
    domain = 'pool.codefalcon.dev' if coin=='pool' else SITES[coin]
    settings = ORIGINS.get(coin,{})
    origin = settings.get('origin','https://'+domain)
    response = requests.get(origin+path, headers={'Host':settings.get('host',domain),'Accept':'application/json'},
                            timeout=(1.5, 12 if coin=='pool' else 4), allow_redirects=False)
    if response.status_code != 200:
        raise ValueError(response.status_code)
    return response.text.strip()


def pools(selected, batch):
    frames = {row['coin']:row for row in batch['frames']}
    if selected['coin'] != 'btc' or not batch['visible']:
        raise ValueError('incomplete dashboard')
    frames['btc'] = selected
    result = []
    for coin in dict.fromkeys(batch['visible']):
        frame = frames[coin]
        if time.time()-frame['now'] > 120 or not re.fullmatch('[a-z0-9_-]{1,24}',coin):
            raise ValueError('stale dashboard')
        modes = dict.fromkeys(c['mining_mode'] for c in frame['connections']
                              if c['mining_mode'] in ('SOLO','SURGE','TIDES','FALCONLINK','FALCONLINK-SURGE')
                              or (c['mining_mode']=='MERGED' and c.get('parent')==coin))
        if not modes:
            raise ValueError('missing modes')
        primary = 'SOLO' if 'SOLO' in modes else 'FALCONLINK'
        rate = 0
        for mode in modes:
            view = frame if mode==primary else frame['views'][mode]
            count, speed = view['miners'], float(view['rate'])
            if not isinstance(count,int) or count<0 or speed<0 or not math.isfinite(speed):
                raise ValueError('invalid metrics')
            modes[mode] = count
            rate += speed
        result.append(dict(coin=coin,name=frame['name'],algo=frame['algo'].upper(),
                           syncing=bool(frame.get('syncing')),online=bool(frame.get('online')),
                           rate=rate,miners=sum(modes.values()),modeMiners=modes))
    return result


FRIENDS = {'bc3pool':'https://bc3pool.org/api/pool.json', 'eire':'https://crypto-eire.com/public/settings'}


def friend_summary(key, data):
    if key == 'bc3pool':
        total = data['total']
        rate, miners = total['hashrate']['5m'], total['miners']
        if not (isinstance(miners, int) and miners >= 0 and math.isfinite(rate) and rate >= 0):
            raise ValueError('Invalid statistics')
        return dict(rate=rate, miners=miners)
    # The public menu uses its own catalog, not the /api/pools statistics rows.
    menu = 'knots xbtc 1175 btc bch bch2 frio kv5 bc2 xro bc3 fjar b0rg'.split()
    symbols = {'knots':'XBT', '1175':'ESF'}
    hidden = data['hidden_coins']
    if not isinstance(hidden, list) or not all(isinstance(c, str) for c in hidden):
        raise ValueError('Invalid hidden coins')
    return dict(menu=True, coins=[symbols.get(c, c.upper()) for c in menu if c not in hidden])



def friend_fetch(key):
    with requests.get(FRIENDS[key], timeout=(2, 3), allow_redirects=False, stream=True) as response:
        if response.status_code != 200:
            raise ValueError(response.status_code)
        body = bytearray()
        for chunk in response.iter_content(16384):
            body.extend(chunk)
            if len(body) > 512000:
                raise ValueError('Oversized pool response')
        return friend_summary(key, json.loads(body))


def collect():
    tasks = {c:(c,'/stats/' if c in ('FJAR','PEP','XRO','ESF','XBTC') else '/api/stats/') for c in SITES}
    tasks.update({'ready:'+c:(c,'/api/v1/status/') for c in ('DOGE','BTC')})
    tasks.update({page:('pool','/stats/?page='+page+'&coin=btc&history=0') for page in ('home','frames')})
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    now = int(time.time())
    def save(key,value):
        old[key] = [now,value]
    if 'eire' in old and not old['eire'][1].get('menu'):
        old.pop('eire')
        old.pop('attempt:eire', None)
    with ThreadPoolExecutor(16) as executor:
        pending = {key:executor.submit(get,*args) for key,args in tasks.items()}
        friends = {key: executor.submit(friend_fetch, key) for key in FRIENDS
                   if now - old.get('attempt:'+key, [0])[0] >= 300}
        data = {}
        for key,future in pending.items():
            try:
                value = json.loads(future.result())
                if key.startswith('ready:'):
                    save(key, value.get('address_index_ready') is True and not value.get('explorer_reindexing') and not value.get('initialblockdownload'))
                elif key in SITES:
                    height = value.get('blockcount') or value['best_height']
                    if isinstance(height,int) and height>0:
                        save(key,height)
                    price = float(value.get('last_price') or 0)
                    if price>0 and math.isfinite(price):
                        save('price:'+key,price)
                else:
                    data[key] = value
            except Exception as exc:
                print(key,type(exc).__name__,str(exc)[:80],flush=True)
        for key, future in friends.items():
            save('attempt:'+key, True)
            try:
                save(key, future.result())
            except Exception as exc:
                print(key, type(exc).__name__, flush=True)
    try:
        save('pools',pools(data['home'],data['frames']))
    except (LookupError,ValueError,TypeError) as exc:
        print('Pool snapshot unavailable:',exc,flush=True)
    tmp = STATE.with_suffix('.new')
    tmp.write_text(json.dumps(old,allow_nan=False))
    tmp.replace(STATE)


def stats():
    out = {'prices':{}}
    now = time.time()
    for key,(ts,value) in json.loads(STATE.read_text()).items():
        age = now-ts
        if key=='pools' and age<=86400:
            out.update(poolsUpdated=ts,poolCoins=[v['coin'] for v in value])
            if age>120:
                out['poolsStale']=True
                value=[{k:v[k] for k in ('coin','name','algo')} for v in value]
            else:
                out['minersOnline']=sum(v['miners'] for v in value)
                for v in value:
                    if v['coin']=='btc' and v['online']:
                        out['btcRate']=v['rate']
            out['pools']=value
        elif key in FRIENDS:
            if age <= 900:
                out[key] = value
        elif age<=120 and not key.startswith('attempt:'):
            if key.startswith('price:'):
                out['prices'][key[6:]]=value
            else:
                out[key]=value
    return out


if __name__=='__main__':
    collect()
