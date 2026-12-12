/* كمّل الآية ورتّبي الآية: the two Quran games and the daily challenge.

   The questions are made on the server out of the bundled mushaf text; this file only
   draws them, collects her answer, and shows what the server says about it.
*/
(function () {
  'use strict';
  var cfg = window.FMTY_GAMES || {};
  var CSRF = cfg.csrf || '';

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
        if (!response.ok) throw new Error(data.message || T('حصلت مشكلة.', 'Something went wrong.'));
        return data;
      });
    });
  }

  function get(url) {
    return fetch(url, { headers: { Accept: 'application/json' }, credentials: 'same-origin' })
      .then(function (response) { return response.json(); });
  }

  /* ---------- drawing one question ---------- */

  function completeHtml(question) {
    return '<p class="q-line" dir="auto">' + esc(question.display).replace('﴿…﴾', '<span class="blank">…</span>') + '</p>' +
      '<div class="opts">' + question.options.map(function (option) {
        return '<button class="opt" type="button" data-option="' + esc(option) + '">' + esc(option) + '</button>';
      }).join('') + '</div>';
  }

  function orderHtml(question) {
    return '<div class="slots" id="slots" aria-live="polite"></div>' +
      '<div class="words">' + question.words.map(function (word, index) {
        return '<button class="word" type="button" data-word="' + index + '">' + esc(word) + '</button>';
      }).join('') + '</div>' +
      '<div class="row2"><button class="btn" type="button" data-act="check-order">' + T('اتأكدي', 'Check') + '</button>' +
      '<button class="btn ghost" type="button" data-act="clear-order">' + T('امسحي', 'Clear') + '</button></div>';
  }

  function drawQuestion(host, question, done) {
    host.dataset.kind = question.kind;
    host.dataset.token = question.token;
    host.dataset.words = JSON.stringify(question.words || []);
    host.innerHTML = '<div class="question">' +
      (question.kind === 'complete' ? completeHtml(question) : orderHtml(question)) +
      '<p class="result" role="status"></p>' +
      (done ? '<p class="answers">' + T('خلاص، جاوبتي عليها.', 'Already answered.') + '</p>' : '') +
      '</div>';
  }

  function resultLine(host, text, good) {
    var line = host.querySelector('.result');
    if (!line) return;
    line.textContent = text;
    line.className = 'result ' + (good ? 'good' : 'bad');
    line.hidden = false;
  }

  /* ---------- playing ---------- */

  var daily = { questions: [], answers: [], done: false };

  function answerQuestion(host, question, given, onCorrect) {
    return post(cfg.answer, { token: question.token, given: given }).then(function (data) {
      if (data.correct) {
        resultLine(host, T('صح ✓ ', 'Right ✓ ') + question.reference, true);
        if (onCorrect) onCorrect(question, given);
      } else {
        resultLine(host, T('لأ، الصح: ', 'Not quite. It is: ') + data.answer + ' — ' + question.reference, false);
      }
      return data.correct;
    }).catch(function (error) { resultLine(host, error.message, false); });
  }

  function wire(host, question, onCorrect) {
    host.addEventListener('click', function (event) {
      var option = event.target.closest('[data-option]');
      if (option) {
        var value = option.getAttribute('data-option');
        host.querySelectorAll('[data-option]').forEach(function (button) { button.disabled = true; });
        answerQuestion(host, question, value, onCorrect).then(function (correct) {
          if (correct) option.classList.add('right'); else option.classList.add('wrong');
        });
        return;
      }
      var word = event.target.closest('[data-word]');
      if (word) {
        var slots = host.querySelector('#slots');
        if (!slots) return;
        var chip = document.createElement('span');
        chip.className = 'slot';
        chip.textContent = word.textContent;
        chip.dataset.index = word.getAttribute('data-word');
        slots.appendChild(chip);
        word.classList.add('used');
        word.disabled = true;
        return;
      }
      var act = event.target.closest('[data-act]');
      if (!act) return;
      if (act.getAttribute('data-act') === 'clear-order') {
        var hostSlots = host.querySelector('#slots');
        if (hostSlots) hostSlots.innerHTML = '';
        host.querySelectorAll('[data-word]').forEach(function (button) {
          button.classList.remove('used');
          button.disabled = false;
        });
        return;
      }
      if (act.getAttribute('data-act') === 'check-order') {
        var slotsNode = host.querySelector('#slots');
        if (!slotsNode) return;
        var words = Array.prototype.map.call(slotsNode.querySelectorAll('.slot'), function (node) { return node.textContent; });
        if (!words.length) return;
        act.disabled = true;
        answerQuestion(host, question, words.join(' '), onCorrect);
      }
    });
  }

  function renderDaily(data) {
    daily.questions = data.questions || [];
    daily.answers = [];
    daily.done = Boolean(data.played_today);
    var streak = $('#streak');
    if (streak) streak.textContent = String(data.streak || 0);
    var played = $('#played');
    if (played) played.hidden = !daily.done;

    var host = $('#daily');
    if (!host) return;
    host.innerHTML = daily.questions.map(function (question, index) {
      return '<div class="q" data-q="' + index + '"><p class="lbl">' +
        (index === 0 ? T('كمّلي الآية', 'Finish the ayah') : T('رتّبي الآية', 'Put the ayah in order')) +
        '</p><div class="q-body"></div></div>';
    }).join('');

    daily.questions.forEach(function (question, index) {
      var box = host.querySelector('[data-q="' + index + '"] .q-body');
      drawQuestion(box, question, daily.done);
      wire(box, question, function (item, given) {
        daily.answers.push({ token: item.token, given: given });
        if (daily.answers.length === daily.questions.length) finishDaily();
      });
    });
  }

  function finishDaily() {
    var line = $('#daily-result');
    post(cfg.finish, { answers: daily.answers }).then(function (data) {
      var streak = $('#streak');
      if (streak) streak.textContent = String(data.streak || 0);
      var played = $('#played');
      if (played) played.hidden = false;
      if (line) {
        line.textContent = T('خلصتي تحدي النهاردة، بقى عندك ' + data.streak + ' يوم ورا يوم.',
          'You finished today, that makes ' + data.streak + ' days in a row.');
        line.className = 'result good';
        line.hidden = false;
      }
    }).catch(function (error) {
      if (line) { line.textContent = error.message; line.className = 'result bad'; line.hidden = false; }
    });
  }

  function playFree(kind) {
    var host = $('#free');
    if (!host) return;
    host.innerHTML = '<p class="hint">' + T('بنجهّز سؤال…', 'Getting a question…') + '</p>';
    get(cfg.newQuestion + '?kind=' + kind).then(function (data) {
      var question = data.question;
      drawQuestion(host, question, false);
      wire(host, question, null);
      var again = document.createElement('button');
      again.className = 'alt';
      again.type = 'button';
      again.textContent = T('سؤال تاني', 'Another one');
      again.addEventListener('click', function () { playFree(kind); });
      host.appendChild(again);
    }).catch(function () {
      host.innerHTML = '<p class="hint">' + T('مش قادرين نجيب سؤال دلوقتي.', 'We could not get a question.') + '</p>';
    });
  }

  function boot() {
    get(cfg.daily).then(renderDaily).catch(function () {});
    var complete = $('#play-complete');
    if (complete) complete.addEventListener('click', function () { playFree('complete'); });
    var order = $('#play-order');
    if (order) order.addEventListener('click', function () { playFree('order'); });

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
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
