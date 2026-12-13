/* FMTY اشرحلي: one chat page. Type a question, or attach a lesson first.

   The question is answered on the server through Gemini; the key never leaves the
   server. Nothing has to be chosen before asking: a question with no lesson attached
   is a general question, answered on its own. A PDF or a photo can be attached as the
   lesson, and it goes up in slices so size is not the thing that stops her.
*/
(function () {
  'use strict';

  var cfg = window.FMTY_LESSON_CHAT || {};
  var CSRF = cfg.csrf || '';

  var EN = {
    question_required: 'Type your question first.',
    question_too_long: 'That question is long. Shorten it a little.',
    lesson_too_short: 'That text is too short. Paste the whole lesson.',
    throttled: 'You reached the questions limit for this hour. Try again in a while.',
    upload_missing: 'The upload expired. Attach the file again.',
    upload_incomplete: 'The file did not finish uploading. Try again.',
    unsupported_file: 'We read photos and PDFs only. Try an image or a PDF.',
    pdf_no_text: 'We could not read any words from that file. Try a clearer photo or paste the text.',
    pdf_locked: 'That PDF is locked with a password, so we cannot read it.',
    pdf_unreadable: 'That file is not readable as a PDF.',
    key_missing: 'The answer service is not connected right now. Try again later.',
    busy: 'The service is busy right now. Try again in a moment.',
    upstream: 'The service did not answer. Try again.',
    timed_out: 'The answer took too long. Try again.',
    not_found: 'Nothing of yours with that number.',
    login_required: 'Please sign in first.'
  };

  var S = {
    messages: [],   // {role: 'you'|'app', text}
    question: '',
    busy: false,
    attach: null,
    attachName: '',
    pct: 0,
    status: '',
    lessonId: null,
    lessonTitle: ''
  };

  function en() { return window.FMTY_I18N && window.FMTY_I18N.get() === 'en'; }
  function T(ar, other) { return en() ? other : ar; }
  function $(selector) { return document.querySelector(selector); }

  function esc(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function api(path, options) {
    options = options || {};
    var headers = { Accept: 'application/json' };
    if (options.body) {
      headers['Content-Type'] = 'application/json';
      headers['X-CSRFToken'] = CSRF;
    }
    return fetch((cfg.base || '') + path, {
      method: options.method || 'GET',
      headers: headers,
      credentials: 'same-origin',
      body: options.body ? JSON.stringify(options.body) : undefined
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (!response.ok) {
          var message = (en() && EN[data.error]) || data.message || T('حصلت مشكلة، جرّبي تاني.', 'Something went wrong. Try again.');
          var error = new Error(message);
          error.status = response.status;
          error.code = data.error;
          throw error;
        }
        return data;
      });
    });
  }

  function bubbles() {
    if (!S.messages.length && !S.busy) {
      return '<p class="empty">' + T(
        'اسألي أي حاجة: سؤال في درس، أو سؤال عام. لو عندك ملف الدرس ارفعيه مع السؤال.',
        'Ask anything: a question about a lesson, or a general question. If you have the lesson file, attach it with the question.'
      ) + '</p>';
    }
    return S.messages.map(function (message) {
      var cls = message.role === 'you' ? 'm u' : 'm a';
      return '<div class="' + cls + '" dir="auto">' + esc(message.text) + '</div>';
    }).join('') + (S.busy
      ? '<div class="m a thinking" dir="auto"><span class="dots"></span>' + esc(S.status || T('بيفكر…', 'Thinking…')) + '</div>'
      : '');
  }

  function attachChip() {
    if (!S.attach) return '';
    return '<div class="lesson-chip"><span>' + T('الملف: ', 'File: ') + '</span><b dir="auto">' + esc(S.attachName) + '</b>' +
      '<button class="chip-change" type="button" data-act="clear-attach">' + T('شيله', 'Remove') + '</button></div>';
  }

  function lessonChip() {
    if (!S.lessonId) return '';
    return '<div class="lesson-chip"><span>' + T('بتسألي عن: ', 'Asking about: ') + '</span><b dir="auto">' + esc(S.lessonTitle) + '</b>' +
      '<button class="chip-change" type="button" data-act="clear-lesson">' + T('شيله', 'Remove') + '</button></div>';
  }

  function screen() {
    return '' +
      '<div class="view">' +
        '<p class="tag">' + T('اسأل', 'Ask') + '</p>' +
        '<h1>' + T('اسألي أي حاجة، وأنا أجاوبك.', 'Ask anything and I will answer.') + '</h1>' +
        '<p class="sub">' + T(
          'اكتبي سؤالك، ولو عايزة الجواب من درس معيّن ارفعي الملف أو الصورة معاه.',
          'Type your question, and if you want the answer from a lesson, attach the file or the photo with it.'
        ) + '</p>' +
        lessonChip() + attachChip() +
        '<div class="msgs" id="msgs" aria-live="polite">' + bubbles() + '</div>' +
        '<form class="ask" id="ask-form" autocomplete="off">' +
          '<label class="sr" for="askin">' + T('اكتبي سؤالك', 'Type your question') + '</label>' +
          '<input class="range" id="askin" type="text" maxlength="500" value="' + esc(S.question) + '" placeholder="' + T('اسألي أي حاجة…', 'Ask anything…') + '">' +
          '<label class="ico attach" for="attach-file" title="' + T('ارفع ملف الدرس', 'Attach the lesson file') + '">' +
            '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 11.5 12.3 19a4.2 4.2 0 0 1-6-6l8-8a2.8 2.8 0 0 1 4 4l-8 8a1.4 1.4 0 0 1-2-2l7.3-7.3"/></svg>' +
            '<span class="sr">' + T('ارفع ملف الدرس', 'Attach the lesson file') + '</span>' +
          '</label>' +
          '<input id="attach-file" type="file" accept="application/pdf,.pdf,image/*" hidden>' +
          '<button class="btn" type="submit" id="ask-send"' + (S.busy ? ' disabled' : '') + '>' + T('اسألي', 'Ask') + '</button>' +
        '</form>' +
        '<p class="hint disclosure">' + T(
          'السؤال، والملف لو رفعتيه، بيتبعتوا لخدمة ذكاء اصطناعي من جوجل عشان تجاوب، والخطة المجانية معناها إن جوجل ممكن تستخدم البيانات لتحسين خدماتها.',
          'The question, and the file if you attach one, are sent to an AI service from Google to answer, and on the free plan Google may use that data to improve its services.'
        ) + '</p>' +
      '</div>';
  }

  function render() {
    var host = $('#view');
    if (!host) return;
    host.innerHTML = screen();
    var list = $('#msgs');
    if (list) list.scrollTop = list.scrollHeight;
  }

  function rememberTyped() {
    var input = $('#askin');
    if (input) S.question = input.value;
  }

  function send(question) {
    var body = { question: question };
    S.messages.push({ role: 'you', text: question });
    S.busy = true;
    S.question = '';
    S.status = S.attach ? T('بنرفع الملف…', 'Uploading the file…') : T('بيفكر…', 'Thinking…');
    render();

    var prep;
    if (S.attach && window.FMTY_UPLOAD) {
      prep = window.FMTY_UPLOAD.send(S.attach, { base: cfg.base || '', csrf: CSRF }, function (pct) {
        S.status = T('بنرفع الملف… ' + pct + '٪', 'Uploading the file… ' + pct + '%');
        var line = $('.thinking');
        if (line) line.textContent = S.status;
      }).then(function (uploadId) {
        S.status = T('بنقرا الملف وبنفكر…', 'Reading the file and thinking…');
        var thinking = $('.thinking');
        if (thinking) thinking.textContent = S.status;
        body.upload_id = uploadId;
        S.attach = null;
        S.attachName = '';
      });
    } else {
      if (S.lessonId) body.lesson_id = S.lessonId;
      prep = Promise.resolve();
    }

    prep.then(function () {
      return api('/api/lessons/ask/', { method: 'POST', body: body });
    }).then(function (data) {
      S.busy = false;
      S.status = '';
      S.messages.push({ role: 'app', text: data.answer });
      render();
      var input = $('#askin');
      if (input) input.focus();
    }).catch(function (error) {
      S.busy = false;
      S.status = '';
      S.messages.push({ role: 'app', text: error.message });
      render();
    });
  }

  function onSubmit(event) {
    event.preventDefault();
    if (S.busy) return;
    var input = $('#askin');
    var question = input ? input.value.trim() : '';
    if (!question) { if (input) input.focus(); return; }
    send(question);
  }

  function onClick(event) {
    var button = event.target.closest('[data-act]');
    if (!button) return;
    var act = button.getAttribute('data-act');
    if (act === 'clear-attach') { S.attach = null; S.attachName = ''; return render(); }
    if (act === 'clear-lesson') { S.lessonId = null; S.lessonTitle = ''; return render(); }
  }

  function onChange(event) {
    if (event.target.id !== 'attach-file') return;
    var file = event.target.files && event.target.files[0];
    if (!file) return;
    S.attach = file;
    S.attachName = file.name;
    event.target.value = '';
    render();
  }

  function boot() {
    var host = $('#view');
    if (!host) return;
    host.addEventListener('click', onClick);
    host.addEventListener('submit', onSubmit);
    host.addEventListener('change', onChange);
    host.addEventListener('input', function (event) {
      if (event.target.id === 'askin') S.question = event.target.value;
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
    document.addEventListener('fmty:lang', function () { rememberTyped(); render(); });

    if (cfg.lesson) {
      // opened from a saved summary: that lesson is the context, without a screen to pick it
      S.lessonId = Number(cfg.lesson);
      api('/api/lessons/').then(function (data) {
        var found = (data.lessons || []).filter(function (item) { return item.id === S.lessonId; })[0];
        if (found) { S.lessonTitle = found.title; render(); }
      }).catch(function () {});
    }
    render();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
