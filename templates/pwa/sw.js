{% load static %}/* FMTY service worker, served from the site root so its scope is the whole app.

   Rules, in order of importance:
   - Only the app's own static files are cached. Pages, forms and JSON are never
     cached: they carry her account's data, and a cached copy could be shown to the
     next person who opens the phone.
   - A page request that cannot reach the network gets one generic offline page,
     never a remembered page.
   - Every cache from an older version is deleted on activate.

   The static URLs below carry ?v= with the file's size and modification time, so a
   changed file is a different URL and an old copy can never be served for it. The
   cache name is derived from those URLs, so a deploy starts from an empty cache and
   the previous one is deleted on activate. */
var CACHE_VERSION = '{{ cache_version }}';
var OFFLINE_URL = '/offline/';
var PRECACHE = [OFFLINE_URL, '{% static "styles.css" %}', '{% static "pwa/icon-192.png" %}'];

self.addEventListener('install', function (event) {
  event.waitUntil(
    caches.open(CACHE_VERSION)
      .then(function (cache) { return cache.addAll(PRECACHE); })
      .catch(function () { /* one missing file must not block the install */ })
      .then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.map(function (key) {
        if (key !== CACHE_VERSION) return caches.delete(key);
      }));
    }).then(function () { return self.clients.claim(); })
  );
});

function isStatic(url) {
  return url.pathname.indexOf('/static/') === 0;
}

self.addEventListener('fetch', function (event) {
  var request = event.request;
  if (request.method !== 'GET') return;

  var url;
  try { url = new URL(request.url); } catch (e) { return; }
  if (url.origin !== self.location.origin) return;

  if (isStatic(url)) {
    // The URL carries the file's version, so a cached copy is the right copy for that
    // URL. It is also refreshed in the background, so even an unversioned URL heals
    // on the next load instead of staying stale for good.
    event.respondWith(
      caches.match(request).then(function (hit) {
        if (hit) {
          fetch(request).then(function (response) {
            if (response && response.status === 200 && response.type === 'basic') {
              caches.open(CACHE_VERSION).then(function (cache) { cache.put(request, response.clone()); });
            }
          }).catch(function () {});
          return hit;
        }
        return fetch(request).then(function (response) {
          if (response && response.status === 200 && response.type === 'basic') {
            var copy = response.clone();
            caches.open(CACHE_VERSION).then(function (cache) { cache.put(request, copy); });
          }
          return response;
        });
      })
    );
    return;
  }

  // Everything else: network only. Nothing about her account is stored.
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request).catch(function () { return caches.match(OFFLINE_URL); })
    );
  }
});
