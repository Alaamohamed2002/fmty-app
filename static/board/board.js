/* ترتيب المهام: her board.

   Four columns. The server decides which column a task belongs to (a task whose
   deadline has passed and that is still open is Overdue), so this file only draws
   what it gets and sends the changes back.
*/
(function () {
  'use strict';
  var cfg = window.FMTY_BOARD || {};
  var CSRF = cfg.csrf || '';
  var COLUMNS = ['high', 'medium', 'low', 'overdue'];

  var ERR_EN = {
    title_required: 'Give the task a name.',
    title_long: 'That name is too long (120 letters at most).',
    notes_long: 'That note is too long (400 letters at most).',
    bad_priority: 'Pick one of the three priorities.',
    bad_due: 'The date looks like this: 2026-12-31.',
    bad_minutes: 'A task length is between 5 minutes and 8 hours.',
    bad_time: 'Times look like 07:30.',
    invalid_json: 'We could not read that request.',
    login_required: 'Please sign in first.',
    offline: 'We could not reach the server. Try again.'
  };

  var S = { tasks: [], ready: false, editing: null, error: '', busy: false };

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

  function label(column) {
    return {
      high: T('أولوية عالية', 'High priority'),
      medium: T('أولوية متوسطة', 'Medium priority'),
      low: T('أولوية منخفضة', 'Low priority'),
      overdue: T('متأخرة', 'Overdue')
    }[column];
  }

  function emptyLine(column) {
    return {
      high: T('مفيش حاجة مستعجلة.', 'Nothing urgent.'),
      medium: T('مفيش حاجة متوسطة.', 'Nothing in the middle.'),
      low: T('مفيش حاجة خفيفة.', 'Nothing light.'),
      overdue: T('مفيش حاجة عدّى معادها.', 'Nothing overdue.')
    }[column];
  }

  function dueText(task) {
    if (!task.due) return '';
    return '<span class="t-due' + (task.overdue ? ' late' : '') + '">' +
      (task.overdue ? T('كانت ', 'was ') : '') + esc(task.due) + '</span>';
  }

  function cardHtml(task) {
    return '<div class="card-task' + (task.done ? ' done' : '') + '">' +
      '<b class="t-title" dir="auto">' + esc(task.title) + '</b>' +
      (task.notes ? '<small class="t-notes" dir="auto">' + esc(task.notes) + '</small>' : '') +
      '<div class="t-meta"><span class="t-due">' + num(task.minutes) + T(' دقيقة', ' min') + '</span>' + dueText(task) +
      '<span class="t-act">' +
      '<button type="button" class="' + (task.done ? 'ok' : '') + '" data-act="toggle" data-id="' + task.id + '">' +
      (task.done ? T('رجّعيها', 'Reopen') : T('خلصت', 'Done')) + '</button>' +
      '<button type="button" data-act="edit" data-id="' + task.id + '">' + T('عدّل', 'Edit') + '</button>' +
      '<button type="button" class="x" data-act="delete" data-id="' + task.id + '">' + T('امسحي', 'Delete') + '</button>' +
      '</span></div></div>';
  }

  function sheetHtml() {
    var task = S.editing === 'new' ? { title: '', notes: '', priority: 'medium', due: '', minutes: 30 } : (S.tasks.filter(function (item) {
      return String(item.id) === String(S.editing);
    })[0] || { title: '', notes: '', priority: 'medium', due: '', minutes: 30 });
    var options = ['high', 'medium', 'low'].map(function (value) {
      return '<label><input type="radio" name="priority" value="' + value + '"' +
        (task.priority === value ? ' checked' : '') + '>' + label(value) + '</label>';
    }).join('');
    return '<div class="sheet" role="dialog" aria-modal="true"><div class="card">' +
      '<p class="lbl">' + (S.editing === 'new' ? T('مهمة جديدة', 'New task') : T('عدّلي المهمة', 'Edit this task')) + '</p>' +
      (S.error ? '<p class="err-line" dir="auto">' + esc(S.error) + '</p>' : '') +
      '<label class="field"><span>' + T('اسم المهمة', 'Task name') + '</span>' +
      '<input class="range" type="text" id="f-title" maxlength="120" dir="auto" value="' + esc(task.title) + '"></label>' +
      '<label class="field"><span>' + T('ملاحظة (اختياري)', 'Note (optional)') + '</span>' +
      '<textarea class="range" id="f-notes" maxlength="400" dir="auto">' + esc(task.notes) + '</textarea></label>' +
      '<span class="field">' + T('الأولوية', 'Priority') + '<span class="pick">' + options + '</span></span>' +
      '<label class="field"><span>' + T('المدة بالدقايق', 'How long it takes (minutes)') + '</span>' +
      '<input class="range" type="number" inputmode="numeric" min="5" max="480" step="5" id="f-minutes" value="' + esc(task.minutes || 30) + '"></label>' +
      '<label class="field"><span>' + T('آخر ميعاد (اختياري)', 'Deadline (optional)') + '</span>' +
      '<input class="range" type="date" id="f-due" value="' + esc(task.due) + '"></label>' +
      '<button class="btn" type="button" data-act="save">' + T('اتحفظ', 'Save') + '</button>' +
      '<button class="alt" type="button" data-act="close">' + T('إلغاء', 'Cancel') + '</button>' +
      '</div></div>';
  }

  function render() {
    var host = $('#board');
    if (!host) return;
    if (!S.ready) {
      host.innerHTML = '<p class="hint">' + T('بنحمّل المهام…', 'Loading your tasks…') + '</p>';
      return;
    }
    var html = COLUMNS.map(function (column) {
      var rows = S.tasks.filter(function (task) { return task.column === column; });
      return '<section class="col ' + column + (rows.length ? '' : ' empty') + '">' +
        '<div class="col-head"><span class="dot"></span><b>' + label(column) + '</b>' +
        '<span class="count">' + num(rows.length) + '</span></div>' +
        (rows.length ? rows.map(cardHtml).join('') : '<p>' + emptyLine(column) + '</p>') +
        '</section>';
    }).join('');
    if (!S.tasks.length) {
      html = '<p class="hint">' + T('لسه مفيش مهام. ابدأي بمهمة واحدة.', 'No tasks yet. Start with one.') + '</p>' + html;
    }
    host.innerHTML = html + (S.editing !== null ? sheetHtml() : '');
  }

  function errorText(code, message) {
    if (en() && ERR_EN[code]) return ERR_EN[code];
    return message || ERR_EN.offline;
  }

  function send(url, body) {
    return fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': CSRF, Accept: 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify(body)
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (!response.ok) {
          var error = new Error(errorText(data.error, data.message));
          error.code = data.error;
          throw error;
        }
        return data;
      });
    });
  }

  function load() {
    return fetch(cfg.list, { headers: { Accept: 'application/json' }, credentials: 'same-origin' })
      .then(function (response) { return response.json(); })
      .then(function (data) {
        S.tasks = data.tasks || [];
        S.ready = true;
        render();
      })
      .catch(function () {
        S.ready = true;
        S.error = ERR_EN.offline;
        render();
      });
  }

  function findTask(id) {
    return S.tasks.filter(function (task) { return String(task.id) === String(id); })[0];
  }

  function save() {
    var title = ($('#f-title') || {}).value || '';
    var notes = ($('#f-notes') || {}).value || '';
    var due = ($('#f-due') || {}).value || '';
    var picked = document.querySelector('input[name="priority"]:checked');
    var minutes = Number(($('#f-minutes') || {}).value) || 30;
    var body = { title: title.trim(), notes: notes.trim(), due: due, minutes: minutes, priority: picked ? picked.value : 'medium' };
    var isNew = S.editing === 'new';
    var url = isNew ? cfg.create : cfg.update.replace(/0\/update\/$/, S.editing + '/update/');
    S.busy = true;
    send(url, body).then(function () {
      S.busy = false;
      S.editing = null;
      S.error = '';
      return load();
    }).catch(function (error) {
      S.busy = false;
      S.error = error.message;
      render();
    });
  }

  function toggle(id) {
    var task = findTask(id);
    if (!task) return;
    send(cfg.update.replace(/0\/update\/$/, id + '/update/'), { done: !task.done }).then(load).catch(function (error) {
      S.error = error.message;
      render();
    });
  }

  function remove(id) {
    var task = findTask(id);
    if (!task) return;
    var ask = T('نمسح «' + task.title + '»؟', 'Delete “' + task.title + '”?');
    if (!window.confirm(ask)) return;
    send(cfg.remove.replace(/0\/delete\/$/, id + '/delete/'), {}).then(load).catch(function (error) {
      S.error = error.message;
      render();
    });
  }

  function onClick(event) {
    var button = event.target.closest('[data-act]');
    if (!button) return;
    var act = button.getAttribute('data-act');
    var id = button.getAttribute('data-id');
    if (act === 'toggle') { toggle(id); return; }
    if (act === 'delete') { remove(id); return; }
    if (act === 'edit') { S.editing = id; S.error = ''; render(); return; }
    if (act === 'save') { save(); return; }
    if (act === 'close') { S.editing = null; S.error = ''; render(); }
  }

  function boot() {
    var host = $('#view');
    if (host) host.addEventListener('click', onClick);
    var newButton = $('#new-task');
    if (newButton) {
      newButton.addEventListener('click', function () {
        S.editing = 'new';
        S.error = '';
        render();
        var field = $('#f-title');
        if (field) field.focus();
      });
    }
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && S.editing !== null) { S.editing = null; S.error = ''; render(); }
    });
    render();
    load();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
