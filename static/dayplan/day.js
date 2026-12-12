/* FMTY خطة اليوم: her tasks, placed inside the free windows she sets.

   The server lays the day out; this file only collects the windows and tasks, shows
   the result, and lets her edit any of it and lay it out again. Her windows and tasks
   are saved on her account, so they follow her to another device; a copy also sits in
   this browser as a fallback if the network drops.
*/
(function () {
  'use strict';
  var cfg = window.FMTY_DAY || {};
  var CSRF = cfg.csrf || '';
  var STORE = 'fmty-day-plan-v1';

  var ERR_EN = {
    bad_window: 'Add at least one free window of 15 minutes or more.',
    tasks_required: 'Write at least one task.',
    too_many_tasks: 'That is more tasks than one day holds (20 at most).',
    bad_task: 'Every task needs a name and a length between 5 minutes and 8 hours.',
    bad_time: 'Times look like 07:30.',
    invalid_json: 'We could not read that request.',
    login_required: 'Please sign in first.'
  };

  var S = {
    windows: [{ start: '07:00', end: '09:00' }, { start: '21:00', end: '23:00' }],
    tasks: [{ title: 'تحضير درس بكرة', minutes: 60, fixed: '' }],
    plan: null,
    busy: false,
    error: '',
    editing: null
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

  var saveTimer = null;

  function save() {
    try {
      localStorage.setItem(STORE, JSON.stringify({ windows: S.windows, tasks: S.tasks }));
    } catch (e) {}
    if (!cfg.save) return;
    clearTimeout(saveTimer);
    saveTimer = setTimeout(pushToAccount, 600);
  }

  function pushToAccount() {
    if (!cfg.save) return;
    fetch(cfg.save, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': CSRF, Accept: 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({ windows: S.windows, tasks: S.tasks })
    }).catch(function () {});
  }

  function load() {
    try {
      var raw = localStorage.getItem(STORE);
      if (!raw) return;
      var data = JSON.parse(raw);
      if (data && Array.isArray(data.windows) && data.windows.length) S.windows = data.windows;
      if (data && Array.isArray(data.tasks) && data.tasks.length) S.tasks = data.tasks;
    } catch (e) {}
  }

  /* ---------- the two lists she fills in ---------- */

  function windowsHtml() {
    return S.windows.map(function (window, index) {
      return '<div class="win-row">' +
        '<label class="field"><span>' + T('من', 'From') + '</span>' +
        '<input class="range" type="time" data-window="' + index + '" data-part="start" value="' + esc(window.start) + '"></label>' +
        '<label class="field"><span>' + T('لحد', 'To') + '</span>' +
        '<input class="range" type="time" data-window="' + index + '" data-part="end" value="' + esc(window.end) + '"></label>' +
        '<button class="row-x" type="button" data-act="remove-window" data-index="' + index + '"' +
        (S.windows.length <= 1 ? ' disabled' : '') + ' aria-label="' + T('امسحي وقت الفراغ', 'Remove this window') + '">×</button>' +
        '</div>';
    }).join('');
  }

  function tasksHtml() {
    return S.tasks.map(function (task, index) {
      return '<div class="task-row">' +
        '<label class="field"><span>' + T('المهمة', 'Task') + '</span>' +
        '<input class="range" type="text" maxlength="80" data-task="' + index + '" data-part="title" value="' + esc(task.title) + '"></label>' +
        '<label class="field"><span>' + T('دقايق', 'Minutes') + '</span>' +
        '<input class="range" type="number" inputmode="numeric" min="5" max="480" step="5" data-task="' + index + '" data-part="minutes" value="' + esc(task.minutes) + '"></label>' +
        '<button class="row-x" type="button" data-act="remove-task" data-index="' + index + '"' +
        (S.tasks.length <= 1 ? ' disabled' : '') + ' aria-label="' + T('امسحي المهمة', 'Remove this task') + '">×</button>' +
        '<span class="fixed"><label><input type="checkbox" data-task="' + index + '" data-part="pinned"' +
        (task.fixed ? ' checked' : '') + '> ' + T('وقتها ثابت', 'Fixed time') + '</label>' +
        (task.fixed
          ? '<input class="range" type="time" data-task="' + index + '" data-part="fixed" value="' + esc(task.fixed) + '">'
          : '') + '</span>' +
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

  function toMinutes(value) {
    var parts = String(value || '0:0').split(':');
    return (Number(parts[0]) || 0) * 60 + (Number(parts[1]) || 0);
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
      '<input class="range" type="text" id="edit-title" maxlength="80" value="' + esc(block.title) + '"></label>' +
      '<label class="field" style="margin-top:8px"><span>' + T('المدة بالدقايق', 'Minutes') + '</span>' +
      '<input class="range" type="number" inputmode="numeric" min="5" max="480" step="5" id="edit-minutes" value="' + esc(block.minutes) + '"></label>' +
      '<button class="btn" type="button" data-act="save-block">' + T('اتحفظ وأعيد الترتيب', 'Save and lay out again') + '</button>' +
      '<button class="btn ghost" type="button" data-act="delete-block">' + T('امسحي البلوك', 'Delete this block') + '</button>' +
      '<button class="alt" type="button" data-act="close-sheet">' + T('إلغاء', 'Cancel') + '</button>' +
      '</div></div>';
  }

  function build() {
    S.busy = true;
    S.error = '';
    renderPlan();
    var body = {
      windows: S.windows,
      tasks: S.tasks.map(function (task) {
        return { title: task.title, minutes: Number(task.minutes) || 0, fixed: task.fixed || null };
      })
    };
    fetch(cfg.plan, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': CSRF, Accept: 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify(body)
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (!response.ok) {
          throw new Error((en() && ERR_EN[data.error]) || data.message || T('حصلت مشكلة، جرّبي تاني.', 'Something went wrong. Try again.'));
        }
        return data;
      });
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

  function renderInputs() {
    var windows = $('#windows');
    var tasks = $('#tasks');
    if (windows) windows.innerHTML = windowsHtml();
    if (tasks) tasks.innerHTML = tasksHtml();
    totals();
  }

  function onInput(event) {
    var target = event.target;
    if (target.hasAttribute('data-window')) {
      var windowIndex = Number(target.getAttribute('data-window'));
      var part = target.getAttribute('data-part');
      S.windows[windowIndex][part] = target.value;
      totals();
      save();
      return;
    }
    if (target.hasAttribute('data-task')) {
      var taskIndex = Number(target.getAttribute('data-task'));
      var which = target.getAttribute('data-part');
      if (which === 'title') S.tasks[taskIndex].title = target.value;
      if (which === 'minutes') S.tasks[taskIndex].minutes = Number(target.value) || 0;
      if (which === 'fixed') S.tasks[taskIndex].fixed = target.value;
      if (which === 'pinned') {
        S.tasks[taskIndex].fixed = target.checked ? (S.tasks[taskIndex].fixed || '18:00') : '';
        renderInputs();
      }
      totals();
      save();
    }
  }

  function onClick(event) {
    var button = event.target.closest('[data-act]');
    if (!button) return;
    var act = button.getAttribute('data-act');
    if (act === 'add-window') {
      S.windows.push({ start: '18:00', end: '19:00' });
      renderInputs();
      save();
      return;
    }
    if (act === 'remove-window') {
      S.windows.splice(Number(button.getAttribute('data-index')), 1);
      renderInputs();
      save();
      return;
    }
    if (act === 'remove-task') {
      S.tasks.splice(Number(button.getAttribute('data-index')), 1);
      renderInputs();
      save();
      return;
    }
    if (act === 'edit-block') {
      S.editing = Number(button.getAttribute('data-index'));
      renderPlan();
      return;
    }
    if (act === 'close-sheet') { S.editing = null; renderPlan(); return; }
    if (act === 'save-block') {
      var block = S.plan.blocks[S.editing];
      var title = $('#edit-title').value.trim();
      var minutes = Number($('#edit-minutes').value) || 0;
      if (!title || minutes < 5) { S.editing = null; return renderPlan(); }
      // the edit goes back into the task it came from, then the day is laid out again
      var taskIndex = block.task ? block.task - 1 : -1;
      if (taskIndex >= 0 && S.tasks[taskIndex]) {
        S.tasks[taskIndex].title = title;
        S.tasks[taskIndex].minutes = minutes;
        save();
        renderInputs();
      }
      S.editing = null;
      build();
      return;
    }
    if (act === 'delete-block') {
      var target = S.plan.blocks[S.editing];
      if (target && target.task) {
        S.tasks.splice(target.task - 1, 1);
        save();
        renderInputs();
      }
      S.editing = null;
      if (S.tasks.length) build();
      else { S.plan = null; renderPlan(); }
      return;
    }
  }

  function adopt(data) {
    if (!data) return false;
    var windows = data.windows;
    var tasks = data.tasks;
    var used = false;
    if (Array.isArray(windows) && windows.length) { S.windows = windows; used = true; }
    if (Array.isArray(tasks) && tasks.length) { S.tasks = tasks; used = true; }
    return used;
  }

  function boot() {
    load();
    renderInputs();
    if (cfg.state) {
      fetch(cfg.state, { headers: { Accept: 'application/json' }, credentials: 'same-origin' })
        .then(function (response) { return response.json(); })
        .then(function (data) {
          if (adopt(data && data.day)) {
            renderInputs();
            if (S.tasks.length && S.tasks[0].title) build();
          }
        })
        .catch(function () {});
    }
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
        save();
      });
    }
    var addTask = $('#add-task');
    if (addTask) {
      addTask.addEventListener('click', function () {
        S.tasks.push({ title: '', minutes: 30, fixed: '' });
        renderInputs();
        save();
      });
    }
    var buildButton = $('#build');
    if (buildButton) buildButton.addEventListener('click', build);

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
