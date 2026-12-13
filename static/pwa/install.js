/* FMTY install prompt.

   Android/Chrome: the browser fires beforeinstallprompt once the app is installable;
   we keep that event and turn it into one small button in the header.
   iPhone/iPad Safari has no such event, so there we show a short instruction instead,
   because the only way to install there is Share → Add to Home Screen.

   Nothing is shown when the app is already running installed (display-mode: standalone). */
(function () {
  'use strict';

  var deferred = null;
  var button = null;

  function english() {
    return (document.documentElement.lang || 'ar').toLowerCase() === 'en';
  }

  function text(ar, en) {
    return english() ? en : ar;
  }

  function standalone() {
    return (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) ||
      window.navigator.standalone === true;
  }

  function isIos() {
    var ua = window.navigator.userAgent || '';
    return /iPad|iPhone|iPod/.test(ua) ||
      (window.navigator.platform === 'MacIntel' && window.navigator.maxTouchPoints > 1);
  }

  function makeButton(label) {
    var el = document.createElement('button');
    el.type = 'button';
    el.className = 'pwa-install';
    el.setAttribute('data-pwa-install', '');
    el.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
      'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M12 3v11m0 0 4-4m-4 4-4-4"/><path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/></svg>' +
      '<span></span>';
    el.querySelector('span').textContent = label;
    return el;
  }

  function place(el) {
    // The landing page keeps its buttons in .util; the app pages are a .bar header.
    var target = document.querySelector('.util') ||
      document.querySelector('header.bar, .bar') ||
      document.querySelector('header');
    if (target) {
      target.appendChild(el);
    } else {
      el.style.position = 'fixed';
      el.style.bottom = '18px';
      el.style.insetInlineStart = '18px';
      el.style.zIndex = '60';
      document.body.appendChild(el);
    }
  }

  function showInstallButton() {
    if (button || standalone()) return;
    button = makeButton(text('ثبّت التطبيق', 'Install app'));
    button.addEventListener('click', function () {
      if (!deferred) {
        alert(text('من قائمة المتصفح اختاري «إضافة إلى الشاشة الرئيسية».',
          'Use the browser menu and choose "Add to Home screen".'));
        return;
      }
      deferred.prompt();
      deferred.userChoice.then(function () { deferred = null; if (button) button.remove(); button = null; });
    });
    place(button);
  }

  function showIosHint() {
    if (button || standalone() || !isIos()) return;
    button = makeButton(text('ثبّت على الشاشة', 'Add to Home Screen'));
    button.addEventListener('click', function () {
      alert(text(
        'في سفاري: اضغطي زر المشاركة (المربع اللي فوقه سهم) ثم «إضافة إلى الشاشة الرئيسية».',
        'In Safari: tap Share (the square with the arrow), then "Add to Home Screen".'
      ));
    });
    place(button);
  }

  window.addEventListener('beforeinstallprompt', function (event) {
    event.preventDefault();
    deferred = event;
    showInstallButton();
  });

  window.addEventListener('appinstalled', function () {
    if (button) { button.remove(); button = null; }
    deferred = null;
  });

  if ('serviceWorker' in navigator) {
    window.addEventListener('load', function () {
      navigator.serviceWorker.register('/sw.js', { scope: '/' }).then(function (registration) {
        document.documentElement.setAttribute('data-sw-scope', registration.scope);
      }).catch(function (error) {
        // Say so instead of failing quietly: an install with no worker is not installable.
        document.documentElement.setAttribute('data-sw-error', String(error && error.name || error));
        if (window.console) console.warn('FMTY: service worker did not register', error);
      });
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    if (standalone()) return;
    // iOS never fires the event, so offer the instruction there after a moment.
    if (isIos()) setTimeout(showIosHint, 1500);
    document.addEventListener('fmty:lang', function () {
      if (!button) return;
      var span = button.querySelector('span');
      if (span) span.textContent = text('ثبّت التطبيق', 'Install app');
    });
  });
})();
