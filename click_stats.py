# Copyright (c) 2026 CodeFalcon
# SPDX-License-Identifier: MIT
"""First-party daily counters. No URLs, cookies, wallet strings or raw IPs in storage."""
import hmac
import ipaddress
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.http import HttpResponse
from django.views.decorators.http import require_POST
from catalog import EXPLORERS

DB = Path(os.getenv('CF_METRICS_DIR',os.getenv('STATE_DIRECTORY','/var/lib/cf-main').split(':')[0])) / 'clicks.sqlite'
EXPLORER_EVENTS = {'explorer:'+row[1] for row in EXPLORERS}
EVENTS = EXPLORER_EVENTS | {'home','falconlink','falconminer','pool'}


def count(event, address, day):
    key = hmac.digest(settings.SECRET_KEY.encode(), b'home:'+day.encode()+b':'+address.packed, 'sha256')[:16]
    with closing(sqlite3.connect(DB, timeout=.4)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        db.execute("""CREATE TABLE IF NOT EXISTS totals(
            day TEXT, event TEXT, hits INTEGER, visitors INTEGER, PRIMARY KEY(day,event))""")
        db.execute("""CREATE TABLE IF NOT EXISTS seen(
            day TEXT, event TEXT, visitor BLOB, PRIMARY KEY(day,event,visitor)) WITHOUT ROWID""")
        db.execute('DELETE FROM seen WHERE day<?',(day,))
        events = [event]
        if event in EXPLORER_EVENTS:
            events.append('explorers')
        for name in events:
            first = db.execute('INSERT OR IGNORE INTO seen VALUES(?,?,?)',(day,name,key)).rowcount
            db.execute("""INSERT INTO totals VALUES(?,?,1,?) ON CONFLICT(day,event)
                DO UPDATE SET hits=hits+1,visitors=visitors+excluded.visitors""",(day,name,first))


@require_POST
def click(request):
    if request.headers.get('DNT')=='1' or request.headers.get('Sec-GPC')=='1':
        return HttpResponse(status=204)
    if request.headers.get('X-Home-Event')!='1' or request.content_type!='text/plain':
        return HttpResponse(status=400)
    event = request.body.decode('ascii',errors='replace')
    if event not in EVENTS:
        return HttpResponse(status=400)
    try:
        source = request.META['REMOTE_ADDR']
        if ipaddress.ip_address(source).is_loopback:
            source = request.headers.get('X-Home-Client',source)
        count(event,ipaddress.ip_address(source),datetime.now(timezone.utc).date().isoformat())
    except (ValueError,sqlite3.Error):
        return HttpResponse(status=503)
    return HttpResponse(status=204)
