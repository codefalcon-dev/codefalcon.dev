// Copyright (c) 2026 CodeFalcon
// SPDX-License-Identifier: MIT
import {displayBalance} from './amount.js?v=120';
import {confirmedBalance} from "/assets/confirmed-balance.js?v=2";
const clock = document.querySelector('time');
function updateClock() {
  clock.textContent = new Date().toISOString().slice(11, 19) + ' UTC';
}
updateClock();
setInterval(updateClock, 1000);

const usd = new Intl.NumberFormat('en-US', {
  style: 'currency', currency: 'USD', minimumFractionDigits: 8, maximumFractionDigits: 8
});
const readouts = document.querySelectorAll('[data-network]');
const units = ['H/s', 'kH/s', 'MH/s', 'GH/s', 'TH/s', 'PH/s', 'EH/s'];
function formatRate(rate) {
  let unit = 0;
  while (rate >= 1000 && unit < units.length - 1) {
    rate /= 1000;
    unit++;
  }
  return rate.toFixed(2) + ' ' + units[unit];
}

const poolList = document.querySelector('.pool-list');
const poolStatus = document.querySelector('#pool-status');
const poolLink = document.querySelector('#pool-link');
// Only show published coins, never a hard-coded fallback directory.
let directory = [];
let needsPoolRefresh = true;
let refreshing = false;
const coinColors = new Map([...readouts].map(el => [
  el.dataset.network.toLowerCase(), el.closest('.card').style.getPropertyValue('--accent')
]));
for (const [ticker,color] of Object.entries({
  dgb:'#51aaff',xec:'#55cfff',fb:'#ffad35',frio:'#68e3c7',ltc:'#94bbff',xbt:'#ffa42b'
})) coinColors.set(ticker,color);

function setPoolLogo(logo, coin, cached) {
  logo.onerror = () => {
    // Newly listed pools may not have a local thumbnail yet.
    logo.onerror = () => {
      logo.onerror = null;
      logo.src = '/assets/cf-neon.png';
    };
    logo.referrerPolicy = 'no-referrer';
    logo.src = new URL('/logos/' + coin + '.png', poolLink.href);
  };
  logo.src = cached ? '/products/cache/' + cached : '/assets/pools/' + coin + (['fb','xec','xbt'].includes(coin) ? '.png' : '.webp?v=2');
}

function poolHashrate(pool) {
  if (needsPoolRefresh || !pool) return '—';
  if (pool.syncing) return 'Syncing';
  if (!pool.online) return 'Offline';
  return Number.isFinite(pool.rate) ? formatRate(pool.rate) : '—';
}

const modeName = mode => mode === 'FALCONLINK-TIDES' ? 'FalconLink TIDES' : mode === 'FALCONLINK-SOLO' ? 'FalconLink SOLO' : mode === 'FALCONLINK-SURGE' ? 'FalconLink SURGE' : mode;
function activeModes(pool) {
  return needsPoolRefresh ? [] : Object.keys(pool?.modeMiners ?? {}).filter(mode => pool.modeMiners[mode] > 0);
}

const sv2Picker = document.querySelector('.sv2-picker');
const sv2Modes = [...sv2Picker.querySelectorAll('button')];
let sv2Coin = 'btc';
let sv2Mode = 'SOLO';

