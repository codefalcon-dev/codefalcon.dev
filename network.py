# Copyright (c) 2026 CodeFalcon
# SPDX-License-Identifier: MIT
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
from coin_sync import pool_logos, sync_menu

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


def pools(batch):
    frames = {row['coin']:row for row in batch['frames']}
    if not isinstance(batch['visible'], list):
        raise ValueError('incomplete dashboard')
    result = []
    for coin in dict.fromkeys(batch['visible']):
        frame = frames[coin]
        if time.time()-frame['now'] > 120 or not re.fullmatch('[a-z0-9_-]{1,24}',coin):
            raise ValueError('stale dashboard')
        modes = dict.fromkeys(c['mining_mode'] for c in frame['connections']
                              if c['mining_mode'] in ('SOLO','SURGE','TIDES','FALCONLINK-TIDES','FALCONLINK-SOLO','FALCONLINK-SURGE')
                              or (c['mining_mode']=='MERGED' and c.get('parent')==coin))
        if not modes:
            raise ValueError('missing modes')
        # Auxiliary rows advertise the parent's endpoint, not a standalone pool.
        sv2 = {c['mining_mode']: [x for x in (c.get('auxiliaries') or []) if x in frames]
               for c in frame['connections']
               if c.get('stratum_version') == 'SV2' and c['mining_mode'] in modes
               and c['mining_mode'] in ('SOLO','TIDES','SURGE','MERGED')
               and (c['mining_mode'] != 'MERGED' or c.get('parent') == coin)}
        primary = 'SOLO' if 'SOLO' in modes else 'FALCONLINK-TIDES'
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
                           rate=rate,miners=sum(modes.values()),modeMiners=modes,sv2=sv2))
    return result


FRIENDS = {'bc3pool':'https://bc3pool.org/api/pool.json', 'eire':'https://crypto-eire.com/public/settings'}


def friend_summary(key, data, previous):
    if key == 'bc3pool':
        total = data['total']
        rate, miners = total['hashrate']['5m'], total['miners']
        if not (isinstance(miners, int) and miners >= 0 and math.isfinite(rate) and rate >= 0):
            raise ValueError('Invalid statistics')
        return dict(rate=rate, miners=miners)
    return sync_menu(data, previous)


def friend_fetch(key, previous):
    with requests.get(FRIENDS[key], timeout=(2, 3), allow_redirects=False, stream=True) as response:
        if response.status_code != 200:
            raise ValueError(response.status_code)
        body = bytearray()
        for chunk in response.iter_content(16384):
            body.extend(chunk)
            if len(body) > 512000:
                raise ValueError('Oversized pool response')
        return friend_summary(key, json.loads(body), previous)


def collect():
    tasks = {c:(c,'/stats/' if c in ('FJAR','PEP','XRO','ESF','XBTC','DORK') else '/api/stats/') for c in SITES}
    tasks.update({'ready:'+c:(c,'/api/v1/status/') for c in ('DOGE','BTC')})
    # Empty selection includes every published frame, even when BTC is disabled.
    tasks['frames'] = ('pool','/stats/?page=frames&coin=&history=0')
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    now = int(time.time())
    def save(key,value):
        old[key] = [now,value]
    if 'eire' in old and 'items' not in old['eire'][1]:
        old.pop('attempt:eire', None)
    with ThreadPoolExecutor(16) as executor:
        pending = {key:executor.submit(get,*args) for key,args in tasks.items()}
        friends = {key: executor.submit(friend_fetch, key, old.get(key, [0, {}])[1]) for key in FRIENDS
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
        rows = pools(data['frames'])
        pool_logos(rows, old.get('pools', [0, []])[1])
        save('pools', rows)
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
        if key=='pools':
            out.update(poolsUpdated=ts,poolCoins=[v['coin'] for v in value])
            if age>120:
                out['poolsStale']=True
                value=[{k:v[k] for k in ('coin','name','algo','logo') if k in v} for v in value]
            else:
                out['minersOnline']=sum(v['miners'] for v in value)
                for v in value:
                    if v['coin']=='btc' and v['online']:
                        out['btcRate']=v['rate']
            out['pools']=value
        elif key=='eire':
            out[key] = dict(coins=value['coins'], items=[
                {k:v[k] for k in ('ticker','name','logo') if k in v} for v in value.get('items', [])
            ])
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
