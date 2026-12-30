# Copyright (c) 2026 CodeFalcon
# SPDX-License-Identifier: MIT
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import coin_sync
import network


def png(color):
    output = io.BytesIO()
    Image.new('RGB', (32, 32), color).save(output, 'PNG')
    return output.getvalue()


class CatalogTest(unittest.TestCase):
    def test_logo_changes_and_failure(self):
        page = b'<script src="/assets/index-123.js"></script>'
        script = b'[{id:`test`,name:`Example`,symbol:`EX`,algo:`A`,logo:`/coins/test.png`}]'
        def refresh(data, old):
            with patch.object(coin_sync, 'download', side_effect=[(page,None), (script,None), (data,'tag')]):
                return coin_sync.sync_menu({'hidden_coins':[]}, old)

        with tempfile.TemporaryDirectory() as folder, patch.object(coin_sync,'CACHE', Path(folder)):
            first = refresh(png('red'), {})
            second = refresh(png('blue'), first)
            self.assertNotEqual(first['items'][0]['logo'], second['items'][0]['logo'])
            for data in (None, b'bad image'):
                self.assertEqual(refresh(data, second)['items'][0]['logo'], second['items'][0]['logo'])

    def test_cached_catalog_survives_outage(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(network, 'STATE', Path(folder)/'state'):
            menu = dict(coins=['EX'], items=[dict(ticker='EX', name='Example', url='private')])
            network.STATE.write_text(json.dumps({'eire':[1,menu]}))
            with patch.object(network,'SITES',{}), patch.object(network,'get',return_value='{"frames":[],"visible":[]}'), \
                    patch.object(network, 'friend_fetch', side_effect=ValueError), patch('builtins.print'):
                network.collect()
            cached = network.stats()['eire']
            self.assertEqual(cached['coins'], ['EX'])
            self.assertNotIn('url', cached['items'][0])

    def test_local_logo_update(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(coin_sync,'CACHE', Path(folder)), \
                patch.dict('os.environ', CF_POOL_LOGOS=folder):
            logos = []
            for color in ('red', 'blue'):
                (Path(folder)/'example.png').write_bytes(png(color))
                rows = [dict(coin='example')]
                coin_sync.pool_logos(rows, [])
                logos.append(rows[0]['logo'])
            self.assertNotEqual(*logos)
