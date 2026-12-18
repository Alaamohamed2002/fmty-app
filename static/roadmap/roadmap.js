/* FMTY خطة المذاكرة: the student types a field, the path comes back in order.

   The content comes from the server, which reads it from one data file. Nothing here
   invents a step or a link: what the file holds is what the page shows.
*/
(function () {
  'use strict';
  var cfg = window.FMTY_ROADMAP || {};
  var CSRF = cfg.csrf || '';

  var ERR_EN = {
    query_required: 'Type the field you want to study first.',
    invalid_json: 'We could not read that request.',
    track_required: 'Type the subject you want to study.',
    track_too_long: 'That subject name is too long. Shorten it.',
    roadmap_failed: 'We could not build the path right now. Try again in a little while.',
    catalogue_empty: 'We have no verified sources yet, so we cannot build a path with real links.',
    throttled: 'You reached the limit of new paths per hour. Try again in a little while.',
    key_missing: 'The path builder is not set up on the server yet.',
    busy: 'The service is busy right now. Try again in a little while.',
    upstream: 'The service answered with an error. Try again in a little while.',
    timeout: 'The service did not answer. Try again.'
  };

  var S = { query: '', busy: false, result: null, error: '' };

  var NUM = ['١', '٢', '٣', '٤', '٥', '٦', '٧', '٨', '٩', '١٠', '١١', '١٢', '١٣', '١٤'];
  function num(value) { return en() ? String(value) : (NUM[value - 1] || String(value)); }
  function en() { return window.FMTY_I18N && window.FMTY_I18N.get() === 'en'; }
  function T(ar, other) { return en() ? other : ar; }
  function $(selector) { return document.querySelector(selector); }

  function esc(value) {
    return String(value === undefined || value === null ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function api(path, body) {
    return fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': CSRF, Accept: 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify(body)
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (!response.ok) {
          var message = (en() && ERR_EN[data.error]) || data.message || T('حصلت مشكلة، جرّبي تاني.', 'Something went wrong. Try again.');
          throw new Error(message);
        }
        return data;
      });
    });
  }

  var KIND = {
    ar: { course: 'كورس', docs: 'مرجع', video: 'فيديو', book: 'كتاب', practice: 'تمارين' },
    en: { course: 'Course', docs: 'Reference', video: 'Video', book: 'Book', practice: 'Practice' }
  };

  function weeksLabel(value) {
    var count = Number(value);
    if (en()) return count + (count === 1 ? ' week' : ' weeks');
    if (!count) return value + ' أسبوع';
    if (count === 1) return 'أسبوع';
    if (count === 2) return 'أسبوعين';
    if (count <= 10) return count + ' أسابيع';
    return count + ' أسبوعًا';
  }

  function langBadge(resource) {
    if (resource.lang === 'ar') return T('عربي', 'Arabic');
    return T('إنجليزي', 'English');
  }

  function resourceRow(resource) {
    var kind = (KIND[en() ? 'en' : 'ar'][resource.kind] || resource.kind || '');
    var meta = [resource.provider, kind, langBadge(resource)].filter(Boolean).join(' · ');
    return '<a class="res-link" href="' + esc(resource.url) + '" target="_blank" rel="noopener noreferrer">' +
      '<span class="res-title" dir="auto">' + esc(resource.title_ar) + '</span>' +
      '<span class="res-meta">' + esc(meta) + '</span>' +
      (resource.note_ar ? '<span class="res-note" dir="auto">' + esc(resource.note_ar) + '</span>' : '') +
      '</a>';
  }

  function stepCard(step) {
    var learn = (step.learn_ar || []).map(function (item) {
      return '<li dir="auto">' + esc(item) + '</li>';
    }).join('');
    return '<section class="step">' +
      '<div class="step-head">' +
        '<span class="step-num">' + num(step.order) + '</span>' +
        '<div class="step-title"><b dir="auto">' + esc(step.name) + '</b>' +
          '<span dir="auto">' + esc(step.subtitle_ar) + '</span></div>' +
        (step.weeks ? '<span class="step-weeks">' + weeksLabel(step.weeks) + '</span>' : '') +
      '</div>' +
      (step.why_ar ? '<p class="step-why" dir="auto">' + esc(step.why_ar) + '</p>' : '') +
      (step.goal_ar ? '<p class="step-goal"><span>' + T('الهدف: ', 'Goal: ') + '</span><span dir="auto">' + esc(step.goal_ar) + '</span></p>' : '') +
      (learn ? '<ul class="step-learn">' + learn + '</ul>' : '') +
      (step.project_ar ? '<p class="step-project"><span>' + T('المشروع: ', 'Project: ') + '</span><span dir="auto">' + esc(step.project_ar) + '</span></p>' : '') +
      '<div class="res-list">' + (step.resources || []).map(resourceRow).join('') + '</div>' +
      '</section>';
  }

  function trackCard(track) {
    var steps = track.steps.map(stepCard).join('');
    var total = track.steps.length;
    // each fact sits in its own span: joining them with a separator lets a number and
    // the separator swap places in a right-to-left line
    var bits = [];
    if (track.level) bits.push(en() && track.level === 'من الصفر' ? 'From zero' : track.level);
    bits.push(num(total) + T(' خطوات', total === 1 ? ' step' : ' steps'));
    if (track.total_weeks) bits.push(T(track.total_weeks + ' أسبوع', track.total_weeks + ' weeks'));
    var meta = bits.map(function (bit) { return '<span dir="auto">' + esc(bit) + '</span>'; }).join('');
    return '<div class="card track">' +
      '<h2 dir="auto">' + esc(track.name_ar) + '</h2>' +
      '<p class="meta">' + meta + '</p>' +
      '<p class="track-summary" dir="auto">' + esc(track.summary_ar) + '</p>' +
      '</div>' + '<div class="steps">' + steps + '</div>';
  }

  function trackLabel(track) {
    return en() ? (track.name_en || track.name_ar) : (track.name_ar || track.name_en);
  }

  function noMatch(data) {
    // one line per subject: its aliases are the same path, not three paths
    var list = (data.tracks || []).map(function (track) {
      return '<li><b dir="auto">' + esc(trackLabel(track)) + '</b></li>';
    }).join('');
    var note;
    if (data.can_generate) {
      note = T('بس مش مشكلة، بنعملك مسار مخصوص للموضوع ده دلوقتي.',
        'Not a problem: a path is being built for this subject now.');
    } else {
      note = T('سجّلي دخولك وأنا أعملك مسار مخصوص للموضوع ده.',
        'Sign in and a path is built for this subject.');
    }
    var login = (!data.can_generate && (cfg.login || '/login/'))
      ? ' <a href="' + esc(cfg.login || '/login/') + '">' + T('دخول', 'Sign in') + '</a>' : '';
    return '<div class="card empty-card">' +
      '<p dir="auto"><b>' + esc(data.message) + '</b></p>' +
      (list ? '<ul class="track-list">' + list + '</ul>' : '') +
      '<p class="hint" dir="auto">' + esc(note) + login + '</p>' +
      '</div>';
  }

  function render() {
    var host = $('#roadmap-result');
    if (!host) return;
    if (S.busy) {
      host.innerHTML = '<div class="load"><span class="spin"></span>' + T('بجهّز الخطة…', 'Building the path…') + '</div>';
      return;
    }
    if (S.error) {
      host.innerHTML = '<div class="card empty-card"><p dir="auto">' + esc(S.error) + '</p></div>';
      return;
    }
    if (!S.result) {
      host.innerHTML = '';
      return;
    }
    host.innerHTML = S.result.matched ? trackCard(S.result.track) : noMatch(S.result);
  }

  function ask(query) {
    S.query = query;
    S.busy = true;
    S.error = '';
    render();
    api(cfg.match, { query: query }).then(function (data) {
      S.busy = false;
      S.result = data;
      render();
      if (data.matched) {
        var track = $('.track');
        if (track) track.scrollIntoView({ behavior: 'smooth', block: 'start' });
        return;
      }
      // no ready path is not a dead end: whatever was typed gets a path of its own
      if (data.can_generate) generate(query, $('#roadmap-result'));
    }).catch(function (error) {
      S.busy = false;
      S.error = error.message;
      render();
    });
  }


  /* ---------- the generated path ---------- */

  var GEN = { busy: false, data: null, error: '', needsLogin: false, loginUrl: '/login/', host: null, inline: false };

  function genStep(step) {
    var resource = step.resource;
    var body = '';
    if (resource) {
      body = '<div class="gen-res"><b dir="auto">' + esc(resource.title) + '</b>' +
        '<small>' + esc(resource.site) + ' · ' + T('آخر مراجعة: ', 'Last checked: ') + esc(resource.verified_at) + '</small>' +
        '<a class="gen-open" href="' + esc(resource.url) + '" target="_blank" rel="noopener noreferrer">' +
        T('فتح المصدر', 'Open the source') + '</a></div>';
    } else {
      body = '<p class="gen-none">' + T('مفيش مصدر متحقق منه للخطوة دي لسه.', 'No verified resource for this step yet.') + '</p>';
    }
    return '<div class="gen-step"><div class="gen-head">' +
      '<span class="gen-num">' + num(step.order) + '</span>' +
      '<div><div class="gen-title" dir="auto">' + esc(step.title) + '</div>' +
      (step.goal ? '<div class="gen-goal" dir="auto">' + esc(step.goal) + '</div>' : '') +
      '</div></div>' + body + '</div>';
  }

  function renderGenerated() {
    var host = GEN.host || $('#gen-result');
    if (!host) return;
    if (GEN.needsLogin) {
      host.innerHTML = '<p class="hint">' + T('عشان نعمل خريطة لأي موضوع، لازم تكوني داخلة.', 'Building a path for any subject needs you to be signed in.') +
        ' <a href="' + esc(GEN.loginUrl || '/login/') + '">' + T('دخول', 'Sign in') + '</a></p>';
      return;
    }
    if (GEN.busy) {
      host.innerHTML = '<div class="load"><span class="spin"></span>' + T('بجهّز الخريطة…', 'Building the path…') + '</div>';
      return;
    }
    if (GEN.error) {
      host.innerHTML = '<div class="card empty-card"><p dir="auto">' + esc(GEN.error) + '</p></div>';
      return;
    }
    if (!GEN.data) { host.innerHTML = ''; return; }
    var label = GEN.inline
      ? '<p class="hint" dir="auto">' + T('خريطة اتعملت للموضوع ده. الخطوات بيرتّبها الذكاء الاصطناعي، واللينكات من مصادر اتفحصت بإيدنا بس.',
          'A path built for this subject. The steps are ordered by AI; every link comes from a source we checked by hand.') + '</p>'
      : '';
    host.innerHTML = label + GEN.data.steps.map(genStep).join('');
  }

  function generate(track, host) {
    GEN.host = host || $('#gen-result');
    GEN.inline = host === $('#roadmap-result');
    GEN.busy = true;
    GEN.error = '';
    GEN.data = null;
    renderGenerated();
    fetch(cfg.generate, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': CSRF, Accept: 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({ track: track })
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (response.status === 401) { throw { login: true }; }
        if (!response.ok) throw new Error((en() && ERR_EN[data.error]) || data.message || T('حصلت مشكلة، جرّبي تاني.', 'Something went wrong. Try again.'));
        return data;
      });
    }).then(function (data) {
      GEN.busy = false;
      GEN.data = data;
      renderGenerated();
    }).catch(function (error) {
      GEN.busy = false;
      if (error && error.login) { GEN.needsLogin = true; renderGenerated(); return; }
      GEN.error = error.message;
      renderGenerated();
    });
  }

  function boot() {
    var form = $('#roadmap-form');
    var input = $('#track-input');
    if (!form || !input) return;
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      var value = input.value.trim();
      if (!value) { input.focus(); return; }
      ask(value);
    });

    var genButton = $('#gen-btn');
    if (genButton) {
      GEN.loginUrl = genButton.getAttribute('data-login') || '/login/';
      GEN.needsLogin = genButton.getAttribute('data-authed') !== '1';
      genButton.addEventListener('click', function () {
        var value = (input.value || '').trim();
        if (!value) { input.focus(); return; }
        if (GEN.needsLogin) { renderGenerated(); return; }
        generate(value);
      });
      renderGenerated();
    }
    input.addEventListener('input', function () { S.query = input.value; });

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
    document.addEventListener('fmty:lang', function () {
      if (input) S.query = input.value;
      render();
      renderGenerated();
    });

    // a link like /roadmap/?q=frontend answers straight away
    var prefill = new URLSearchParams(location.search).get('q');
    if (prefill) {
      input.value = prefill;
      ask(prefill);
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
