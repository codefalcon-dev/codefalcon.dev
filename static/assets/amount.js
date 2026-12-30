// Copyright (c) 2026 CodeFalcon
// SPDX-License-Identifier: MIT
// The numeric part is already formatted from integer units. Never round it again.
const signs = {BTC:'₿', DOGE:'Ð', PEP:'Ᵽ'};
export function displayBalance(ticker, amount) {
  return signs[ticker] ? signs[ticker] + amount : amount + ' ' + ticker;
}
