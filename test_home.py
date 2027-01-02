# Copyright (c) 2026 CodeFalcon
# SPDX-License-Identifier: MIT
import json
import os
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from django.test import Client

import network


class HomeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        root = Path(cls.tmp.name)
        (root/'secret').write_text('local-test-only')
        with patch.dict(os.environ, CREDENTIALS_DIRECTORY=str(root), STATE_DIRECTORY=str(root)):
            import app
        cls.app = app
        cls.client = Client(HTTP_HOST='localhost')

    def test_public_search_pages(self):
        import xml.etree.ElementTree as ET
        self.assertIn(b'Sitemap: https://codefalcon.dev/sitemap.xml', self.client.get('/robots.txt').content)
        urls = ET.fromstring(self.client.get('/sitemap.xml').content).findall('.//{*}loc')
        self.assertEqual(len(urls), 4)
        for node in urls:
            response = self.client.get(node.text.removeprefix('https://codefalcon.dev'))
            self.assertEqual(response.status_code, 200)
            self.assertNotIn('X-Robots-Tag', response)
            self.assertIn('rel="canonical" href="'+node.text+'"', response.content.decode())
        for path in ('/health/', '/api/stats/', '/price.php?data=1&ticker=BAD'):
            self.assertEqual(self.client.get(path)['X-Robots-Tag'], 'noindex')

    def test_server_rendered_directory(self):
        pool = dict(coin='btc', name='Bitcoin', algo='SHA256D', online=True,
                    rate=100e12, miners=2, modeMiners={'SOLO':2})
        sample = dict(BTC=982399, prices={'BTC':51000}, pools=[pool], minersOnline=2)
        with patch.object(self.app,'stats',return_value=sample):
            body = self.client.get('/').content.decode()
        for label in ('100.00 TH/s','2 miners','#982,399','$51,000.00000000','?coin=btc&amp;mode=solo'):
            self.assertIn(label,body)
        with patch.object(self.app,'stats',return_value=dict(pools=[pool],poolsStale=True)):
            self.assertNotIn('100.00 TH/s',self.client.get('/').content.decode())
        with patch.object(self.app,'stats',side_effect=OSError):
            self.assertEqual(self.client.get('/').status_code,200)

    def test_languages_and_card_order(self):
        assets = Path(__file__).parent / 'static' / 'assets'
        script = (assets / 'language.js').read_text()
        self.assertEqual(re.findall(r"\['([a-z]{2})','[a-z]{2}',", script),
                         'en is es de fr pt zh ru ja tr'.split())
        for flag in 'us is es de fr br cn ru jp tr'.split():
            self.assertTrue((assets / 'flags' / (flag + '.svg')).is_file())
        for lang in 'is es de fr pt zh ru ja tr'.split():
            labels = json.loads((assets / 'lang' / (lang + '.json')).read_text())
            for key in ('Friends', 'Buy me a beer', 'Mining pool', 'Mining software'):
                self.assertTrue(labels[key].strip())
        for url in ('/', '/falconlink/', '/falconminer/', '/price.php'):
            html = self.client.get(url).content.decode()
            self.assertEqual(html.count('id="languages"'), 1)
            self.assertIn('/assets/language.js', html)
        home = self.client.get('/').content.decode()
        self.assertLess(home.index('id="support"'), home.index('id="languages"'))
        self.assertLess(home.index('id="eire"'), home.index('id="bc3pool"'))

    def test_pages(self):
        for url, label in [('/', 'Signature'),('/falconlink/', 'Supported coins'),('/falconminer/', 'Connect your GPU')]:
            response = self.client.get(url)
            self.assertEqual(response.status_code,200)
            self.assertIn(label,response.content.decode())
        self.assertIn('v'+self.app.VERSION,self.client.get('/').content.decode())
        self.assertIn('['+self.app.VERSION+']',(self.app.ROOT/'CHANGELOG.md').read_text())

    def test_friends(self):
        html = self.client.get('/').content.decode()
        for domain in ('bc3pool.org', 'crypto-eire.com'):
            self.assertIn('https://' + domain + '/', html)
        self.assertEqual(network.friend_summary('bc3pool', {'total':{'hashrate':{'5m':1337}, 'miners':0}}, {}), {'miners':0,'rate':1337})

    def test_menu(self):
        from coin_sync import parse_menu
        source = 'const list=[{id:`one`,name:`Test`,symbol:`ABC`,algo:`A`,logo:`/coins/new.png`},{id:`two`,name:`Second`,symbol:`DEF`,algo:`B`}]'
        self.assertEqual([r['ticker'] for r in parse_menu(source, [])], ['ABC','DEF'])
        self.assertEqual(parse_menu(source, ['two'])[0]['url'], '/coins/new.png')
        self.assertEqual(len(parse_menu(source, ['one'])), 1)
        self.assertEqual(parse_menu(source, ['one','two']), [])
        self.assertEqual(len(parse_menu(source.replace('name:`Test`','name:`Test`,active:false'), [])), 1)
        with self.assertRaises(ValueError):
            parse_menu(source[:-1], [])

    def test_pool_guide(self):
        html = self.client.get('/').content.decode().split('id="pool"', 1)[1].split('</section>', 1)[0]
        for mode in ('SOLO', 'TIDES', 'SURGE', 'MERGED', 'FALCONLINK-TIDES', 'FALCONLINK-SOLO', 'FALCONLINK-SURGE'):
            self.assertEqual(html.count(f'data-mode="{mode}"'), 1)
        self.assertIn('Direct payouts', html)
        self.assertIn('Older DATUM', html)

    def test_home_sections(self):
        html = self.client.get('/').content.decode()
        for section in ('pool', 'explorers', 'software', 'tangem'):
            self.assertEqual(html.count(f'id="{section}"'), 1)
            self.assertGreaterEqual(html.count(f'href="#{section}"'), 2)
            self.assertTrue((self.app.ROOT / 'static/assets' / f'scene-{section}.svg').is_file())
        for project in ('falconlink', 'falconminer'):
            self.assertIn(f'data-tool="{project}"', html)
            self.assertIn(f'href="/{project}/"', html)
        self.assertEqual(html.count('data-destination="explorer:'), len(self.app.EXPLORERS))
        self.assertIn('data-destination="explorer:XBT" href="https://xbtexplorer.com/"', html)
        self.assertIn('data-destination="explorer:XBTC" href="https://xbtcexplorer.com/"', html)
        self.assertNotIn('pool-dialog', html)

    def test_support(self):
        modal = self.client.get("/").content.decode().split('id="donate-dialog"')[1].split("</dialog>")[0]
        addr = self.app.BTC_SUPPORT_ADDRESS
        self.assertIn(f"<code>{addr}</code>", modal)
        self.assertEqual(modal.count("<code>"), 1)
        self.assertTrue((self.app.ROOT / "static/assets" / f"support-{addr}.svg").exists())
        self.assertIn("backup pool", modal)

    def test_retired_countdown(self):
        for url in ("/bch2.php", "/bch2_api.php"):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertIn(b"BCH2", self.client.get("/").content)

    def test_balance(self):
        with patch('app.get',return_value='{"balance_sats":1234}') as get:
            self.assertEqual(self.client.post('/api/balance/',dict(network='BTC',address='../')).status_code,400)
            get.assert_not_called()
            reply = self.client.post('/api/balance/',dict(network='BC3',address='bc1'+'q'*39))
            self.assertEqual(reply.content,b'0.00001234')

    def test_stale_stats(self):
        now = int(time.time())
        cache = Path(self.tmp.name)/'test.json'
        pool = dict(coin='btc',name='Bitcoin',algo='SHA256D',online=True,rate=12,miners=1)
        with patch.object(network,'STATE',cache):
            for age,status in [(0,200),(121,503),(86401,503)]:
                cache.write_text(json.dumps({'BTC':[now-age,1],'pools':[now-age,[pool]]}))
                self.assertEqual(self.client.get('/health/').status_code,status)
                data=self.client.get('/api/stats/').json()
                self.assertEqual('btcRate' in data,age==0)
                self.assertIn('pools',data)
                self.assertEqual('rate' in data['pools'][0],age<=120)

    def test_sv2_routes(self):
        frame = dict(coin='btc',name='Bitcoin',algo='SHA256D',now=time.time(),miners=2,rate=7,
                     connections=[dict(mining_mode='SOLO',stratum_version='SV1'),
                                  dict(mining_mode='SOLO',stratum_version='SV2'),
                                  dict(mining_mode='TIDES',stratum_version='SV1'),
                                  dict(mining_mode='MERGED',stratum_version='SV2',parent='btc',auxiliaries=['fb'])],
                     views={'TIDES':dict(miners=1,rate=3),'MERGED':dict(miners=0,rate=0)})
        aux = dict(frame,coin='fb',connections=frame['connections'][2:])
        primary,secondary=network.pools(dict(visible=['btc','fb'],frames=[frame,aux]))
        self.assertEqual(primary['sv2'],{'SOLO':[],'MERGED':['fb']})
        self.assertEqual(primary['miners'],3)
        self.assertEqual(secondary['sv2'],{})
        html=self.client.get('/').content.decode()
        self.assertIn('How to connect with SV2',html)
        self.assertIn('Standard Channels',html)
        self.assertLess(html.index('sv2-coin-label'),html.index('sv2-mode-label'))
        self.assertLess(html.index('sv2-mode-label'),html.index('id="sv2-open"'))

    def test_pool_modes(self):
        frame=dict(coin='btc',name='Bitcoin',algo='SHA256D',now=time.time(),miners=2,rate=7,
                   connections=[dict(mining_mode=m) for m in ['SOLO','SOLO','TIDES']],
                   views={'TIDES':dict(miners=1,rate=3)})
        batch=dict(visible=['btc'],frames=[frame])
        self.assertEqual(network.pools(batch)[0]['miners'],3)
        batch['visible'] = []
        self.assertEqual(network.pools(batch), [])
        batch['visible'] = ['new']
        batch['frames'] = [dict(frame,coin='new',name='New Coin')]
        self.assertEqual(network.pools(batch)[0]['name'], 'New Coin')
        batch['visible'].append('missing')
        with self.assertRaises(KeyError):
            network.pools(batch)

    def test_counter(self):
        import click_stats
        import sqlite3
        from contextlib import closing
        from ipaddress import ip_address
        with tempfile.TemporaryDirectory() as td, patch.object(click_stats,'DB',Path(td)/'c.db'):
            def event(name,**headers):
                return self.client.post('/api/home-event/',name,content_type='text/plain',
                                        HTTP_X_HOME_EVENT='1',**headers).status_code
            self.assertEqual(event('explorer:secret-address'),400)
            self.assertEqual(event('falconlink',HTTP_SEC_GPC='1'),204)
            self.assertFalse(click_stats.DB.exists())
            for name in ('home','falconlink','falconlink','falconminer','explorer:BTC','explorer:ESF'):
                self.assertEqual(event(name),204)
            with closing(sqlite3.connect(click_stats.DB)) as db:
                self.assertEqual(db.execute("select hits,visitors from totals where event='falconlink'").fetchone(),(2,1))
                self.assertEqual(db.execute("select hits,visitors from totals where event='explorers'").fetchone(),(2,1))
                click_stats.count('home',ip_address('192.0.2.1'),'2099-01-01')
                self.assertEqual(db.execute('select count(*) from seen').fetchone(),(1,))

class SlideTests(unittest.TestCase):
    def test_stories(self):
        from slides import stories
        from xml.etree import ElementTree
        assets=Path(__file__).parent/'static/assets'
        cards=stories(12)
        self.assertEqual(len({s.scene for s in cards}),14)
        for s in cards:
            ElementTree.parse(assets/('scene-'+s.scene+'.svg'))
            for lang in (assets/'lang').glob('*.json'):
                labels=json.loads(lang.read_text())
                self.assertIn(s.action,labels)
                self.assertIn(s.copy.replace('12 chains.', '{n} chains.'),labels)
