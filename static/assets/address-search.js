// Copyright (c) 2026 CodeFalcon
// SPDX-License-Identifier: MIT
import {displayBalance} from './amount.js?v=120';
import {countDestination} from './home-events.js?v=1';
import {confirmedBalance} from './confirmed-balance.js?v=2';
import {base58check, bech32, bech32m, decodeCashAddressFormat, encodeCashAddressFormat} from './address-codecs.js?v=2';

const versions = new Map([
  [0, 'legacy'], [5, 'legacy'], [56, 'PEP'], [22, 'doge-script'], [30, 'DOGE'], [31, 'DORK'],
  [23, 'AUR'], [76, 'XRO'], [75, 'XRO'], [51, 'ESF'], [50, 'ESF']
]);

const prefixes = new Map([['aur', 'AUR'], ['xro', 'XRO'], ['esf', 'ESF'], ['bc', 'segwit']]);

function identify(value) {
  const lower = value.toLowerCase();
  const separator = lower.lastIndexOf('1');
  if (prefixes.has(lower.slice(0, separator))) {
    const codec = lower[separator + 1] === 'q' ? bech32 : bech32m;
    const {prefix, words} = codec.decode(value);
    const size = codec.fromWords(words.slice(1)).length;
    if (words[0] > 16 || size < 2 || size > 40) return;
    if (words[0] === 0 && size !== 20 && size !== 32) return;
    return [prefixes.get(prefix), lower];
  }

  if (value.length > 35) {
    if (value !== lower && value !== value.toUpperCase()) return;
    for (const [prefix, network] of [['bitcoincash', 'BCH'], ['fjarcode', 'FJAR'], ['bitcoincashii', 'BCH2']]) {
      const address = lower.includes(':') ? lower : prefix + ':' + lower;
      const decoded = decodeCashAddressFormat(address);
      if (typeof decoded !== 'string' && decoded.prefix === prefix) return [network, address];
    }
    return;
  }

  const bytes = base58check.decode(value);
  if (bytes.length === 21 && versions.has(bytes[0])) return [versions.get(bytes[0]), value];
}

const form = document.querySelector('#address-search');
const input = form.querySelector('input');
const results = form.querySelector('#balances');
const icon = form.querySelector('.search-icon');
const logo = new Image();
const feedback = form.querySelector('[role=status]');
const explorers = new Map(Array.from(document.querySelectorAll('.card'), card =>
  [card.querySelector('[data-network]').dataset.network, card]
));

let lookup;
let destination, destinationTicker;

async function showBalance(network, address, output, request) {
  const card = explorers.get(network);
  const single = output === feedback;
  output.textContent = single ? 'Checking balance…' : 'Checking…';
  try {
    const signal = AbortSignal.any([request.signal, AbortSignal.timeout(6500)]);
    let amount;
    if (network === 'BTC' || network === 'DOGE') {
      amount = await confirmedBalance(network, address, signal);
    } else {
      const proxy = ['XBTC', 'BCH', 'AUR', 'BC3', 'BCH2', 'DORK'].includes(network);
      const url = proxy ? '/api/balance/' : new URL('/api/v1/balance/' + address + '/', card.href);
      const response = await fetch(url, {
        method: proxy ? 'POST' : 'GET',
        body: proxy ? new URLSearchParams({address, network}) : undefined,
        signal, cache: 'no-store', credentials: 'omit', referrerPolicy: 'no-referrer', redirect: 'error'
      });
      if (!response.ok) throw new Error('Balance unavailable');
      amount = (await response.text()).trim();
    }
    if (lookup !== request) return;
    if (!/^\d{1,24}(?:\.\d{1,8})?$/.test(amount)) throw new Error('Invalid balance');

    // Keep all eight decimal places precise even for large balances.
    const [whole, fraction = ''] = amount.split('.');
    const decimals = fraction.replace(/0+$/, '');
    const formatted = BigInt(whole).toLocaleString('en-US') + (decimals ? '.' + decimals : '');
    output.textContent = (single ? 'Balance: ' : '') + displayBalance(network, formatted);
    output.classList.remove('pending');
  } catch {
    if (lookup === request) output.textContent = 'Balance unavailable';
  }
}