function renderSV2() {
  const pools = directory.filter(pool => sv2Modes.some(button => Array.isArray(pool.sv2?.[button.dataset.sv2])));
  sv2Picker.hidden = needsPoolRefresh || !pools.length;
  if (sv2Picker.hidden) return;
  const list = sv2Picker.querySelector('.sv2-coins');
  const key = JSON.stringify(pools.map(p => [p.coin, p.logo]));
  if (list.dataset.key !== key) {
    list.dataset.key = key;
    list.replaceChildren(...pools.map(({coin, logo:cached}) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.dataset.coin = coin;
      button.style.setProperty('--accent', coinColors.get(coin) || 'var(--cyan)');
      const logo = document.createElement('img');
      logo.alt = '';
      setPoolLogo(logo, coin, cached);
      button.append(logo, coin.toUpperCase());
      button.onclick = () => {
        sv2Coin = coin;
        sv2Mode = 'SOLO';
        renderSV2();
      };
      return button;
    }));
  }
  const selected = pools.find(pool => pool.coin === sv2Coin) || pools[0];
  sv2Coin = selected.coin;
  for (const button of list.children) button.setAttribute('aria-pressed', button.dataset.coin === sv2Coin);
  const options = sv2Modes.filter(button => {
    button.hidden = !Array.isArray(selected.sv2[button.dataset.sv2]);
    return !button.hidden;
  });
  if (!options.some(b => b.dataset.sv2 === sv2Mode)) sv2Mode = options[0].dataset.sv2;
  for (const button of sv2Modes) button.setAttribute('aria-pressed', button.dataset.sv2 === sv2Mode);
  const url = new URL(poolLink.href);
  url.searchParams.set('coin', sv2Coin);
  url.searchParams.set('mode', sv2Mode.toLowerCase());
  url.searchParams.set('protocol', 'sv2');
  document.querySelector('#sv2-open').href = url;
  const pair = [sv2Coin, ...selected.sv2[sv2Mode]].join(' + ').toUpperCase();
  const summary = document.querySelector('#sv2-selected');
  const text = pair + ' · ' + modeName(sv2Mode);
  if (summary.textContent !== text) summary.textContent = text;
}
for (const button of sv2Modes) button.addEventListener('click', () => {
  sv2Mode = button.dataset.sv2;
  renderSV2();
});

function renderPools(pools, stale = false, minersOnline = null) {
  needsPoolRefresh = stale || !Array.isArray(pools);
  if (Array.isArray(pools)) directory = pools;
  pools = directory;
  renderSV2();
  poolStatus.textContent = needsPoolRefresh
    ? 'Pool statistics unavailable · Select a coin to check its dashboard.'
    : pools.length ? pools.length + ' mining pools · Select a coin to open its dashboard.'
    : 'No mining pools currently listed.';
  // Update figures in place so keyboard focus survives a stats refresh.
  const key = pools.map(pool => pool.coin + ':' + (pool.logo || '')).join(',');
  if (poolList.dataset.coins !== key) {
    poolList.dataset.coins = key;
    poolList.replaceChildren(...pools.map(({coin, logo:cached}) => {
      const link = document.createElement('a');
      const url = new URL(poolLink.href);
      url.searchParams.set('coin', coin);
      link.style.setProperty('--accent',coinColors.get(coin) || 'var(--cyan)');
      link.href = url;
      link.target = '_blank';
      link.dataset.destination = 'pool';
      link.rel = 'noopener noreferrer';
      link.innerHTML = `
        <span class="pool-head"><img alt=""><span><b></b><small></small></span>
        </span>
        <span class="pool-algo"><span class="algorithm"></span><span class="modes"></span><svg aria-hidden="true"><use href="#arrow"/></svg></span>
        <span class="pool-metrics"><strong></strong><span></span></span>`;
      const logo = link.querySelector('img');
      setPoolLogo(logo, coin, cached);
      link.querySelector('b').textContent = coin.toUpperCase();
      return link;
    }));
  }
  document.querySelector('#miners').textContent = !needsPoolRefresh && Number.isInteger(minersOnline) ? minersOnline : '—';
  document.querySelector('#active').textContent = needsPoolRefresh ? '—' : pools.filter(p=>p.online && !p.syncing && p.rate>0).length;
  pools.forEach((pool, index) => {
    const {name, algo, online, miners} = pool;
    const link = poolList.children[index];
    link.title = name;
    link.toggleAttribute("data-idle", needsPoolRefresh || !online || !pool.rate);
    link.querySelector('small').textContent = name;
    const modes = activeModes(pool);
    const mode = modes.length === 1 ? modes[0] : null;
    const url = new URL(link.href);
    if (mode) url.searchParams.set('mode', mode.toLowerCase());
    else url.searchParams.delete('mode');
    link.href = url;
    link.querySelector('.algorithm').textContent = algo;
    const badges = modes.length ? modes : pool.modeMiners?.['FALCONLINK-TIDES'] !== undefined ? ['FALCONLINK-TIDES'] : [];
    link.querySelector('.modes').replaceChildren(...badges.map(key => {
      const badge = document.createElement('span');
      badge.dataset.mode = key;
      badge.textContent = modeName(key) + (modes.length>1 ? ' '+pool.modeMiners[key] : '');
      return badge;
    }));
    link.querySelector('.pool-metrics').hidden = needsPoolRefresh;
    link.querySelector('strong').textContent = poolHashrate(pool);
    link.querySelector('.pool-metrics span').textContent = !needsPoolRefresh && online && Number.isInteger(miners)
      ? miners + (miners === 1 ? ' miner' : ' miners') : '';
  });
}

