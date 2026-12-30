// Copyright (c) 2026 CodeFalcon
// SPDX-License-Identifier: MIT
// BTC and DOGE: prefer our indexed explorers, then try a public provider.
export async function confirmedBalance(network, address, signal) {
  const options = {signal, cache: 'no-store', credentials: 'omit', referrerPolicy: 'no-referrer', redirect: 'error'};
  try {
    const response = await fetch('/api/balance/', {
      ...options, method: 'POST', body: new URLSearchParams({network, address}),
      signal: AbortSignal.any([signal, AbortSignal.timeout(3000)])
    });
    if (response.status === 200) {
      const amount = (await response.text()).trim();
      if (/^\d{1,24}\.\d{8}$/.test(amount)) return amount;
    }
  } catch {
    // Don't start a second lookup after closing the dialog or changing the input.
    signal.throwIfAborted();
  }

  const doge = network === 'DOGE';
  const url = doge ? 'https://api.blockcypher.com/v1/doge/main/addrs/' + address + '/balance'
    : 'https://mempool.space/api/address/' + address;
  const response = await fetch(url, options);
  if (!response.ok) throw new Error('Balance unavailable');
  let units;
  if (doge) {
    // Koinu may exceed Number.MAX_SAFE_INTEGER.
    const raw = await response.text();
    units = raw.match(/"balance"\s*:\s*(\d+)\s*[,}]/)?.[1];
    if (!units || JSON.parse(raw).address !== address) throw new Error('Invalid DOGE balance');
  } else {
    const data = await response.json();
    const {funded_txo_sum, spent_txo_sum} = data.chain_stats;
    if (data.address !== address || !Number.isSafeInteger(funded_txo_sum) ||
        !Number.isSafeInteger(spent_txo_sum) || spent_txo_sum < 0 ||
        funded_txo_sum < spent_txo_sum) throw new Error('Invalid BTC balance');
    units = String(funded_txo_sum - spent_txo_sum);
  }
  const digits = units.padStart(9, '0');
  return digits.slice(0, -8) + '.' + digits.slice(-8);
}
