/* FMTY اشرحلي: one chat page, saved per account.

   Type a question or attach a lesson file. A question with nothing attached is a
   general question. Every exchange is stored on the server against the signed-in
   account, and the list button shows earlier chats to come back to.
*/
(function () {
  'use strict';

  var cfg = window.FMTY_LESSON_CHAT || {};
  var CSRF = cfg.csrf || '';

  var EN = {
    question_required: 'Type your question first.',
    question_too_long: 'That question is long. Shorten it a little.',
    lesson_too_short: 'That text is too short. Paste the whole lesson.',
    no_file_attached: 'No file is attached to that question. Attach the file or the photo first, then ask about it.',
    throttled: 'You reached the questions limit for this hour. Try again in a while.',
    upload_missing: 'The upload expired. Attach the file again.',
    upload_incomplete: 'The file did not finish uploading. Try again.',
    unsupported_file: 'We read photos and PDFs only. Try an image or a PDF.',
    pdf_no_text: 'We could not read any words from that file. Try a clearer photo or paste the text.',
    pdf_locked: 'That PDF is locked with a password, so we cannot read it.',
    pdf_unreadable: 'That file is not readable as a PDF.',
    key_missing: 'The answer service is not set up on the server yet.',
    busy: 'The service is busy right now. Try again in a moment.',
    upstream: 'The service did not answer. Try again.',
    timed_out: 'The answer took too long. Try again.',
    not_found: 'Nothing of yours with that number.',
    login_required: 'Please sign in first.'
  };

  var S = {
    screen: 'chat',      // chat | list
    threads: [],
    threadId: null,
    messages: [],        // {role, text}
    question: '',
    attach: null,
    attachName: '',
    busy: false,
    status: '',
    loadingList: false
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

  function when(iso) {
    if (!iso) return '';
    var date = new Date(iso);
    var today = new Date();
    var midnight = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();
    var day = new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
    if (day === midnight) return T('النهارده', 'Today');
    if (day === midnight - 86400000) return T('امبارح', 'Yesterday');
    return date.toLocaleDateString(en() ? 'en-GB' : 'ar-EG', { day: 'numeric', month: 'short' });
  }

  var AR = '٠١٢٣٤٥٦٧٨٩';
  function ar(n) { return String(n).replace(/\d/g, function (d) { return AR[d]; }); }

  /* Arabic counts read wrong as "4 رسالة"; say it the way it is said. */
  function messageCount(n) {
    if (en()) return n + (n === 1 ? ' message' : ' messages');
    if (n === 1) return 'رسالة واحدة';
    if (n === 2) return 'رسالتين';
    if (n <= 10) return ar(n) + ' رسائل';
    return ar(n) + ' رسالة';
  }

  function fileSize(bytes) {
    if (!bytes) return '';
    var kb = bytes / 1024;
    return kb >= 1024 ? Math.round(kb / 1024) + T(' ميجا', ' MB') : Math.max(1, Math.round(kb)) + T(' كيلو', ' KB');
  }

  var CLIP = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M20 11.5 12.3 19a4.2 4.2 0 0 1-6-6l8-8a2.8 2.8 0 0 1 4 4l-8 8a1.4 1.4 0 0 1-2-2l7.3-7.3"/></svg>';
  var ARROW = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5m6-6-6 6 6 6"/></svg>';
  var X = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>';
  var LIST = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M4 12h16M4 17h10"/></svg>';

  function bubbles() {
    if (!S.messages.length && !S.busy) {
      return '<p class="empty">' + T(
        'اسألي أي حاجة: سؤال في درس، أو سؤال عام. لو عندك ملف الدرس ارفعيه مع السؤال.',
        'Ask anything: a question about a lesson, or a general question. If you have the lesson file, attach it with the question.'
      ) + '</p>';
    }
    return '<div class="msgs">' + S.messages.map(function (message) {
      var cls = message.role === 'user' ? 'm u' : 'm a';
      return '<div class="' + cls + '" dir="auto">' + esc(message.text) + '</div>';
    }).join('') + (S.busy
      ? '<div class="m a thinking" dir="auto"><span class="dots"></span>' + esc(S.status || T('بيفكر…', 'Thinking…')) + '</div>'
      : '') + '</div>';
  }

  function attachPill() {
    if (!S.attach) return '';
    return '<div class="attachpill"><span class="tile">' + (S.attachName.toLowerCase().endsWith('.pdf') ? 'PDF' : T('صورة', 'IMG')) + '</span>' +
      '<b dir="auto">' + esc(S.attachName) + '</b><span class="sz">' + esc(fileSize(S.attach.size)) + '</span>' +
      '<button class="x" type="button" data-act="clear-attach" aria-label="' + T('شيل الملف', 'Remove the file') + '">' + X + '</button></div>';
  }

  function chatScreen() {
    return '' +
      '<div class="toprow"><div class="tag">' + T('اسأل', 'Ask') + '</div>' +
        '<button class="listbtn" type="button" data-act="open-list">' + LIST + T('المحادثات', 'Chats') + '</button></div>' +
      '<h1>' + T('اسألي أي حاجة، وأنا أجاوبك.', 'Ask anything and I will answer.') + '</h1>' +
      '<p class="sub">' + T(
        'اكتبي سؤالك، ولو عايزة الجواب من درس معيّن ارفعي الملف أو الصورة معاه.',
        'Type your question, and if you want the answer from a lesson, attach the file or the photo with it.'
      ) + '</p>' +
      '<div class="thread" id="thread">' + bubbles() + '</div>' +
      '<div class="dock">' + attachPill() +
        '<form class="pill" id="ask-form" autocomplete="off">' +
          '<label class="plus" for="attach-file" title="' + T('ارفع ملف الدرس', 'Attach the lesson file') + '">' + CLIP +
            '<span class="sr">' + T('ارفع ملف الدرس', 'Attach the lesson file') + '</span></label>' +
          '<input id="attach-file" type="file" accept="application/pdf,.pdf,image/*" hidden>' +
          '<label class="sr" for="askin">' + T('اكتبي سؤالك', 'Type your question') + '</label>' +
          '<input id="askin" type="text" maxlength="500" value="' + esc(S.question) + '" placeholder="' + T('اسألي أي حاجة…', 'Ask anything…') + '">' +
          '<button class="round" type="submit" id="ask-send"' + (S.busy ? ' disabled' : '') + '>' + (S.busy ? '<span class="spin"></span>' : ARROW) + '</button>' +
        '</form>' +
        '<p class="note">' + T('النموذج ممكن يغلط، راجعي الإجابة.', 'The model can be wrong, so check the answer.') + '</p>' +
      '</div>';
  }

  function listScreen() {
    var rows = S.threads.map(function (thread) {
      return '<button class="chatrow" type="button" data-act="open-thread" data-id="' + thread.id + '">' +
        '<span class="ct"><b dir="auto">' + esc(thread.title) + '</b>' +
        '<small>' + when(thread.updated_at) + ' · ' + messageCount(thread.message_count) + '</small></span>' +
        '<span class="chev">‹</span></button>';
    }).join('');
    return '' +
      '<div class="toprow"><div class="tag">' + T('محادثاتي', 'My chats') + '</div>' +
        '<button class="listbtn" type="button" data-act="new-chat">' + T('محادثة جديدة', 'New chat') + '</button></div>' +
      '<h1>' + T('ارجعي لأي محادثة.', 'Come back to any chat.') + '</h1>' +
      '<p class="sub">' + T('محادثاتك محفوظة في حسابك انت لوحدك.', 'Your chats are kept in your account only.') + '</p>' +
      '<div class="thread">' + (S.loadingList
        ? '<p class="empty">' + T('بجيب محادثاتك…', 'Loading your chats…') + '</p>'
        : (rows ? '<div class="chatlist">' + rows + '</div>'
          : '<p class="empty">' + T('لسه مفيش محادثات. ابدئي بسؤال.', 'No chats yet. Start with a question.') + '</p>')) + '</div>';
  }

  function render() {
    var host = $('#view');
    if (!host) return;
    host.innerHTML = '<div class="view">' + (S.screen === 'list' ? listScreen() : chatScreen()) + '</div>';
    var thread = $('#thread');
    if (thread) thread.scrollTop = thread.scrollHeight;
  }

  function rememberTyped() {
    var input = $('#askin');
    if (input) S.question = input.value;
  }

  function loadThreads() {
    S.loadingList = true;
    render();
    return api('/api/chats/').then(function (data) {
      S.threads = data.threads || [];
      S.loadingList = false;
      render();
    }).catch(function () {
      S.loadingList = false;
      render();
    });
  }

  function openThread(id) {
    return api('/api/chats/' + id + '/').then(function (data) {
      S.threadId = data.thread.id;
      S.messages = data.thread.messages.map(function (message) {
        return { role: message.role, text: message.text };
      });
      S.screen = 'chat';
      render();
    }).catch(function (error) {
      S.messages = [{ role: 'assistant', text: error.message }];
      S.screen = 'chat';
      render();
    });
  }

  function send(question) {
    S.messages.push({ role: 'user', text: question });
    S.busy = true;
    S.question = '';
    S.status = S.attach ? T('بنرفع الملف…', 'Uploading the file…') : T('بيفكر…', 'Thinking…');
    render();

    var body = { question: question };
    if (S.threadId) body.thread_id = S.threadId;

    var prep;
    if (S.attach && window.FMTY_UPLOAD) {
      prep = window.FMTY_UPLOAD.send(S.attach, { base: cfg.base || '', csrf: CSRF }, function (pct) {
        S.status = T('بنرفع الملف… ' + pct + '٪', 'Uploading the file… ' + pct + '%');
        var line = $('.thinking');
        if (line) line.textContent = S.status;
      }).then(function (uploadId) {
        body.upload_id = uploadId;
        S.status = T('بنقرا الملف وبنفكر…', 'Reading the file and thinking…');
        var thinking = $('.thinking');
        if (thinking) thinking.textContent = S.status;
        S.attach = null;
        S.attachName = '';
      });
    } else {
      prep = Promise.resolve();
    }

    prep.then(function () {
      return api('/api/lessons/ask/', { method: 'POST', body: body });
    }).then(function (data) {
      S.busy = false;
      S.status = '';
      S.threadId = data.thread_id || S.threadId;
      S.messages.push({ role: 'assistant', text: data.answer });
      render();
      var input = $('#askin');
      if (input) input.focus();
      loadThreadsQuietly();
    }).catch(function (error) {
      S.busy = false;
      S.status = '';
      S.messages.push({ role: 'assistant', text: error.message });
      render();
    });
  }

  function loadThreadsQuietly() {
    api('/api/chats/').then(function (data) { S.threads = data.threads || []; }).catch(function () {});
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
    if (act === 'open-list') { S.screen = 'list'; return loadThreads(); }
    if (act === 'new-chat') { S.screen = 'chat'; S.threadId = null; S.messages = []; return render(); }
    if (act === 'open-thread') return openThread(Number(button.getAttribute('data-id')));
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
    loadThreadsQuietly();
    render();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