async function refreshStats() {
  if (refreshing) return;
  refreshing = true;
  let stats = {};
  try {
    const response = await fetch('/api/stats/', {cache: 'no-store', signal: AbortSignal.timeout(8000)});
    if (response.ok) stats = await response.json() ?? {};
  } catch {
    // The explorer links remain usable without telemetry.
  } finally {
    refreshing = false;
  }
  if (Number.isFinite(stats.poolsUpdated)) poolList.dataset.updated = stats.poolsUpdated;
  if (!stats.prices && !Array.isArray(stats.pools) && poolList.childElementCount &&
      Math.abs(Date.now()/1000 - Number(poolList.dataset.updated)) <= 120) {
    const notice = document.querySelector('#service-notice');
    notice.hidden = false;
    notice.querySelector('span').textContent = 'Live data is temporarily unavailable.';
    return;
  }
  const missing = [];
  const unavailable = !Array.isArray(stats.pools) || stats.poolsStale;
  for (const element of readouts) {
    const network = element.dataset.network;
    const price = stats.prices?.[network];
    const height = stats[network];
    element.hidden = !Number.isSafeInteger(height);
    if (element.hidden) missing.push(network);
    element.querySelector('.price').textContent = Number.isFinite(price) && price > 0
      ? (price < 1e-8 ? '<$0.00000001' : usd.format(price)) : '';
    element.querySelector('.height').textContent = Number.isSafeInteger(height) ? '#' + height.toLocaleString('en-US') : '';
  }
  if (!Array.isArray(stats.pools) && !directory.length && poolList.childElementCount) {
    for (const metrics of poolList.querySelectorAll('.pool-metrics')) metrics.hidden = true;
  } else {
    renderPools(stats.pools, stats.poolsStale, stats.minersOnline);
  }
  document.querySelector('.metrics').hidden = unavailable;
  document.querySelector('#pool-coins').hidden = !poolList.childElementCount;
  const notice = document.querySelector('#service-notice');
  const messages = [];
  if (!stats.prices) messages.push('Live data is temporarily unavailable.');
  else {
    if (unavailable) messages.push('Pool statistics are temporarily unavailable.');
    if (missing.length) messages.push('Explorer data unavailable:', missing.join(', '));
  }
  notice.hidden = !messages.length;
  notice.querySelector('span').replaceChildren(...messages.map(text => {
    const span = document.createElement('span');
    span.textContent = text;
    return span;
  }));
  renderFriends(stats);
}
// Keep the server-rendered cards until fresh data is available.
const initialStats = refreshStats();
setInterval(() => {
  if (!document.hidden) refreshStats();
}, 30000);
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) refreshStats();
});

const dialog = document.querySelector('#donate-dialog');
async function loadDonationBalance(row, signal) {
  const ticker = row.querySelector('strong').textContent;
  const address = row.querySelector('code').textContent;
  const output = row.querySelector('small');
  output.removeAttribute('data-error');
  output.textContent = 'Checking balance…';
  try {
    const amount = await confirmedBalance(ticker, address, signal);
    if (!/^\d+(?:\.\d{1,8})?$/.test(amount)) throw new Error();
    const [integer, decimals = ''] = amount.split('.');
    const units = BigInt(integer + decimals.padEnd(8, '0'));
    const whole = (units / 100000000n).toLocaleString('en-US');
    const fraction = String(units % 100000000n).padStart(8, '0').replace(/0+$/, '');
    const display = whole + (fraction ? '.' + fraction : '');
    output.textContent = 'Balance: ' + displayBalance(ticker, display);
  } catch {
    if (signal.aborted && signal.reason?.name === 'AbortError') return;
    output.setAttribute('data-error', '');
    output.textContent = 'Balance unavailable';
  }
}

