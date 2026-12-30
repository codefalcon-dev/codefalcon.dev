// Copyright (c) 2026 CodeFalcon
// SPDX-License-Identifier: MIT
(() => {
 const trigger = document.querySelector('.preview-open');
 const dialog = document.querySelector('.preview-dialog');
 const zoom = dialog.querySelector('.preview-zoom');
 const viewport = dialog.querySelector('.preview-scroll');
 const image = trigger.querySelector('img').cloneNode();
 image.removeAttribute('width');
 image.removeAttribute('height');
 zoom.append(image);
 trigger.addEventListener('click', () => {
  zoom.setAttribute('aria-pressed','false');
  dialog.showModal();
  viewport.scrollTo(0,0);
 });
 zoom.addEventListener('click', () => {
  zoom.setAttribute('aria-pressed', zoom.getAttribute('aria-pressed') !== 'true');
  viewport.scrollTo(0,0);
 });
 dialog.addEventListener('click', event => {
  if (event.target === dialog) dialog.close();
 });
})();

(async () => {
 const project = document.querySelector('[data-project]').dataset.project;
 const miner = project === 'falconminer';
 const repo = 'https://github.com/codefalcon-dev/' + (miner ? 'falconminer' : 'falconlink-gateway');
 try {
  const response = await fetch('/products/cache/'+project+'.json',{cache:'no-store'});
  if (!response.ok) return;
  const data = await response.json();
  if (!/^v\d+\.\d+\.\d+$/.test(data.version)) return;
  const version = document.getElementById('project-version');
  version.textContent = data.version+' ↗';
  version.href = repo+(miner ? '/releases/tag/' : '/tree/')+data.version;
  for (const link of document.querySelectorAll('[data-asset]')) {
   const file = data[link.dataset.asset];
   if (!file || !/^[\w.+-]+$/.test(file)) continue;
   link.href = repo+'/releases/download/'+data.version+'/'+file;
   link.hidden = false;
  }
  if (miner && data.hardware) document.getElementById('hardware-info').textContent = data.hardware;
  if (data.image && /^[a-z]+-[a-f0-9]{16}\.png$/.test(data.image)) {
   const next = new Image();
   next.src = '/products/cache/'+data.image;
   await next.decode();
   for (const img of document.querySelectorAll('.preview-open img,.preview-zoom img')) {
    img.src = next.src;
   }
  }
 } catch {
  // Keep the bundled screenshot and the GitHub release links when offline.
 }
})();
