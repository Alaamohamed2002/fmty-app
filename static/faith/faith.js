/* الرسائل الدينية: the tabs, the mushaf she reads, and the links she saves.

   The text comes with the page from our own server (faith/data/quran.json), so opening
   a surah never waits on the internet.
*/
(function () {
  'use strict';
  var cfg = window.FMTY_FAITH || {};
  var CSRF = cfg.csrf || '';
  var surahs = [];
  try {
    var node = document.getElementById('surah-json');
    surahs = node ? JSON.parse(node.textContent) : [];
  } catch (e) { surahs = []; }

  function en() { return window.FMTY_I18N && window.FMTY_I18N.get() === 'en'; }
  function T(ar, other) { return en() ? other : ar; }
  function $(selector) { return document.querySelector(selector); }

  function esc(value) {
    return String(value === undefined || value === null ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function num(value) {
    var digits = ['٠', '١', '٢', '٣', '٤', '٥', '٦', '٧', '٨', '٩'];
    if (en()) return String(value);
    return String(value).replace(/\d/g, function (digit) { return digits[Number(digit)]; });
  }

  /* ---------- tabs ---------- */

  function showTab(name) {
    document.querySelectorAll('.tab').forEach(function (tab) {
      var on = tab.getAttribute('data-tab') === name;
      tab.classList.toggle('on', on);
      tab.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    document.querySelectorAll('.panel').forEach(function (panel) {
      panel.hidden = panel.id !== 'panel-' + name;
    });
    if (name === 'break') loadLinks();
  }

  /* Searching a surah has to work the way she types it: the bundled names carry their
     diacritics, and nobody types those on a phone. */
  function norm(value) {
    return String(value || '')
      .replace(/[\u064B-\u0652\u0670\u06D6-\u06ED]/g, '')
      .replace(/\u0640/g, '')
      .replace(/[\u0623\u0625\u0622]/g, '\u0627')
      .replace(/\u0649/g, '\u064A')
      .replace(/\u0629/g, '\u0647')
      .replace(/\s+/g, ' ')
      .trim()
      .toLowerCase();
  }

  /* ---------- the mushaf ---------- */

  function renderSurahList(filter) {
    var host = $('#surah-list');
    if (!host) return;
    var term = norm(filter);
    var rows = surahs.filter(function (surah) {
      if (!term) return true;
      return String(surah.number) === term || norm(surah.name).indexOf(term) !== -1 ||
        (surah.english || '').toLowerCase().indexOf(term) !== -1;
    });
    if (!rows.length) {
      host.innerHTML = '<p class="hint">' + T('مفيش سورة بالاسم ده.', 'No surah by that name.') + '</p>';
      return;
    }
    host.innerHTML = rows.map(function (surah) {
      return '<button class="surah" type="button" data-surah="' + surah.number + '">' +
        '<span class="surah-num">' + num(surah.number) + '</span>' +
        '<span class="surah-name" dir="auto">' + esc(surah.name) + '</span>' +
        '<small>' + num(surah.ayahs) + T(' آية', ' ayahs') + ' · ' +
        T(surah.type === 'Meccan' ? 'مكية' : 'مدنية', surah.type) + '</small>' +
        '</button>';
    }).join('');
  }

  function openSurah(number) {
    var host = $('#surah-view');
    var list = $('#ayahs');
    if (!host || !list) return;
    list.innerHTML = '<p class="hint">' + T('بنفتح السورة…', 'Opening the surah…') + '</p>';
    host.hidden = false;
    fetch(String(cfg.surahList).replace('/0/', '/' + number + '/'), { headers: { Accept: 'application/json' }, credentials: 'same-origin' })
      .then(function (response) { return response.json(); })
      .then(function (data) {
        var surah = data.surah;
        $('#surah-title').textContent = surah.name;
        $('#surah-meta').textContent = num(surah.ayahs.length) + T(' آية', ' ayahs');
        list.innerHTML = (surah.basmala
          ? '<p class="basmala" dir="auto">' + esc(surah.basmala) + '</p>' : '') +
          surah.ayahs.map(function (ayah) {
          return '<p class="ayah" dir="auto"><span class="ayah-n">' + num(ayah.n) + '</span>' + esc(ayah.t) + '</p>';
        }).join('');
        host.scrollIntoView({ behavior: 'smooth', block: 'start' });
      })
      .catch(function () {
        list.innerHTML = '<p class="hint">' + T('مش قادرين نفتح السورة دلوقتي.', 'We could not open the surah.') + '</p>';
      });
  }

  /* ---------- her break links ---------- */

  function linkHtml(link) {
    return '<div class="break-item"><a href="' + esc(link.url) + '" target="_blank" rel="noopener" dir="auto">' +
      esc(link.title) + '</a>' +
      '<button type="button" data-link="' + link.id + '" aria-label="' + T('امسحي اللينك', 'Delete this link') + '">×</button></div>';
  }

  function loadLinks() {
    var host = $('#break-list');
    if (!host || !cfg.breakList) return;
    fetch(cfg.breakList, { headers: { Accept: 'application/json' }, credentials: 'same-origin' })
      .then(function (response) { return response.json(); })
      .then(function (data) {
        var links = data.links || [];
        host.innerHTML = links.length ? links.map(linkHtml).join('')
          : '<p class="hint">' + T('لسه مفيش لينكات محفوظة.', 'No saved links yet.') + '</p>';
      })
      .catch(function () {});
  }

  function showError(message) {
    var node = $('#break-error');
    if (!node) return;
    node.textContent = message || '';
    node.hidden = !message;
  }

  function addLink() {
    var title = ($('#break-title') || {}).value || '';
    var url = ($('#break-url') || {}).value || '';
    showError('');
    fetch(cfg.breakAdd, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': CSRF, Accept: 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({ title: title.trim(), url: url.trim() })
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (!response.ok) throw new Error(data.message || T('حصلت مشكلة.', 'Something went wrong.'));
        return data;
      });
    }).then(function () {
      $('#break-title').value = '';
      $('#break-url').value = '';
      loadLinks();
    }).catch(function (error) { showError(error.message); });
  }

  function deleteLink(id) {
    fetch(String(cfg.breakDelete).replace('/0/', '/' + id + '/'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': CSRF, Accept: 'application/json' },
      credentials: 'same-origin',
      body: '{}'
    }).then(loadLinks).catch(function () {});
  }

  function boot() {
    renderSurahList('');
    var search = $('#surah-search');
    if (search) search.addEventListener('input', function () { renderSurahList(search.value); });

    var view = $('#view');
    if (view) {
      view.addEventListener('click', function (event) {
        var tab = event.target.closest('[data-tab]');
        if (tab) { showTab(tab.getAttribute('data-tab')); return; }
        var surah = event.target.closest('[data-surah]');
        if (surah) { openSurah(surah.getAttribute('data-surah')); return; }
        var remove = event.target.closest('[data-link]');
        if (remove) { deleteLink(remove.getAttribute('data-link')); }
      });
    }
    var close = $('#close-surah');
    if (close) close.addEventListener('click', function () { $('#surah-view').hidden = true; });
    var add = $('#break-add');
    if (add) add.addEventListener('click', addLink);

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
    document.addEventListener('fmty:lang', function () { renderSurahList(search ? search.value : ''); });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