let balances;
function openDonations() {
  dialog.showModal();
  balances = new AbortController();
  const signal = AbortSignal.any([balances.signal, AbortSignal.timeout(8000)]);
  for (const row of dialog.querySelectorAll('.address')) loadDonationBalance(row, signal);
}
document.querySelector('#support').onclick = openDonations;
if (new URLSearchParams(location.search).get('donate') === '1') openDonations();
for (const modal of [dialog, document.querySelector('#zoom')]) {
  modal.onclick = event => {
    if (event.target !== modal) return;
    const rect = modal.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right ||
        event.clientY < rect.top || event.clientY > rect.bottom) modal.close();
  };
}
const feedback = dialog.querySelector('[role=status]');
dialog.onclose = () => {
  balances.abort();
  feedback.textContent = '';
};
for (const button of dialog.querySelectorAll('.address button')) {
  button.onclick = async () => {
    const address = dialog.querySelector('code');
    try {
      await navigator.clipboard.writeText(address.textContent);
      feedback.textContent = 'BTC address copied.';
    } catch {
      getSelection().selectAllChildren(address);
      feedback.textContent = 'Address selected. Copy it manually.';
    }
  };
}

const slides = [...document.querySelectorAll('.showcase article')];
const markers = [...document.querySelectorAll('.slide-progress i')];
const pause = document.querySelector('#pause');
const motion = matchMedia('(prefers-reduced-motion: reduce)');
let current = 0, paused = motion.matches, timer;
function schedule() {
  clearTimeout(timer);
  pause.textContent = paused ? '▶' : 'Ⅱ';
  pause.setAttribute('aria-label', paused ? 'Play slideshow' : 'Pause slideshow');
  if (!paused && !document.hidden && visible?.id === 'home') {
    timer = setTimeout(() => selectSlide((current+1)%slides.length), 7000);
  }
}
function selectSlide(index) {
  current = index;
  showcase.style.setProperty('--accent',slides[index].style.getPropertyValue('--tone'));
  slides.forEach((slide, i) => {
    slide.hidden = i !== index;
    markers[i].classList.toggle('current', i === index);
  });
  schedule();
}
function stepSlide(delta) {
  selectSlide((current + delta + slides.length) % slides.length);
}
document.querySelector('#previousSlide').onclick = () => stepSlide(-1);
document.querySelector('#nextSlide').onclick = () => stepSlide(1);
pause.onclick = () => { paused = !paused; schedule(); };
motion.onchange = () => { paused = motion.matches; schedule(); };
document.addEventListener('visibilitychange',schedule);
const showcase = document.querySelector('.showcase');
showcase.addEventListener('keydown', event => {
  if (!['ArrowLeft','ArrowRight'].includes(event.key)) return;
  event.preventDefault();
  const link = event.target.matches('a');
  stepSlide(event.key === 'ArrowLeft' ? -1 : 1);
  if (link) slides[current].querySelector('a').focus({preventScroll:true});
});
let touch;
showcase.addEventListener('touchstart', event => {
  touch = event.touches.length === 1 ? event.touches[0] : null;
}, {passive:true});
showcase.addEventListener('touchend', event => {
  if (!touch) return;
  const dx = event.changedTouches[0].clientX - touch.clientX;
  const dy = event.changedTouches[0].clientY - touch.clientY;
  touch = null;
  if (Math.abs(dx) > Math.max(48, 1.5 * Math.abs(dy))) stepSlide(dx < 0 ? 1 : -1);
}, {passive:true});
showcase.addEventListener('pointerenter', e=>{ if (e.pointerType==='mouse') clearTimeout(timer); });
showcase.addEventListener('pointerleave', schedule);
showcase.addEventListener('focusin',e=>{
  if (e.target.matches('a')) { paused=true; schedule(); }
});
const sections = [...document.querySelectorAll('main > section')];
const links = document.querySelectorAll('header nav a');
let visible;
function markSection() {
  const section = sections.filter(s=>s.getBoundingClientRect().top <= innerHeight*.38).pop();
  if (section === visible) return;
  visible = section;
  links.forEach(a=>{
    if (a.hash === '#'+section?.id) a.setAttribute('aria-current','location');
    else a.removeAttribute('aria-current');
  });
  schedule();
}
addEventListener('scroll',markSection,{passive:true});
addEventListener('resize',markSection);
markSection();

