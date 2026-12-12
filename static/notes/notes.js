/* النوتس: her notebook.

   A list of her notes, each one openable and editable in place, and a new note she writes
   from scratch. A note that came from a لخصلي summary keeps the lesson name and the day it
   was saved, shown above the text.
*/
(function () {
  'use strict';
  var cfg = window.FMTY_NOTES || {};
  var CSRF = cfg.csrf || '';

  var ERR_EN = {
    title_required: 'A note needs a title.',
    title_long: 'That title is too long.',
    invalid_json: 'We could not read that request.',
    offline: 'We could not reach the server. Try again.'
  };

  var S = { notes: [], ready: false, open: null, editing: null, error: '' };

  function en() { return window.FMTY_I18N && window.FMTY_I18N.get() === 'en'; }
  function T(ar, other) { return en() ? other : ar; }
  function $(selector) { return document.querySelector(selector); }

  function esc(value) {
    return String(value === undefined || value === null ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function post(url, body) {
    return fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': CSRF, Accept: 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify(body || {})
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (!response.ok) {
          var message = (en() && ERR_EN[data.error]) || data.message || ERR_EN.offline;
          throw new Error(message);
        }
        return data;
      });
    });
  }

  function url(template, id) {
    return String(template || '').replace('/0/', '/' + id + '/');
  }

  function card(note) {
    var open = S.open === note.id;
    var editing = S.editing === note.id;
    var meta = note.source === 'summary'
      ? T('من ملخص: ', 'From a summary: ') + (note.lesson || note.title)
      : T('مكتوبة', 'Written');
    return '<article class="note-card' + (open ? ' open' : '') + '">' +
      '<button class="note-head" type="button" data-act="toggle" data-id="' + note.id + '">' +
      '<b dir="auto">' + esc(note.title) + '</b>' +
      '<small>' + esc(meta) + ' · <span dir="ltr">' + esc(note.updated) + '</span></small>' +
      '</button>' +
      (open
        ? (editing
          ? '<div class="editor">' +
            '<input class="range" type="text" id="edit-title" maxlength="160" dir="auto" value="' + esc(note.title) + '">' +
            '<textarea class="range" id="edit-body" rows="8" dir="auto">' + esc(note.body) + '</textarea>' +
            '<div class="row2">' +
            '<button class="btn" type="button" data-act="save" data-id="' + note.id + '">' + T('اتحفظ', 'Save') + '</button>' +
            '<button class="btn ghost" type="button" data-act="cancel" data-id="' + note.id + '">' + T('إلغاء', 'Cancel') + '</button>' +
            '</div></div>'
          : '<p class="note-body" dir="auto">' + (note.body ? esc(note.body) : T('(فاضية)', '(empty)')) + '</p>' +
            '<div class="row2">' +
            '<button class="btn ghost" type="button" data-act="edit" data-id="' + note.id + '">' + T('عدّل', 'Edit') + '</button>' +
            '<button class="btn ghost" type="button" data-act="delete" data-id="' + note.id + '">' + T('امسح', 'Delete') + '</button>' +
            '</div>')
        : '') +
      '</article>';
  }

  function draft() {
    return '<article class="note-card open">' +
      '<div class="editor">' +
      '<input class="range" type="text" id="new-title" maxlength="160" dir="auto" placeholder="' + T('عنوان النوتة', 'Note title') + '">' +
      '<textarea class="range" id="new-body" rows="8" dir="auto" placeholder="' + T('اكتبي اللي تحبيه', 'Write whatever you like') + '"></textarea>' +
      '<div class="row2">' +
      '<button class="btn" type="button" data-act="create">' + T('احفظي النوتة', 'Save the note') + '</button>' +
      '<button class="btn ghost" type="button" data-act="cancel-new">' + T('إلغاء', 'Cancel') + '</button>' +
      '</div></div></article>';
  }

  function render() {
    var host = $('#notes');
    if (!host) return;
    if (!S.ready) { host.innerHTML = '<p class="hint">' + T('بنحمّل النوتس…', 'Loading your notes…') + '</p>'; return; }
    var html = '';
    if (S.error) html += '<p class="err-line" dir="auto">' + esc(S.error) + '</p>';
    if (S.creating) html += draft();
    if (!S.notes.length && !S.creating) {
      html += '<div class="card empty-card"><p dir="auto">' +
        T('لسه مفيش نوتس. ابدأي واحدة، أو احفظي ملخص من «لخصلي».',
          'No notes yet. Start one, or save a summary from لخصلي.') + '</p></div>';
    }
    html += S.notes.map(card).join('');
    host.innerHTML = html;
  }

  function load() {
    return fetch(cfg.list, { headers: { Accept: 'application/json' }, credentials: 'same-origin' })
      .then(function (response) { return response.json(); })
      .then(function (data) { S.notes = data.notes || []; S.ready = true; render(); })
      .catch(function () { S.ready = true; S.error = ERR_EN.offline; render(); });
  }

  function create() {
    var title = ($('#new-title') || {}).value || '';
    var body = ($('#new-body') || {}).value || '';
    S.error = '';
    post(cfg.create, { title: title.trim(), body: body }).then(function () {
      S.creating = false;
      return load();
    }).catch(function (error) { S.error = error.message; render(); });
  }

  function save(id) {
    var title = ($('#edit-title') || {}).value || '';
    var body = ($('#edit-body') || {}).value || '';
    S.error = '';
    post(url(cfg.update, id), { title: title.trim(), body: body }).then(function () {
      S.editing = null;
      return load();
    }).catch(function (error) { S.error = error.message; render(); });
  }

  function remove(id) {
    var note = S.notes.filter(function (item) { return String(item.id) === String(id); })[0];
    var ask = T('نمسح «' + (note ? note.title : '') + '»؟', 'Delete “' + (note ? note.title : '') + '”?');
    if (!window.confirm(ask)) return;
    post(url(cfg.remove, id), {}).then(load).catch(function (error) { S.error = error.message; render(); });
  }

  function onClick(event) {
    var button = event.target.closest('[data-act]');
    if (!button) return;
    var act = button.getAttribute('data-act');
    var id = button.getAttribute('data-id');
    if (act === 'toggle') { S.open = S.open === Number(id) ? null : Number(id); S.editing = null; render(); return; }
    if (act === 'edit') { S.editing = Number(id); render(); return; }
    if (act === 'cancel') { S.editing = null; render(); return; }
    if (act === 'save') { save(id); return; }
    if (act === 'delete') { remove(id); return; }
    if (act === 'create') { create(); return; }
    if (act === 'cancel-new') { S.creating = false; render(); }
  }

  function boot() {
    var host = $('#view');
    if (host) host.addEventListener('click', onClick);
    var newButton = $('#new-note');
    if (newButton) {
      newButton.addEventListener('click', function () {
        S.creating = true;
        S.error = '';
        render();
        var field = $('#new-title');
        if (field) field.focus();
      });
    }
    document.addEventListener('fmty:lang', render);
    render();
    load();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
