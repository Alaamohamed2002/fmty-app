/* FMTY اشرحلي: a question about one lesson, answered on the server.

   The lesson is either a saved summary the account owns, or text pasted on this page.
   The question goes to the server, which holds the key; nothing about the provider,
   the model or the key is in this file or in the page it runs on.
*/
(function () {
  'use strict';
  var cfg = window.FMTY_LESSON_CHAT || {};
  var CSRF = cfg.csrf || '';

  var ERR_EN = {
    login_required: 'Please sign in first.',
    key_missing: 'The chat is not set up on the server yet.',
    busy: 'The service is busy right now. Try again in a little while.',
    upstream: 'The service answered with an error. Try again in a little while.',
    timeout: 'The service did not answer. Try again.',
    throttled: 'You reached the limit of questions per hour. Try again in a little while.',
    question_required: 'Write your question first.',
    question_too_long: 'That question is too long. Shorten it a little.',
    lesson_required: 'Pick a saved summary or paste the lesson text first.',
    lesson_too_short: 'That text is too short. Paste the whole lesson.',
    not_found: 'Nothing of yours with that number.'
  };

  var S = {
    screen: 'start', // start | lessons | paste | chat
    lessons: [],
    lessonId: null,
    lessonTitle: '',
    text: '',
    messages: [], // {role: 'you'|'app', text}
    question: '',
    busy: false,
    loading: '',
    error: ''
  };

  function en() { return window.FMTY_I18N && window.FMTY_I18N.get() === 'en'; }
  function T(ar, other) { return en() ? other : ar; }
  function $(selector) { return document.querySelector(selector); }

  function esc(value) {
    return String(value === undefined || value === null ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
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
          var fallback = T('حصلت مشكلة، جرّبي تاني.', 'Something went wrong. Try again.');
          var translated = en() ? ERR_EN[data.error] : null;
          throw new Error(translated || data.message || fallback);
        }
        return data;
      });
    });
  }

  /* ---------- screens ---------- */

  function startScreen() {
    return '' +
      '<div class="view">' +
        '<p class="tag">' + T('اسأل عن الدرس', 'Ask about the lesson') + '</p>' +
        '<h1>' + T('اسألي عن أي جزء في الدرس، وأنا أجاوبك من نصه بس.', 'Ask about any part of the lesson, and the answer comes from its text only.') + '</h1>' +
        '<p class="sub">' + T('اختاري ملخص محفوظ، أو الصقي نص الدرس هنا.', 'Pick a saved summary, or paste the lesson text here.') + '</p>' +
        '<div class="opts">' +
          '<button class="opt main" type="button" data-act="pick-lesson">' +
            '<span class="oi">' + icon('book') + '</span>' +
            '<span><b>' + T('من ملخص محفوظ', 'From a saved summary') + '</b><span class="d">' + T('من «ملخصاتي» في لخصلي', 'From «My summaries» in Lakhassly') + '</span></span>' +
          '</button>' +
          '<button class="opt" type="button" data-act="paste">' +
            '<span class="oi">' + icon('text') + '</span>' +
            '<span><b>' + T('الصق نص الدرس', 'Paste the lesson text') + '</b><span class="d">' + T('الدرس اللي شرحته زي ما هو', 'The lesson you taught, as it is') + '</span></span>' +
          '</button>' +
        '</div>' +
        '<p class="hint">' + T('الإجابة من الدرس بس، وممكن تكون ناقصة لو الدرس مش مغطي السؤال.', 'Answers come from the lesson only, and may be incomplete when the lesson does not cover the question.') + '</p>' +
      '</div>';
  }

  function lessonsScreen() {
    var rows = S.lessons.map(function (lesson) {
      return '<button class="item" type="button" data-act="use-lesson" data-id="' + lesson.id + '" data-title="' + esc(lesson.title) + '">' +
        '<span class="oi">' + icon('book') + '</span>' +
        '<span><b dir="auto">' + esc(lesson.title) + '</b><small>' + T('ملخص محفوظ', 'Saved summary') + '</small></span>' +
        '<span class="chev">' + icon('chev') + '</span></button>';
    }).join('');
    return '' +
      '<div class="view">' +
        '<p class="tag">' + T('من ملخص محفوظ', 'From a saved summary') + '</p>' +
        '<h1>' + T('اختاري الدرس.', 'Pick the lesson.') + '</h1>' +
        (S.loading ? '<div class="load"><span class="spin"></span>' + T('ثواني.', 'One moment.') + '</div>' :
          (S.lessons.length
            ? '<div class="card list">' + rows + '</div>'
            : '<div class="card empty">' + T('مفيش ملخصات محفوظة لسه. لخّصي درس في «لخصلي» الأول، أو الصقي نص الدرس هنا.', 'No saved summaries yet. Summarise a lesson in «Lakhassly» first, or paste the lesson text here.') + '</div>')) +
        '<button class="btn ghost" type="button" data-act="paste">' + T('أو الصق نص الدرس', 'Or paste the lesson text') + '</button>' +
        '<button class="alt" type="button" data-act="back">' + T('رجوع', 'Back') + '</button>' +
      '</div>';
  }

  function pasteScreen() {
    return '' +
      '<div class="view">' +
        '<p class="tag">' + T('نص الدرس', 'Lesson text') + '</p>' +
        '<h1>' + T('الصق نص الدرس.', 'Paste the lesson.') + '</h1>' +
        '<p class="sub">' + T('الأسئلة بتتجاب من النص ده بس.', 'Questions are answered from this text only.') + '</p>' +
        '<textarea class="range" id="lesson-text" rows="10" placeholder="' + T('الصق نص الدرس هنا', 'Paste the lesson here') + '">' + esc(S.text) + '</textarea>' +
        '<button class="btn" type="button" data-act="text-ready">' + T('كمّل', 'Continue') + '</button>' +
        '<button class="alt" type="button" data-act="back">' + T('رجوع', 'Back') + '</button>' +
      '</div>';
  }

  function bubbles() {
    return S.messages.map(function (message) {
      var cls = message.role === 'you' ? 'm u' : 'm a';
      return '<div class="' + cls + '" dir="auto">' + esc(message.text) + '</div>';
    }).join('') + (S.busy ? '<div class="m a thinking" dir="auto"><span class="dots"></span>' + T('بيفكر…', 'Thinking…') + '</div>' : '');
  }

  function chatScreen() {
    return '' +
      '<div class="view">' +
        '<p class="tag">' + T('اسأل عن الدرس', 'Ask about the lesson') + '</p>' +
        '<h1>' + T('اسألي وأنا أجاوبك من الدرس.', 'Ask, and the answer comes from the lesson.') + '</h1>' +
        '<div class="lesson-chip"><span>' + T('الدرس: ', 'Lesson: ') + '</span><b dir="auto">' + esc(S.lessonTitle || T('نص ملصوق', 'Pasted text')) + '</b>' +
          '<button class="chip-change" type="button" data-act="restart">' + T('تغيير', 'Change') + '</button></div>' +
        '<div class="msgs" id="msgs" aria-live="polite">' + (bubbles() || '<p class="empty">' + T('اسألي أول سؤال تحت.', 'Ask the first question below.') + '</p>') + '</div>' +
        '<form class="ask" id="ask-form" autocomplete="off">' +
          '<input class="range" id="askin" type="text" maxlength="500" value="' + esc(S.question) + '" placeholder="' + T('فين بتحصل عملية البناء الضوئي؟', 'Where does photosynthesis happen?') + '">' +
          '<button class="btn" type="submit" id="ask-send"' + (S.busy ? ' disabled' : '') + '>' + T('اسألي', 'Ask') + '</button>' +
        '</form>' +
        '<p class="hint">' + T('الإجابة من الدرس بس، وممكن تكون ناقصة.', 'Answers come from the lesson only and may be incomplete.') + '</p>' +
        '<p class="hint disclosure">' + T(
          'السؤال ونص الدرس بيتبعتوا لخدمة ذكاء اصطناعي من جوجل عشان تجاوب، والخطة المجانية معناها إن جوجل ممكن تستخدم البيانات لتحسين خدماتها.',
          'The question and the lesson text are sent to an AI service from Google to answer, and on the free plan Google may use that data to improve its services.'
        ) + '</p>' +
      '</div>';
  }

  function icon(name) {
    if (name === 'book') return '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5Z"/><path d="M4 5.5v15"/></svg>';
    if (name === 'text') return '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 6h16M4 12h12M4 18h8"/></svg>';
    return '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg>';
  }

  function screen() {
    if (S.screen === 'lessons') return lessonsScreen();
    if (S.screen === 'paste') return pasteScreen();
    if (S.screen === 'chat') return chatScreen();
    return startScreen();
  }

  function render() {
    var host = $('#view');
    if (!host) return;
    host.innerHTML = screen();
  }

  /* ---------- actions ---------- */

  function rememberTyped() {
    var area = $('#lesson-text');
    if (area) S.text = area.value;
    var input = $('#askin');
    if (input) S.question = input.value;
  }

  function loadLessons() {
    S.screen = 'lessons';
    S.loading = T('بجيب ملخصاتك…', 'Loading your summaries…');
    render();
    api('/api/lessons/').then(function (data) {
      S.lessons = data.lessons || [];
      S.loading = '';
      render();
    }).catch(function (error) {
      S.loading = '';
      render();
      alert(error.message);
    });
  }

  function send(question) {
    var body = { question: question };
    if (S.lessonId) body.lesson_id = S.lessonId;
    else body.text = S.text;
    S.messages.push({ role: 'you', text: question });
    S.busy = true;
    S.question = '';
    render();
    var list = $('#msgs');
    if (list) list.scrollTop = list.scrollHeight;
    api('/api/lessons/ask/', { method: 'POST', body: body }).then(function (data) {
      S.busy = false;
      S.messages.push({ role: 'app', text: data.answer });
      render();
      var after = $('#msgs');
      if (after) after.scrollTop = after.scrollHeight;
      var input = $('#askin');
      if (input) input.focus();
    }).catch(function (error) {
      S.busy = false;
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
    if (act === 'pick-lesson') return loadLessons();
    if (act === 'paste') { S.lessonId = null; S.lessonTitle = ''; S.screen = 'paste'; return render(); }
    if (act === 'use-lesson') {
      S.lessonId = Number(button.getAttribute('data-id'));
      S.lessonTitle = button.getAttribute('data-title') || '';
      S.screen = 'chat';
      return render();
    }
    if (act === 'text-ready') {
      rememberTyped();
      if (S.text.trim().length < 40) {
        S.messages = [];
        return render();
      }
      S.screen = 'chat';
      return render();
    }
    if (act === 'restart') {
      S.screen = 'start'; S.messages = []; S.lessonId = null; S.lessonTitle = ''; S.text = ''; S.question = '';
      return render();
    }
    if (act === 'back') { S.screen = 'start'; return render(); }
  }

  function boot() {
    var host = $('#view');
    if (!host) return;
    host.addEventListener('click', onClick);
    host.addEventListener('submit', onSubmit);
    host.addEventListener('input', function (event) {
      if (event.target.id === 'lesson-text') S.text = event.target.value;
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
      // opened from a saved summary: that lesson is already chosen
      S.lessonId = Number(cfg.lesson);
      api('/api/lessons/').then(function (data) {
        var found = (data.lessons || []).filter(function (item) { return item.id === S.lessonId; })[0];
        if (found) {
          S.lessonTitle = found.title;
          S.screen = 'chat';
          render();
        }
      }).catch(function () {});
    }
    render();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