// The pool directory and product previews can grow after native fragment navigation.
function alignInitialSection() {
  const target = sections.find(section => '#'+section.id === location.hash);
  if (!target || performance.getEntriesByType('navigation')[0]?.type === 'back_forward') return;
  const controller = new AbortController();
  const {signal} = controller;
  const align = () => {
    if (signal.aborted || location.hash !== '#'+target.id) return;
    target.scrollIntoView({block:'start',behavior:'instant'});
    markSection();
  };
  const observer = new ResizeObserver(align);
  const stop = () => {
    controller.abort();
    observer.disconnect();
    clearTimeout(timeout);
  };
  const timeout = setTimeout(stop, 12000);
  for (const event of ['wheel','touchstart','pointerdown','keydown','hashchange','pagehide']) {
    addEventListener(event,stop,{signal,passive:true});
  }
  sections.slice(0,sections.indexOf(target)+1).forEach(section=>observer.observe(section));
  const loaded = document.readyState === 'complete' ? Promise.resolve()
    : new Promise(resolve=>addEventListener('load',resolve,{once:true}));
  Promise.allSettled([initialStats, document.fonts.ready, loaded]).then(()=>{
    requestAnimationFrame(()=>{align();stop()});
  });
}
alignInitialSection();

const zoom = document.querySelector('#zoom');
for (const tool of document.querySelectorAll('[data-tool]')) {
  const img = tool.querySelector('img');
  tool.querySelector('.preview').onclick = () => {
    zoom.querySelector('img').src = img.src;
    zoom.querySelector('img').alt = img.alt;
    zoom.showModal();
  };
  const project = tool.dataset.tool;
  const repo = tool.querySelector('.repo').href;
  async function syncRelease() {
    try {
      const response = await fetch('/products/cache/'+project+'.json',{cache:'no-cache',signal:AbortSignal.timeout(8000)});
      if (!response.ok) return;
      const data = await response.json();
      if (!/^v\d+\.\d+\.\d+$/.test(data.version)) return;
      const release = tool.querySelector('.release');
      release.textContent = data.version+' ↗';
      release.href = repo+(project==='falconlink'?'/tree/':'/releases/tag/')+data.version;
      for (const a of tool.querySelectorAll('[data-download]')) {
        const file = data[a.dataset.download];
        if (a.dataset.download==='source') a.href = repo+'/archive/refs/tags/'+data.version+'.zip';
        else if (file && /^[\w.+-]+$/.test(file)) a.href = repo+'/releases/download/'+data.version+'/'+file;
        else { a.hidden=true; a.removeAttribute('href'); continue; }
        a.hidden=false;
      }
      if (new RegExp('^'+project+'-[a-f0-9]{16}\\.png$').test(data.image)) {
        const next = new Image();
        next.src='/products/cache/'+data.image;
        await next.decode();
        img.src=next.src;
      }
    } catch { /* Keep working links and bundled previews while offline. */ }
  }
  syncRelease();
  setInterval(()=>{if (!document.hidden) syncRelease()}, 3600000);
  document.addEventListener('visibilitychange',()=>{if (!document.hidden) syncRelease()});
}

function renderFriends({bc3pool, eire}) {
  if (!document.querySelector("#friends")) return;
  document.querySelector('#bc3-rate').textContent = bc3pool ? formatRate(bc3pool.rate) : '—';
  document.querySelector('#bc3-miners').textContent = bc3pool?.miners ?? '—';
  if (!eire) return;
  const coins = eire.coins;
  const items = new Map(eire.items?.map(item => [item.ticker,item]));
  const stack = document.querySelector('#eire .coin-stack');
  const signature = JSON.stringify(eire);
  if (stack.dataset.coins === signature) return;
  stack.dataset.coins = signature;
  document.querySelector('#eire-coins').textContent = coins.length ? coins.join(' · ') : 'See pool for current listings';
  const logos = (stack.dataset.logos || '').split(' ');
  stack.replaceChildren(...coins.map(ticker => {
    const badge = document.createElement('span');
    const item = items.get(ticker);
    badge.title = item ? item.name + ' · ' + ticker : ticker;
    badge.textContent = ticker;
    const file = logos.find(name => name.split('.')[0] === ticker.toLowerCase());
    if (!item?.logo && !file) return badge;
    const img = document.createElement('img');
    img.alt = '';
    img.onload = () => badge.replaceChildren(img);
    img.src = item?.logo ? '/products/cache/' + item.logo : '/assets/pools/' + file;
    return badge;
  }));
}
