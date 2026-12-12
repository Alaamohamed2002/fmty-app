/* The bell in the header: a small dot when something is waiting, nothing more. */
(function () {
  'use strict';
  var cfg = window.FMTY_BELL || {};
  function boot() {
    var dot = document.getElementById('bell-dot');
    if (!dot || !cfg.count) return;
    fetch(cfg.count, { headers: { Accept: 'application/json' }, credentials: 'same-origin' })
      .then(function (response) { return response.json(); })
      .then(function (data) { dot.hidden = !data.unread; })
      .catch(function () {});
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