function candidates([kind, address]) {
  if (kind === 'DOGE') return [['DOGE', address], ['DORK', address]];
  if (kind === 'doge-script') return [['DOGE', address], ['PEP', address]];
  if (kind === 'segwit') return [['BTC', address], ['XBT', address], ['XBTC', address], ['BC3', address]];
  if (kind !== 'legacy') return [[kind, address]];

  // Query the same legacy script using each Cash network's native address.
  const bytes = base58check.decode(address);
  const cash = prefix => encodeCashAddressFormat({
    prefix, payload: bytes.slice(1), version: bytes[0] === 0 ? 0 : 8
  }).address;
  const matches = [['BTC', address], ['BCH', cash('bitcoincash')], ['FJAR', cash('fjarcode')], ['XBT', address], ['XBTC', address]];
  if (bytes[0] === 5) matches.push(['AUR', address]);
  matches.push(['BC3', address], ['BCH2', cash('bitcoincashii')]);
  return matches;
}

function addressUrl(network, address) {
  return new URL('/address/' + address + '/', explorers.get(network).href);
}

function toggleResults(open) {
  results.hidden = !open || !results.childElementCount;
  form.querySelector('button').setAttribute('aria-expanded', String(!results.hidden));
}

function updateNetwork() {
  lookup?.abort();
  lookup = null;
  destination = null;
  results.replaceChildren();
  toggleResults(false);
  feedback.textContent = '';
  input.removeAttribute('aria-invalid');
  logo.remove();
  form.classList.remove('detected');
  form.style.removeProperty('--accent');

  const value = input.value.trim();
  if (value.length < 26) return;
  let matches;
  try {
    const match = identify(value);
    if (!match) return;
    matches = candidates(match);
  } catch {
    return; // Incomplete input or invalid checksum.
  }

  lookup = new AbortController();
  if (matches.length === 1) {
    const [network, address] = matches[0];
    const card = explorers.get(network);
    logo.src = card.querySelector('img').src;
    logo.alt = logo.title = card.querySelector('.ticker h3').textContent;
    icon.append(logo);
    form.style.setProperty('--accent', card.style.getPropertyValue('--accent'));
    form.classList.add('detected');
    destinationTicker = network;
    destination = addressUrl(network, address);
    showBalance(network, address, feedback, lookup);
    return;
  }

  for (const [network, address] of matches) {
    const card = explorers.get(network);
    const link = document.createElement('a');
    link.dataset.destination = 'explorer:' + network;
    link.href = addressUrl(network, address);
    link.title = 'Open ' + card.querySelector('.ticker h3').textContent + ' explorer';
    link.style.setProperty('--coin', card.style.getPropertyValue('--accent'));
    const amount = document.createElement('span');
    amount.className = 'amount pending';
    amount.setAttribute('aria-live', 'polite');
    link.append(card.querySelector('img').cloneNode(), network, amount, card.querySelector('svg').cloneNode(true));
    results.append(link);
    // XBT balances are snapshots, not live balances.
    if (network === 'XBT') {
      amount.classList.remove('pending');
      amount.textContent = 'Open explorer';
    } else {
      showBalance(network, address, amount, lookup);
    }
  }
  toggleResults(true);
}

input.addEventListener('input', updateNetwork);
input.addEventListener('click', () => toggleResults(true));
window.addEventListener('pageshow', updateNetwork);
document.addEventListener('pointerdown', event => {
  if (!form.contains(event.target)) toggleResults(false);
});
form.addEventListener('focusout', event => {
  if (event.relatedTarget && !form.contains(event.relatedTarget)) toggleResults(false);
});
form.addEventListener('keydown', event => {
  if (event.key === 'Escape' && !results.hidden) {
    toggleResults(false);
    input.focus();
  }
  if (!results.childElementCount || !['ArrowDown', 'ArrowUp'].includes(event.key)) return;
  event.preventDefault();
  toggleResults(true);
  const current = event.target.closest('a');
  if (event.key === 'ArrowDown') (current?.nextElementSibling || results.firstElementChild).focus();
  else (current?.previousElementSibling || input).focus();
});

form.addEventListener('submit', event => {
  event.preventDefault();
  if (destination) {
    countDestination('explorer:' + destinationTicker);
    location.assign(destination);
  } else if (results.childElementCount) {
    toggleResults(true);
    results.firstElementChild.focus();
  } else {
    feedback.textContent = 'Check the address. Supported: ' + [...explorers.keys()].join(', ') + '.';
    input.setAttribute('aria-invalid', 'true');
    input.focus();
  }
});
