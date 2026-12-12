/* The notifications page: the theme button, same as the other pages. */
(function () {
  'use strict';
  function $(selector) { return document.querySelector(selector); }
  function boot() {
    var root = document.documentElement;
    var themeButton = $('#theme-toggle');
    if (themeButton) {
      themeButton.addEventListener('click', function () {
        var next = root.dataset.theme === 'light' ? 'dark' : 'light';
        root.dataset.theme = next;
        var meta = $('#theme-color');
        if (meta) meta.setAttribute('content', next === 'light' ? '#f4f5f7' : '#0b0c10');
        try { localStorage.setItem('fmty-theme', next); } catch (e) {}
      });
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
