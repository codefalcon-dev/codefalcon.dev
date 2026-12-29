import json
import os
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
        coins = network.friend_summary('eire', {'hidden_coins':[]})['coins']
        self.assertEqual(coins, 'XBT XBTC ESF BTC BCH BCH2 FRIO KV5 BC2 XRO BC3 FJAR B0RG'.split())
        self.assertNotIn('ESF', network.friend_summary('eire', {'hidden_coins':['1175']})['coins'])
        self.assertEqual(network.friend_summary('bc3pool', {'total':{'hashrate':{'5m':1337}, 'miners':0}}), {'miners':0,'rate':1337})
        with self.assertRaises(ValueError):
            network.friend_summary('eire', {'hidden_coins':'invalid'})

    def test_pool_guide(self):
        html = self.client.get('/').content.decode().split('id="pool"', 1)[1].split('</section>', 1)[0]
        for mode in ('SOLO', 'TIDES', 'SURGE', 'MERGED', 'FALCONLINK', 'FALCONLINK-SURGE'):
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
                self.assertEqual('pools' in data,age<=86400)

    def test_pool_modes(self):
        frame=dict(coin='btc',name='Bitcoin',algo='SHA256D',now=time.time(),miners=2,rate=7,
                   connections=[dict(mining_mode=m) for m in ['SOLO','SOLO','TIDES']],
                   views={'TIDES':dict(miners=1,rate=3)})
        batch=dict(visible=['btc'],frames=[])
        self.assertEqual(network.pools(frame,batch)[0]['miners'],3)
        batch['visible'].append('missing')
        with self.assertRaises(KeyError):
            network.pools(frame,batch)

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
