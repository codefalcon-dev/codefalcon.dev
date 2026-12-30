// Copyright (c) 2026 CodeFalcon
// SPDX-License-Identifier: MIT
const surge = document.querySelector('#surge');
const surgePorts = { BC3: 28929, FJAR: 28926, XBT: 28925, XBTC: 28927, ESF: 28928 };
const ports = { BC3: 28919, FJAR: 28916, XBT: 28915, XBTC: 28917, ESF: 28918 };
const coins = document.querySelectorAll('[data-coin]');
const merge = document.querySelector('#merge');
const dashboard = document.querySelector('#dashboard');
const hint = document.querySelector('#hint');
const optional = hint.textContent;

function preview(coin) {
  for (const button of coins) {
    button.setAttribute('aria-pressed', String(button.dataset.coin === coin));
  }
  const fjar = coin === 'FJAR', bc3 = coin === 'BC3';
  document.querySelector('#hardware').textContent = bc3 ? 'BC3Hash miner' : fjar ? 'SHA3-256T miner' : 'BLAKE2b ASIC';
  merge.disabled = bc3 || fjar || coin === 'ESF';
  if (merge.disabled) merge.checked = false;
  const chains = merge.checked ? [coin, 'ESF'] : [coin];
  hint.textContent = bc3 ? "Use FalconLink-Gateway v0.16.0 or newer with the BC3Hash library and a synced BitcoinIII node." : fjar ? "Use FalconLink-Gateway v0.14.3 or newer with a FJAR CashAddr or CodeQuantum address." : merge.disabled
    ? 'ESF is standalone here. Choose XBT or XBTC to add ESF as an auxiliary chain.'
    : merge.checked ? 'Use a separate synced ESF node and payout address. ESF follows the primary payout mode.' : optional;
  document.querySelector('#nodes').textContent = chains.join(' + ') + (merge.checked ? ' nodes' : ' node');
  document.querySelector('#template').textContent = merge.checked
    ? 'Your nodes build both block templates locally. Your miner stays on ' + coin + ' and its work also secures ESF.'
    : 'Your ' + coin + ' node builds the block template. FalconLink sends work to your miner.';
  document.querySelector('#ports').textContent = chains.map(c => c + ' :' + (surge.checked ? surgePorts[c] : ports[c])).join('  +  ');
  dashboard.href = 'https://pool.codefalcon.dev/?coin=' + coin.toLowerCase() + '&mode=falconlink' + (surge.checked ? '-surge' : '') + '#dashboard';
  dashboard.textContent = 'Open ' + coin + ' dashboard →';
}

for (const button of coins) button.addEventListener('click', () => preview(button.dataset.coin));
for (const option of [surge, merge]) option.addEventListener('change', () => preview(document.querySelector('[data-coin][aria-pressed=true]').dataset.coin));
// Preserve the selection from old links without tying the shared URL to a coin.
const url = new URL(location.href);
const requested = url.searchParams.get('coin')?.toUpperCase();
if (url.searchParams.has('coin')) {
  url.searchParams.delete('coin');
  history.replaceState(history.state, '', url);
}
preview(Object.hasOwn(ports, requested) ? requested : 'XBT');
