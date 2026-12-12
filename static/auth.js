/* FMTY auth screens: theme, show/hide password, role note, strength line, inline checks.
   Used by the login/register card and by the password reset screens. The forms post to
   Django; the checks below are a fast first pass, and the server validates everything
   again. A server error comes back in the same field message. */
(function () {
  'use strict';
  var root = document.documentElement;
  var card = document.getElementById('card');
  var meta = document.getElementById('theme-color');

  function setTheme(t, persist) {
    root.dataset.theme = t;
    if (meta) meta.setAttribute('content', t === 'light' ? '#f4f5f7' : '#0b0c10');
    if (persist) { try { localStorage.setItem('fmty-theme', t); } catch (e) {} }
  }
  setTheme(root.dataset.theme, false);
  var themeBtn = document.getElementById('theme-toggle');
  if (themeBtn) themeBtn.addEventListener('click', function () {
    setTheme(root.dataset.theme === 'light' ? 'dark' : 'light', true);
  });

  /* the two faces of the login/register card: both stay in the page, so whatever was
     typed is kept while flipping */
  var faces = { login: document.getElementById('face-login'), register: document.getElementById('face-register') };
  var pages = document.querySelector('.pages');
  var hasCard = !!(card && faces.login && faces.register);
  var urls = hasCard ? { login: card.dataset.loginUrl, register: card.dataset.registerUrl } : {};

  function fit() {
    if (!hasCard) return;
    var face = faces[card.dataset.mode];
    if (pages && face) pages.style.height = face.offsetHeight + 'px';
  }
  function show(mode, push) {
    if (!hasCard) return;
    card.dataset.mode = mode;
    Object.keys(faces).forEach(function (k) {
      var on = k === mode;
      faces[k].setAttribute('aria-hidden', on ? 'false' : 'true');
      if (on) faces[k].removeAttribute('inert'); else faces[k].setAttribute('inert', '');
    });
    // The title follows the language the page is in, not the face it is showing.
    var en = document.documentElement.lang === 'en';
    document.title = 'FMTY — ' + (mode === 'login'
      ? (en ? 'Sign in' : 'دخول')
      : (en ? 'Create an account' : 'تسجيل'));
    if (push && urls[mode] && history.replaceState) history.replaceState(null, '', urls[mode]);
    fit();
    setTimeout(function () {
      var f = faces[mode].querySelector('input:not([type=radio])');
      if (f && !f.value) f.focus({ preventScroll: true });
    }, 320);
  }
  Array.prototype.forEach.call(document.querySelectorAll('[data-flip]'), function (a) {
    a.addEventListener('click', function (ev) {
      if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.button) return;
      ev.preventDefault();
      show(a.dataset.flip, true);
    });
  });
  if (hasCard) {
    show(card.dataset.mode, false);
    window.fitCard = fit;
    window.addEventListener('resize', fit);
    if (window.ResizeObserver) { var ro = new ResizeObserver(fit); ro.observe(faces.login); ro.observe(faces.register); }
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit);
  }

  /* show / hide password */
  Array.prototype.forEach.call(document.querySelectorAll('[data-eye]'), function (b) {
    b.addEventListener('click', function () {
      var i = b.parentNode.querySelector('input'), h = i.type === 'password';
      i.type = h ? 'text' : 'password';
      b.setAttribute('aria-label', h ? 'إخفاء الباسورد' : 'إظهار الباسورد');
    });
  });

  /* role note */
  var sub = document.getElementById('role-sub');
  var subs = { student: 'طالب — عشان نجهّزلك أدوات المذاكرة والمراجعة.', teacher: 'مدرس — عشان نجهّزلك أدوات الشرح والتحضير.' };
  Array.prototype.forEach.call(document.querySelectorAll('input[name=role]'), function (r) {
    r.addEventListener('change', function () { if (sub) sub.textContent = subs[r.value]; });
  });

  /* rules: each returns an error message, or '' when fine */
  var rules = {
    'l-email': function (v) { return !v ? 'اكتب إيميلك.' : (/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v) ? '' : 'الإيميل ده مش مظبوط، راجع الكتابة.'); },
    'l-pw': function (v) { return v ? '' : 'اكتب الباسورد.'; },
    'r-name': function (v) { return v.trim().length >= 2 ? '' : 'اكتب اسمك، حرفين على الأقل.'; },
    'r-email': function (v) { return !v ? 'اكتب إيميلك.' : (/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v) ? '' : 'الإيميل ده مش مظبوط، راجع الكتابة.'); },
    'r-pw': function (v) { return v.length >= 8 ? '' : 'الباسورد لازم يبقى ٨ حروف على الأقل.'; },
    'p-email': function (v) { return !v ? 'اكتب إيميلك.' : (/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v) ? '' : 'الإيميل ده مش مظبوط، راجع الكتابة.'); },
    'p-pw': function (v) { return v.length >= 8 ? '' : 'الباسورد لازم يبقى ٨ حروف على الأقل.'; },
    'p-pw2': function (v) {
      var first = document.getElementById('p-pw');
      if (!v) return 'اكتب الباسورد تاني.';
      return (first && v !== first.value) ? 'الباسوردين مش زي بعض.' : '';
    }
  };
  function check(input, force) {
    if (!rules[input.id]) return true;
    var field = input.closest('[data-field]');
    if (!field) return true;
    var msg = field.querySelector('.msg span:last-child');
    var e = rules[input.id](input.value);
    var touched = input.dataset.touched === '1' || force;
    field.classList.toggle('err', !!e && touched);
    field.classList.toggle('ok', !e && !!input.value);
    if (msg) msg.textContent = (e && touched) ? e : '';
    input.setAttribute('aria-invalid', (e && touched) ? 'true' : 'false');
    fit();
    return !e;
  }
  Object.keys(rules).forEach(function (id) {
    var i = document.getElementById(id);
    if (!i) return;
    i.addEventListener('input', function () {
      if (i.dataset.touched === '1' || i.value.length > 2) i.dataset.touched = '1';
      check(i);
      if (id === 'r-pw' || id === 'p-pw') strength(i.value);
    });
    i.addEventListener('blur', function () { if (i.value) i.dataset.touched = '1'; check(i); });
  });

  /* strength: length plus variety, shown as a thin gold line */
  var st = document.querySelector('[data-strength]');
  function strength(v) {
    if (!st) return;
    var s = 0;
    if (v.length >= 8) s++; if (v.length >= 12) s++;
    if (/[a-z]/.test(v) && /[A-Z]/.test(v)) s++;
    if (/\d/.test(v)) s++; if (/[^A-Za-z0-9]/.test(v)) s++;
    if (!v) s = 0; else if (v.length < 8) s = Math.min(s, 1);
    var pct = [0, 20, 40, 62, 82, 100][s], w = !v ? '—' : s <= 1 ? 'ضعيف' : s <= 3 ? 'متوسط' : 'قوي';
    st.querySelector('.fill').style.width = pct + '%';
    st.querySelector('b').textContent = w;
  }

  /* submit: block only when a check fails; otherwise let the form post to Django */
  function wire(formId) {
    var f = document.getElementById(formId);
    if (!f) return;
    f.addEventListener('submit', function (ev) {
      var ok = true, first = null;
      Array.prototype.forEach.call(f.querySelectorAll('[data-field] input'), function (i) {
        i.dataset.touched = '1';
        if (!check(i, true)) { ok = false; first = first || i; }
      });
      if (!ok) {
        ev.preventDefault();
        if (first) first.focus();
      }
    });
  }
  wire('login-form'); wire('reg-form'); wire('reset-form');
})();
