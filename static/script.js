/* FMTY — theme switch, mobile menu, reveal on scroll. No dependencies. */
(function () {
  'use strict';

  var root = document.documentElement;
  var KEY = 'fmty-theme';
  var mq = window.matchMedia('(prefers-color-scheme: light)');
  var meta = document.getElementById('theme-color');
  var toggle = document.getElementById('theme-toggle');

  function stored() {
    try {
      var v = localStorage.getItem(KEY);
      return (v === 'light' || v === 'dark') ? v : null;
    } catch (e) { return null; }
  }

  function apply(theme, persist) {
    root.dataset.theme = theme;
    if (meta) meta.setAttribute('content', theme === 'light' ? '#fcfcfd' : '#131417');
    if (toggle) {
      toggle.setAttribute('aria-checked', theme === 'light' ? 'true' : 'false');
      toggle.setAttribute('aria-label', theme === 'light' ? 'الوضع الغامق' : 'الوضع الفاتح');
    }
    if (persist) { try { localStorage.setItem(KEY, theme); } catch (e) {} }
  }

  apply(stored() || (mq.matches ? 'light' : 'dark'), false);

  if (toggle) {
    toggle.addEventListener('click', function () {
      apply(root.dataset.theme === 'light' ? 'dark' : 'light', true);
    });
  }

  /* while the visitor has not picked a theme, follow the system setting */
  var onSystem = function (e) { if (!stored()) apply(e.matches ? 'light' : 'dark', false); };
  if (mq.addEventListener) mq.addEventListener('change', onSystem);
  else if (mq.addListener) mq.addListener(onSystem);

  /* mobile menu */
  var menuBtn = document.getElementById('menu-btn');
  var panel = document.getElementById('menu-panel');

  function closeMenu() {
    if (!panel || panel.hidden) return;
    panel.hidden = true;
    menuBtn.setAttribute('aria-expanded', 'false');
  }

  if (menuBtn && panel) {
    menuBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      var willOpen = panel.hidden;
      panel.hidden = !willOpen;
      menuBtn.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
    });
    panel.addEventListener('click', function (e) {
      if (e.target.closest('a')) closeMenu();
    });
    document.addEventListener('click', function (e) {
      if (!panel.hidden && !panel.contains(e.target) && e.target !== menuBtn) closeMenu();
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { closeMenu(); }
    });
    window.addEventListener('resize', function () {
      if (window.innerWidth > 680) closeMenu();
    });
  }

  /* reveal on scroll */
  var items = Array.prototype.slice.call(document.querySelectorAll('[data-reveal]'));
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  if (reduce || !('IntersectionObserver' in window)) {
    items.forEach(function (el) { el.classList.add('is-in'); });
  } else {
    items.forEach(function (el) {
      var parent = el.parentElement;
      if (!parent) return;
      var sibs = Array.prototype.filter.call(parent.children, function (c) {
        return c.hasAttribute('data-reveal');
      });
      var i = sibs.indexOf(el);
      if (i > 0) el.style.setProperty('--i', Math.min(i, 6));
    });
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) {
          en.target.classList.add('is-in');
          io.unobserve(en.target);
        }
      });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.12 });
    items.forEach(function (el) { io.observe(el); });
  }
})();
