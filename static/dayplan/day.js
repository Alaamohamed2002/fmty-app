/* FMTY خطة اليوم: her tasks, placed inside the free windows she sets.

   Her tasks are the same list the board shows, so a task written here is the same task
   there, and marking one done on the board takes it out of the day. The server lays the
   day out; this file collects her free windows, keeps her task rows in step with the
   shared list, shows the plan, and lets her edit any block and lay it out again.
*/
(function () {
  'use strict';
  var cfg = window.FMTY_DAY || {};
  var CSRF = cfg.csrf || '';
  var STORE = 'fmty-day-windows-v1';

  var ERR_EN = {
    bad_window: 'Add at least one free window of 15 minutes or more.',
    tasks_required: 'Write at least one task first.',
    too_many_tasks: 'That is more tasks than one day holds (20 at most).',
    bad_task: 'Every task needs a name and a length between 5 minutes and 8 hours.',
    bad_minutes: 'A task length is between 5 minutes and 8 hours.',
    bad_time: 'Times look like 07:30.',
    title_required: 'Give the task a name.',
    invalid_json: 'We could not read that request.',
    login_required: 'Please sign in first.'
  };

  var S = {
    windows: [{ start: '07:00', end: '09:00' }, { start: '21:00', end: '23:00' }],
    tasks: [],
    plan: null,
    busy: false,
    error: '',
    editing: null,
    ready: false
  };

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

  function toMinutes(value) {
    var parts = String(value || '0:0').split(':');
    return (Number(parts[0]) || 0) * 60 + (Number(parts[1]) || 0);
  }

  function errorText(data) {
    if (en() && ERR_EN[data.error]) return ERR_EN[data.error];
    return data.message || T('حصلت مشكلة، جرّبي تاني.', 'Something went wrong. Try again.');
  }

  function post(url, body) {
    return fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': CSRF, Accept: 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify(body || {})
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (!response.ok) throw new Error(errorText(data));
        return data;
      });
    });
  }

  function url(template, id) {
    return String(template || '').replace('/0/', '/' + id + '/');
  }

  /* ---------- her free windows ---------- */

  function windowsHtml() {
    return S.windows.map(function (window, index) {
      return '<div class="win-row">' +
        '<label class="field"><span>' + T('من', 'From') + '</span>' +
        '<input class="range" type="time" data-window="' + index + '" data-part="start" value="' + esc(window.start) + '"></label>' +
        '<label class="field"><span>' + T('لحد', 'To') + '</span>' +
        '<input class="range" type="time" data-window="' + index + '" data-part="end" value="' + esc(window.end) + '"></label>' +
        '<button class="row-x" type="button" data-act="remove-window" data-index="' + index + '" aria-label="' + T('امسحي وقت الفراغ', 'Remove this window') + '">×</button>' +
        '</div>';
    }).join('');
  }

  /* ---------- her tasks, the same rows the board shows ---------- */

  function tasksHtml() {
    if (!S.tasks.length) {
      return '<p class="hint note">' + T('لسه مفيش مهام. زوّدي مهمة، أو اكتبيها في «ترتيب المهام» وهتلاقيها هنا.',
        'No tasks yet. Add one here, or write it on the board and it shows up here.') + '</p>';
    }
    return S.tasks.map(function (task, index) {
      var pinned = Boolean(task.fixed);
      return '<div class="task-row">' +
        '<label class="field"><span>' + T('المهمة', 'Task') + '</span>' +
        '<input class="range" type="text" maxlength="120" dir="auto" data-task="' + index + '" data-part="title" value="' + esc(task.title) + '"></label>' +
        '<label class="field"><span>' + T('دقايق', 'Minutes') + '</span>' +
        '<input class="range" type="number" inputmode="numeric" min="5" max="480" step="5" data-task="' + index + '" data-part="minutes" value="' + esc(task.minutes) + '"></label>' +
        '<button class="row-x" type="button" data-act="remove-task" data-index="' + index + '" aria-label="' + T('امسحي المهمة', 'Delete this task') + '">×</button>' +
        '<span class="fixed"><label><input type="checkbox" data-task="' + index + '" data-part="pinned"' + (pinned ? ' checked' : '') + '>' +
        T('وقتها ثابت', 'Fixed time') + '</label>' +
        (pinned ? '<input class="range" type="time" data-task="' + index + '" data-part="fixed" value="' + esc(task.fixed) + '">' : '') +
        '</span>' +
        '</div>';
    }).join('');
  }

  function totals() {
    var windowMinutes = S.windows.reduce(function (sum, window) {
      var start = toMinutes(window.start), end = toMinutes(window.end);
      if (end <= start) end += 24 * 60;
      return sum + Math.max(0, end - start);
    }, 0);
    var taskMinutes = S.tasks.reduce(function (sum, task) { return sum + (Number(task.minutes) || 0); }, 0);
    var windowNode = $('#window-total');
    if (windowNode) windowNode.textContent = num(windowMinutes) + T(' دقيقة فراغ', ' free minutes');
    var taskNode = $('#task-total');
    if (taskNode) taskNode.textContent = num(taskMinutes) + T(' دقيقة مهام', ' minutes of tasks');
  }

  function renderInputs() {
    var windows = $('#windows');
    var tasks = $('#tasks');
    if (windows) windows.innerHTML = windowsHtml();
    if (tasks) tasks.innerHTML = tasksHtml();
    totals();
  }

  /* ---------- keeping her saved day and her tasks ---------- */

  var windowTimer = null;

  function saveWindows() {
    try {
      localStorage.setItem(STORE, JSON.stringify({ windows: S.windows }));
    } catch (e) {}
    if (!cfg.save) return;
    clearTimeout(windowTimer);
    windowTimer = setTimeout(function () {
      post(cfg.save, { windows: S.windows }).catch(function () {});
    }, 600);
  }

  function loadWindows() {
    try {
      var raw = localStorage.getItem(STORE);
      if (!raw) return;
      var data = JSON.parse(raw);
      if (data && Array.isArray(data.windows) && data.windows.length) S.windows = data.windows;
    } catch (e) {}
  }

  function loadTasks() {
    if (!cfg.taskList) return Promise.resolve();
    return fetch(cfg.taskList, { headers: { Accept: 'application/json' }, credentials: 'same-origin' })
      .then(function (response) { return response.json(); })
      .then(function (data) {
        S.tasks = (data.tasks || []).filter(function (task) { return !task.done; }).map(function (task) {
          return { id: task.id, title: task.title, minutes: task.minutes, fixed: task.fixed };
        });
        S.ready = true;
        renderInputs();
      })
      .catch(function () { S.ready = true; renderInputs(); });
  }

  /* A row with no id is a draft: it becomes a real task the moment it has a name. */
  function saveTask(index) {
    var task = S.tasks[index];
    if (!task) return Promise.resolve();
    // One save per row at a time: without this guard, a keystroke and a "lay out the
    // day" click arriving together would create the same task twice.
    if (task.pending) return task.pending;
    var title = String(task.title || '').trim();
    if (!title) return Promise.resolve();
    var body = { title: title, minutes: Number(task.minutes) || 30, fixed: task.fixed || '' };
    var call = (task.id ? post(url(cfg.taskUpdate, task.id), body) : post(cfg.taskCreate, body))
      .then(function (data) {
        var saved = data.task;
        task.id = saved.id;
        task.title = saved.title;
        task.minutes = saved.minutes;
        task.fixed = saved.fixed;
        task.dirty = false;
        task.pending = null;
        renderInputs();
        return saved;
      })
      .catch(function (error) {
        task.pending = null;
        S.error = error.message;
        renderPlan();
      });
    task.pending = call;
    return call;
  }

  function deleteTask(index) {
    var task = S.tasks[index];
    if (!task) return Promise.resolve();
    var ask = T('نمسح «' + task.title + '» من كل حتة؟', 'Delete “' + task.title + '” everywhere?');
    if (task.id && !window.confirm(ask)) return Promise.resolve();
    var call = task.id ? post(url(cfg.taskDelete, task.id), {}) : Promise.resolve();
    return call.then(function () {
      S.tasks.splice(index, 1);
      renderInputs();
      if (S.tasks.length) build();
      else { S.plan = null; renderPlan(); }
    }).catch(function (error) {
      S.error = error.message;
      renderPlan();
    });
  }

  /* ---------- the plan ---------- */

  function blockHtml(block, index) {
    if (block.kind === 'break') {
      return '<div class="block break"><time>' + esc(block.start) + '–' + esc(block.end) + '</time>' +
        '<div><b>' + T('راحة قصيرة', 'Short break') + '</b><small>' + num(block.minutes) + T(' دقيقة', ' min') + '</small></div></div>';
    }
    return '<div class="block"><time>' + esc(block.start) + '–' + esc(block.end) + '</time>' +
      '<div><b dir="auto">' + esc(block.title) + '</b><small>' + num(block.minutes) + T(' دقيقة', ' min') + '</small>' +
      '<button class="edit" type="button" data-act="edit-block" data-index="' + index + '">' + T('عدّل', 'Edit') + '</button>' +
      '</div></div>';
  }

  function planHtml() {
    var plan = S.plan;
    var out = ['<p class="lbl">' + T('الخطة', 'The plan') + '</p>'];
    plan.windows.forEach(function (window) {
      var blocks = plan.blocks.filter(function (block) {
        var start = toMinutes(block.start);
        return start >= toMinutes(window.start) && start < toMinutes(window.end);
      });
      out.push('<div class="win-label">' + T('وقت فراغ: ', 'Free: ') + esc(window.start) + ' – ' + esc(window.end) + '</div>');
      if (!blocks.length) {
        out.push('<p class="gap">' + T('مفيش حاجة اتحطت في الوقت ده.', 'Nothing was placed in this window.') + '</p>');
      }
      blocks.forEach(function (block) {
        out.push(blockHtml(block, plan.blocks.indexOf(block)));
      });
    });
    if (plan.unscheduled && plan.unscheduled.length) {
      out.push('<p class="warn">' + T('الحاجات دي مش دخلت في وقت فراغك: ', 'These did not fit your free time: ') +
        plan.unscheduled.map(function (item) { return esc(item.title) + ' (' + num(item.minutes) + T(' د', ' min') + ')'; }).join('، ') +
        '</p>');
    }
    out.push('<p class="summary">' + num(plan.busy_minutes) + T(' دقيقة مشغولة · ', ' busy minutes · ') +
      num(plan.free_minutes) + T(' دقيقة فاضلة', ' minutes left') + '</p>');
    return '<div class="plan-day">' + out.join('') + '</div>';
  }

  function renderPlan() {
    var host = $('#plan-result');
    if (!host) return;
    if (S.busy) {
      host.innerHTML = '<div class="load"><span class="spin"></span>' + T('برتّب اليوم…', 'Laying out the day…') + '</div>';
      return;
    }
    if (S.error) {
      host.innerHTML = '<div class="card empty-card"><p dir="auto">' + esc(S.error) + '</p></div>';
      return;
    }
    if (!S.plan) { host.innerHTML = ''; return; }
    host.innerHTML = planHtml() + (S.editing !== null ? editSheet() : '');
  }

  function editSheet() {
    var block = S.plan.blocks[S.editing];
    if (!block) return '';
    return '<div class="sheet" role="dialog" aria-modal="true"><div class="card">' +
      '<p class="lbl">' + T('عدّلي البلوك', 'Edit this block') + '</p>' +
      '<label class="field"><span>' + T('الاسم', 'Name') + '</span>' +
      '<input class="range" type="text" id="edit-title" maxlength="120" dir="auto" value="' + esc(block.title) + '"></label>' +
      '<label class="field" style="margin-top:8px"><span>' + T('المدة بالدقايق', 'Minutes') + '</span>' +
      '<input class="range" type="number" inputmode="numeric" min="5" max="480" step="5" id="edit-minutes" value="' + esc(block.minutes) + '"></label>' +
      '<p class="hint">' + T('التعديل هنا بيغيّر المهمة نفسها، فهتلاقيه في «ترتيب المهام» كمان.',
        'Editing here changes the task itself, so it shows on the board too.') + '</p>' +
      '<button class="btn" type="button" data-act="save-block">' + T('اتحفظ وأعيد الترتيب', 'Save and lay out again') + '</button>' +
      '<button class="btn ghost" type="button" data-act="delete-block">' + T('امسحي المهمة', 'Delete this task') + '</button>' +
      '<button class="alt" type="button" data-act="close-sheet">' + T('إلغاء', 'Cancel') + '</button>' +
      '</div></div>';
  }

  function flushTasks() {
    // Laying the day out must use what she typed, so every changed row is written first.
    var calls = [];
    S.tasks.forEach(function (task, index) {
      if (!String(task.title || '').trim()) return;
      if (task.dirty || !task.id || task.pending) calls.push(saveTask(index));
    });
    return Promise.all(calls);
  }

  function build() {
    S.busy = true;
    S.error = '';
    renderPlan();
    flushTasks().then(function () {
      return post(cfg.plan, { windows: S.windows });
    }).then(function (data) {
      S.busy = false;
      S.plan = data.plan;
      renderPlan();
      var host = $('#plan-result');
      if (host) host.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }).catch(function (error) {
      S.busy = false;
      S.error = error.message;
      renderPlan();
    });
  }

  function saveBlock() {
    var block = S.plan.blocks[S.editing];
    if (!block || !block.task_id) { S.editing = null; renderPlan(); return; }
    var title = ($('#edit-title') || {}).value || '';
    var minutes = Number(($('#edit-minutes') || {}).value) || 0;
    post(url(cfg.taskUpdate, block.task_id), { title: title.trim(), minutes: minutes }).then(function () {
      S.editing = null;
      return loadTasks();
    }).then(function () {
      build();
    }).catch(function (error) {
      S.error = error.message;
      renderPlan();
    });
  }

  function deleteBlock() {
    var block = S.plan.blocks[S.editing];
    if (!block || !block.task_id) { S.editing = null; renderPlan(); return; }
    post(url(cfg.taskDelete, block.task_id), {}).then(function () {
      S.editing = null;
      return loadTasks();
    }).then(function () {
      if (S.tasks.length) build();
      else { S.plan = null; renderPlan(); }
    }).catch(function (error) {
      S.error = error.message;
      renderPlan();
    });
  }

  /* ---------- her edits ---------- */

  function onInput(event) {
    var target = event.target;
    if (target.hasAttribute('data-window')) {
      var windowIndex = Number(target.getAttribute('data-window'));
      var part = target.getAttribute('data-part');
      S.windows[windowIndex][part] = target.value;
      totals();
      saveWindows();
      return;
    }
    if (target.hasAttribute('data-task')) {
      var taskIndex = Number(target.getAttribute('data-task'));
      var which = target.getAttribute('data-part');
      var task = S.tasks[taskIndex];
      if (!task) return;
      if (which === 'title') task.title = target.value;
      if (which === 'minutes') task.minutes = Number(target.value) || 0;
      if (which === 'fixed') task.fixed = target.value;
      if (which === 'pinned') {
        task.fixed = target.checked ? (task.fixed || '18:00') : '';
        renderInputs();
      }
      task.dirty = true;
      totals();
      // 'change' is the moment she is done with the field: that is when it is saved.
      if (event.type === 'change') saveTask(taskIndex);
    }
  }

  function onClick(event) {
    var button = event.target.closest('[data-act]');
    if (!button) return;
    var act = button.getAttribute('data-act');
    if (act === 'add-window') {
      S.windows.push({ start: '18:00', end: '19:00' });
      renderInputs();
      saveWindows();
      return;
    }
    if (act === 'remove-window') {
      S.windows.splice(Number(button.getAttribute('data-index')), 1);
      renderInputs();
      saveWindows();
      return;
    }
    if (act === 'remove-task') { deleteTask(Number(button.getAttribute('data-index'))); return; }
    if (act === 'edit-block') { S.editing = Number(button.getAttribute('data-index')); renderPlan(); return; }
    if (act === 'save-block') { saveBlock(); return; }
    if (act === 'delete-block') { deleteBlock(); return; }
    if (act === 'close-sheet') { S.editing = null; renderPlan(); }
  }

  function boot() {
    loadWindows();
    renderInputs();
    var host = $('#view');
    if (host) {
      host.addEventListener('click', onClick);
      host.addEventListener('input', onInput);
      host.addEventListener('change', onInput);
    }
    var addWindow = $('#add-window');
    if (addWindow) {
      addWindow.addEventListener('click', function () {
        S.windows.push({ start: '18:00', end: '19:00' });
        renderInputs();
        saveWindows();
      });
    }
    var addTask = $('#add-task');
    if (addTask) {
      addTask.addEventListener('click', function () {
        S.tasks.push({ id: null, title: '', minutes: 30, fixed: '' });
        renderInputs();
        var rows = document.querySelectorAll('[data-task][data-part="title"]');
        if (rows.length) rows[rows.length - 1].focus();
      });
    }
    var buildButton = $('#build');
    if (buildButton) buildButton.addEventListener('click', build);

    // Her saved free windows and her tasks come from her account; the browser copy is
    // only a fallback for a dropped connection.
    if (cfg.state) {
      fetch(cfg.state, { headers: { Accept: 'application/json' }, credentials: 'same-origin' })
        .then(function (response) { return response.json(); })
        .then(function (data) {
          var day = (data && data.day) || {};
          if (Array.isArray(day.windows) && day.windows.length) S.windows = day.windows;
          renderInputs();
        })
        .catch(function () {});
    }
    loadTasks().then(function () {
      if (S.tasks.length) build();
    });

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
    document.addEventListener('fmty:lang', function () { renderInputs(); renderPlan(); });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
