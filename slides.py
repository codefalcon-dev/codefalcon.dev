# Copyright (c) 2026 CodeFalcon
# SPDX-License-Identifier: MIT
"""Homepage stories. The template derives navigation and slide numbers from this list."""
from typing import NamedTuple


class Slide(NamedTuple):
    scene: str
    tone: str
    title: str
    accent: str
    copy: str
    action: str
    href: str
    destination: str = ''


SLIDES = (
    Slide('pool', '#54f5ff', 'Mining', 'pool',
          'Choose your coin and payout mode. Follow your hashrate, accepted shares and blocks as you mine.',
          'Explore the pool', '#pool'),
    Slide('secure', '#adabff', 'Stratum', 'SV2 / SSL',
          'Two ways to encrypt mining traffic: SV1 over TLS or SV2 with Noise. Check which ports your coin and miner support.',
          'Compare protocols', 'https://pool.codefalcon.dev/stratum/', 'pool'),
    Slide('explorers', '#53f5b2', 'Signature', 'explorers',
          'From the latest block to a single output. Trace transactions and check wallet balances across {n} chains.',
          'Find an explorer', '#explorers'),
    Slide('gateway', '#54f5ff', 'SV1', 'FalconLink',
          'Keep your SV1 miner. Connect it to FalconLink on your local network and build blocks with your own node.',
          'Setup guide →', '/falconlink/', 'falconlink'),
    Slide('payment', '#53f5b2', 'Transaction', 'flow',
          'Open a transaction ID in an explorer. Follow the inputs and outputs, check the fee and watch confirmations build.',
          'Find an explorer', '#explorers'),
    Slide('gpu', '#c9a4ff', 'GPU', 'FalconMiner',
          'Mine FJAR or BC3 on NVIDIA GPUs. Select your cards and track accepted shares on Windows or Linux.',
          'Setup guide →', '/falconminer/', 'falconminer'),
    Slide('tides', '#57c8fc', 'SOLO', 'or TIDES',
          'SOLO pays the block finder. TIDES splits rewards by recent work across a rolling window that continues after each block.',
          'Mining modes', '#pool-modes'),
    Slide('wallet', '#53f5b2', 'Wallet', 'lookup',
          'Paste a public address to find matching networks and balances. Open an explorer to see the full transaction history.',
          'Search', '#address-search'),
    Slide('surge', '#ffc566', 'SURGE', 'rewards',
          'The finder earns 45%. The top two other wallets by work earn 20% and 12%. All wallets share 22% by work.',
          'Mining modes', '#pool-modes'),
    Slide('blocks', '#53f5b2', 'Block', 'details',
          'Choose a chain and open a block by height. See when it landed and inspect the transactions it contains.',
          'Find an explorer', '#explorers'),
    Slide('merged', '#b5a2ff', 'Merged', 'mining',
          'Mine LTC, DOGE and PEP with the same work. Supply one address per chain. Each chain pays independently.',
          'Mining modes', '#pool-modes'),
    Slide('software', '#c9a4ff', 'Mining', 'software',
          'Build blocks with your own node or put your GPU to work with our open-source mining tools.',
          'Meet the software', '#software'),
    Slide('latency', '#54f5ff', 'Pool', 'latency',
          'Follow live connections to Iceland. Compare Stratum and FalconLink round trips by country or test your browser.',
          'Pool latency', 'https://pool.codefalcon.dev/latency/', 'pool'),
    Slide('tangem', '#7ef4bd', 'Tangem', 'Wallet',
          'Looking for a hardware wallet? Explore Tangem and find the CodeFalcon promo code below.',
          'View offer', '#tangem'),
)


def stories(chain_count):
    return [slide._replace(copy=slide.copy.format(n=chain_count)) for slide in SLIDES]
