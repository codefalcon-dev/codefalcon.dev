// Copyright (c) 2026 CodeFalcon
// SPDX-License-Identifier: MIT
// Only send the predefined destination label, never the URL or search field.
export function countDestination(label) {
  if (navigator.doNotTrack === '1' || navigator.globalPrivacyControl) return;
  fetch('/api/home-event/', {
    method: 'POST', keepalive: true, credentials: 'omit', referrerPolicy: 'no-referrer',
    headers: {'X-Home-Event':'1'}, body: label
  }).catch(() => {});
}
function follow(event) {
  if (!event.isTrusted || (event.type === 'auxclick' && event.button !== 1)) return;
  const link = event.target.closest('a[data-destination]');
  if (link) countDestination(link.dataset.destination);
}
document.addEventListener('click', follow, true);
document.addEventListener('auxclick', follow, true);
if (document.prerendering) {
  document.addEventListener('prerenderingchange', () => countDestination('home'), {once:true});
} else countDestination('home');
