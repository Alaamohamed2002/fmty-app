/* FMTY service worker.

   Two jobs: keep the app's own files available so it opens fast (and opens at all
   when the phone is offline), and never serve a stale page of data. Pages and API
   answers always go to the network first; only the static files are cached.

   Bump CACHE_VERSION when the static files change. */
var CACHE_VERSION = 'fmty-v1';
var SHELL = [
  '/',
  '/static/styles.css',
  '/static/pwa/icon-192.png',
  '/static/pwa/icon-512.png'
];

self.addEventListener('install', function (event) {
  event.waitUntil(
    caches.open(CACHE_VERSION).then(function (cache) {
      return cache.addAll(SHELL).catch(function () { /* a missing file must not block install */ });
    }).then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.filter(function (k) { return k !== CACHE_VERSION; })
        .map(function (k) { return caches.delete(k); }));
    }).then(function () { return self.clients.claim(); })
  );
});

self.addEventListener('fetch', function (event) {
  var request = event.request;
  if (request.method !== 'GET') return;

  var url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  var isStatic = url.pathname.indexOf('/static/') === 0;
  var isPage = request.mode === 'navigate' || (request.headers.get('accept') || '').indexOf('text/html') === 0;

  if (isStatic) {
    // Static files: cache first, then network, and keep the copy fresh.
    event.respondWith(
      caches.match(request).then(function (hit) {
        if (hit) return hit;
        return fetch(request).then(function (response) {
          if (response && response.status === 200) {
            var copy = response.clone();
            caches.open(CACHE_VERSION).then(function (cache) { cache.put(request, copy); });
          }
          return response;
        }).catch(function () { return hit; });
      })
    );
    return;
  }

  if (isPage) {
    // Pages carry her data: network first, and only fall back to a cached copy offline.
    event.respondWith(
      fetch(request).then(function (response) {
        var copy = response.clone();
        caches.open(CACHE_VERSION).then(function (cache) { cache.put(request, copy); }).catch(function () {});
        return response;
      }).catch(function () {
        return caches.match(request).then(function (hit) {
          return hit || caches.match('/');
        });
      })
    );
  }
});
