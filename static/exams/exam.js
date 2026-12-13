/* FMTY اعمل امتحان ↔ Django.

   Real, on the server, for the signed-in teacher: questions built from a saved
   summary or from pasted lesson text, the review and the edits, the approval, and
   the two files (question paper without answers, answer key on its own).

   Not connected yet, and said so instead of faked: a photo or a PDF straight into
   the exam. A lesson file (PDF or photo) is read on our own server here, so an exam
   can be made without going through «لخصلي» first.
*/
(function () {
  'use strict';
  var cfg = window.FMTY_EXAM_SERVER || {};
  var CSRF = cfg.csrf || '';
  var NUM = ['١', '٢', '٣', '٤', '٥', '٦', '٧', '٨', '٩', '١٠', '١١', '١٢', '١٣', '١٤', '١٥'];
  var KINDS = ['mcq', 'tf', 'fill'];
  var KIND_AR = { mcq: 'اختيار من متعدد', tf: 'صح أو غلط', fill: 'أكمل الفراغ' };
  var KIND_EN = { mcq: 'Multiple choice', tf: 'True or false', fill: 'Fill in the blank' };
  var LEVEL_AR = { easy: 'سهل', medium: 'متوسط', hard: 'صعب' };
  var LEVEL_EN = { easy: 'Easy', medium: 'Medium', hard: 'Hard' };

  var ERR_EN = {
    login_required: 'Please sign in first.',
    types_required: 'Pick at least one question type.',
    unknown_type: 'One of those question types is not known.',
    count_too_small: 'The number has to be at least the number of chosen types.',
    count_too_large: 'The most you can ask for is 30 questions.',
    unknown_difficulty: 'Pick easy, medium or hard.',
    text_required: 'There is no lesson to build an exam from.',
    text_too_short: 'That lesson is too short to make an exam from. Use a longer lesson.',
    text_too_long: 'That text is too long. Split it over more than one exam.',
    not_enough_material: 'That lesson cannot give this many questions. Ask for fewer, or use a longer lesson.',
    not_found: 'Nothing of yours with that number.',
    prompt_required: 'Write the question first.',
    answer_required: 'Write the right answer.',
    options_required: 'All four options have to be filled in.',
    answer_not_in_options: 'The right answer has to be one of the options.',
    exam_approved: 'This exam is approved. Open it for review first.',
    not_approved: 'Approve the exam first, then the answer key can download.',
    last_question: 'The last question in the exam cannot be deleted.',
    pdf_unavailable: 'PDF download is not available on this server because the Arabic font file is missing.',
    summary_required: 'Pick a summary from «My summaries» first.',
    upload_missing: 'The upload expired. Attach the file again.',
    upload_incomplete: 'The file did not finish uploading. Try again.',
    lesson_required: 'Paste the lesson text or attach its file first.',
  };

  var S = {
    screen: 'start',
    summaries: [],
    summaryId: null,
    text: '',
    attach: null,
    attachName: '',
    uploadId: null,
    status: '',
    types: KINDS.slice(),
    count: 10,
    difficulty: 'medium',
    exam: null,
    busy: false,
    loading: '',
    error: '',
    editing: null,
    draft: null
  };

  function en() { return window.FMTY_I18N && window.FMTY_I18N.get() === 'en'; }
  function T(ar, other) { return en() ? other : ar; }
  function $(selector) { return document.querySelector(selector); }
  function num(value) { return en() ? String(value) : (NUM[value - 1] || String(value)); }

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
    if (options.method && options.method !== 'GET') headers['X-CSRFToken'] = CSRF;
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
          var message = translated || data.message || fallback;
          if (data.error === 'not_enough_material' && data.available !== undefined && en()) {
            message += ' (' + data.available + ' available)';
          }
          throw new Error(message);
        }
        return data;
      });
    });
  }

  function toast(message) {
    var old = $('.toast');
    if (old) old.remove();
    var node = document.createElement('div');
    node.className = 'toast';
    node.textContent = message;
    document.body.appendChild(node);
    setTimeout(function () { node.remove(); }, 4200);
  }

  /* ---------- the split of the total over the chosen types ---------- */

  function plan() {
    var types = S.types.slice();
    if (!types.length) return [];
    var base = Math.floor(S.count / types.length);
    var extra = S.count % types.length;
    return types.map(function (kind, index) {
      return { kind: kind, count: base + (index < extra ? 1 : 0) };
    });
  }

  function planLine() {
    var parts = plan().map(function (item) {
      return num(item.count) + ' ' + (en() ? KIND_EN[item.kind] : KIND_AR[item.kind]);
    });
    return parts.join(' · ');
  }

  /* ---------- screens ---------- */

  function startScreen() {
    return '' +
      '<div class="view">' +
        '<p class="tag">' + T('اعمل امتحان', 'Make an exam') + '</p>' +
        '<h1>' + T('امتحان من درس شرحته، على قد مستوى العيال اللي عندك.', 'An exam from a lesson you taught, at the level of the class in front of you.') + '</h1>' +
        '<p class="sub">' + T('الأسئلة بتتولّد من نص الدرس بقواعد ثابتة على السيرفر بتاعنا، وبتراجعيها قبل ما تعتمديها.', 'Questions are built from the lesson text by fixed rules on our own server, and you review them before approving.') + '</p>' +
        '<div class="opts">' +
          '<button class="opt main" type="button" data-act="paste-lesson">' +
            '<span class="oi">' + icon('text') + '</span>' +
            '<span><b>' + T('نص الدرس أو ملفه', 'The lesson text or its file') + '</b><span class="d">' + T('الصقي الدرس أو ارفعي الـPDF أو صورة الصفحة، وأنا أطلع الأسئلة منها', 'Paste the lesson or attach the PDF or a photo of the page, and the questions come from it') + '</span></span>' +
          '</button>' +
          '<button class="opt" type="button" data-act="pick-summary">' +
            '<span class="oi">' + icon('book') + '</span>' +
            '<span><b>' + T('من ملخص جاهز', 'From a saved summary') + '</b><span class="d">' + T('لو لخّصتي الدرس قبل كده في «لخصلي»', 'If you already summarised the lesson in «Lakhassly»') + '</span></span>' +
          '</button>' +
        '</div>' +
        '<p class="hint">' + T('مش محتاج تمرّ على «لخصلي»: ارفعي الدرس هنا على طول.', 'You do not have to go through «Lakhassly»: attach the lesson here directly.') + '</p>' +
      '</div>';
  }

  function summaryScreen() {
    var rows = S.summaries.map(function (summary) {
      return '<button class="item" type="button" data-act="use-summary" data-id="' + summary.id + '">' +
        '<span class="oi">' + icon('book') + '</span>' +
        '<span><b>' + esc(summary.title) + '</b><small>' + num(summary.words) + T(' كلمة', ' words') + '</small></span>' +
        '<span class="chev">' + icon('chev') + '</span></button>';
    }).join('');
    return '' +
      '<div class="view">' +
        '<p class="tag">' + T('من ملخص جاهز', 'From a saved summary') + '</p>' +
        '<h1>' + T('اختاري الدرس.', 'Pick the lesson.') + '</h1>' +
        '<p class="sub">' + T('الملخصات اللي حفظتيها في «لخصلي».', 'The summaries you saved in «Lakhassly».') + '</p>' +
        (S.loading ? '<div class="load"><span class="spin"></span>' + T('ثواني.', 'One moment.') + '</div>' :
          (S.summaries.length
            ? '<div class="card list">' + rows + '</div>'
            : '<div class="card empty">' + T('مفيش ملخصات محفوظة لسه. ارجعي وارفعي الدرس أو الصقيه، أو لخّصي درس في «لخصلي» الأول.', 'No saved summaries yet. Go back and attach the lesson or paste it, or summarise a lesson in «Lakhassly» first.') + '</div>')) +
        '<button class="btn ghost" type="button" data-act="paste-lesson">' + T('أو الصق نص الدرس', 'Or paste the lesson') + '</button>' +
        '<button class="alt" type="button" data-act="back">' + T('رجوع', 'Back') + '</button>' +
      '</div>';
  }

  function lessonScreen() {
    return '' +
      '<div class="view">' +
        '<p class="tag">' + T('نص الدرس', 'Lesson text') + '</p>' +
        '<h1>' + T('الصق نص الدرس.', 'Paste the lesson.') + '</h1>' +
        '<p class="sub">' + T('النص اللي شرحته في الحصة. الأسئلة بتتولد منه بس.', 'The text you taught in class. The questions come from it only.') + '</p>' +
        '<textarea class="range" id="lesson" rows="10" placeholder="' + T('الصق نص الدرس هنا', 'Paste the lesson here') + '">' + esc(S.text) + '</textarea>' +
        '<label class="opt" style="margin-top:12px;min-height:54px" for="lesson-file">' +
          '<span class="oi" style="width:38px;height:38px">' + icon('text') + '</span>' +
          '<span><b style="font-size:14px">' + T('أو ارفعي ملف الدرس', 'Or attach the lesson file') + '</b>' +
          '<span class="d">' + (S.attachName ? esc(S.attachName) : T('PDF أو صورة، أي حجم', 'PDF or a photo, any size')) + '</span></span>' +
          '<input id="lesson-file" type="file" accept="application/pdf,.pdf,image/*" hidden>' +
        '</label>' +
        (S.status ? '<p class="hint status-line">' + esc(S.status) + '</p>' : '') +
        '<button class="btn" type="button" data-act="lesson-ready"' + (S.busy ? ' disabled' : '') + '>' + T(S.busy ? 'بنرفع الملف…' : 'كمّل', S.busy ? 'Uploading…' : 'Continue') + '</button>' +
        '<button class="alt" type="button" data-act="back">' + T('رجوع', 'Back') + '</button>' +
      '</div>';
  }

  function setupScreen() {
    var types = KINDS.map(function (kind) {
      var on = S.types.indexOf(kind) !== -1;
      return '<button type="button" class="type' + (on ? ' on' : '') + '" data-act="toggle-type" data-kind="' + kind + '" aria-pressed="' + (on ? 'true' : 'false') + '">' +
        '<b>' + (en() ? KIND_EN[kind] : KIND_AR[kind]) + '</b>' +
        '<span class="d">' + T(
          kind === 'mcq' ? '٤ اختيارات، وإجابة واحدة صح' : (kind === 'tf' ? 'جملة والطالب يحدد' : 'جملة ناقصة كلمة'),
          kind === 'mcq' ? 'Four options, one right' : (kind === 'tf' ? 'A statement to judge' : 'A sentence with a word missing')
        ) + '</span></button>';
    }).join('');
    var levels = ['easy', 'medium', 'hard'].map(function (level) {
      return '<button type="button" data-act="level" data-level="' + level + '" aria-pressed="' + (S.difficulty === level ? 'true' : 'false') + '">' + (en() ? LEVEL_EN[level] : LEVEL_AR[level]) + '</button>';
    }).join('');
    var tooFew = S.count < S.types.length;
    return '' +
      '<div class="view">' +
        '<p class="tag">' + T('ظبط الامتحان', 'Set up the exam') + '</p>' +
        '<h1>' + T('اختاري نوع الأسئلة وعددها ومستواها.', 'Pick the types, the number and the level.') + '</h1>' +
        '<p class="lbl">' + T('نوع الأسئلة', 'Question types') + '<em>' + num(S.types.length) + T(' مختارة', ' picked') + '</em></p>' +
        '<div class="types">' + types + '</div>' +
        '<p class="lbl">' + T('عدد الأسئلة', 'Number of questions') + '</p>' +
        '<input class="range" id="count" type="number" inputmode="numeric" min="1" max="30" value="' + S.count + '">' +
        '<p class="hint" id="plan">' + (S.types.length ? T('هنوزّعهم: ', 'Split as: ') + planLine() : T('اختاري نوع واحد على الأقل.', 'Pick at least one type.')) + '</p>' +
        '<p class="lbl">' + T('مستوى الامتحان', 'Exam level') + '</p>' +
        '<div class="seg" role="group">' + levels + '</div>' +
        '<p class="hint">' + T(
          S.difficulty === 'easy' ? 'سؤال مباشر على اللي اتشرح.' : (S.difficulty === 'hard' ? 'سؤال بيربط خطوتين من اللي اتعلموه.' : 'مسألة على نفس الفكرة اللي اتشرحت، مش سؤال مباشر.'),
          S.difficulty === 'easy' ? 'A direct question on what was taught.' : (S.difficulty === 'hard' ? 'A question that joins two steps of what was taught.' : 'The same idea applied in a problem, not a direct question.')
        ) + '</p>' +
        '<button class="btn" type="button" data-act="generate"' + (tooFew ? ' disabled' : '') + '>' + T('اعمل الامتحان', 'Build the exam') + '</button>' +
        '<button class="alt" type="button" data-act="back">' + T('رجوع', 'Back') + '</button>' +
      '</div>';
  }


  function engineLine(exam) {
    if (!exam) return '';
    if (exam.engine_note === 'model') {
      return '<p class="hint engine">' + T(
        'الأسئلة دي كتبها الموديل من نص الدرس، وراجعها قبل ما تعتمدها.',
        'These questions were written by the model from the lesson text. Review them before approving.'
      ) + '</p>';
    }
    return '<p class="hint engine">' + T(
      'الموديل مش متاح دلوقتي، فالأسئلة دي اتعملت بقواعد محلية. المستوى هنا بيغيّر قد إيه السياق اللي السؤال بيديه وصعوبة الاختيارات، مش نوع المهارة.',
      'The model is not available right now, so these questions came from the local rules. The level here changes how much context a question gives and how similar the wrong options are, not the skill it asks for.'
    ) + '</p>';
  }

  function questionRow(question) {
    var label = en() ? KIND_EN[question.kind] : KIND_AR[question.kind];
    var options = '';
    if (question.kind === 'mcq' && question.options && question.options.length) {
      options = '<div class="qopts">' + question.options.map(function (option) {
        return '<span class="qopt">' + esc(option) + '</span>';
      }).join('') + '</div>';
    }
    return '<div class="qcard">' +
      '<div class="qhead"><span class="qnum">' + num(question.position) + '</span>' +
      '<span class="qkind">' + label + '</span>' +
      '<button class="qedit" type="button" data-act="edit" data-id="' + question.id + '">' + T('عدّل', 'Edit') + '</button></div>' +
      '<p class="qtext">' + esc(question.prompt) + '</p>' + options +
      (question.edited ? '<p class="qedited">' + T('اتعدل بإيدك', 'Edited by you') + '</p>' : '') +
      '</div>';
  }

  function reviewScreen() {
    var exam = S.exam;
    var cards = exam.questions.map(questionRow).join('');
    return '' +
      '<div class="view">' +
        '<p class="tag">' + T('راجع الأسئلة', 'Review the questions') + '</p>' +
        '<h1>' + T('الأسئلة زي ما هتطلع للعيال، من غير إجابات.', 'The questions as the class will see them, without answers.') + '</h1>' +
        '<p class="sub">' + T('عدّلي أي سؤال مش عاجبك. الإجابات بتظهر جوه شاشة التعديل.', 'Fix any question you do not like. Answers show inside the edit screen.') + '</p>' +
        engineLine(exam) +
        '<div class="qlist">' + cards + '</div>' +
        '<button class="btn ghost" type="button" data-act="add">' + T('+ زوّد سؤال بنفسك', '+ Add your own question') + '</button>' +
        '<button class="btn" type="button" data-act="approve">' + T('اعتمد الامتحان', 'Approve the exam') + '</button>' +
        '<p class="hint">' + T('بعد الاعتماد تطلعلك ورقة الأسئلة PDF، ونموذج الإجابة في ملف لوحده.', 'After approving you get the question paper as a PDF, and the answer key in its own file.') + '</p>' +
        '<button class="alt" type="button" data-act="back">' + T('رجوع', 'Back') + '</button>' +
      '</div>';
  }

  function approvedScreen() {
    var exam = S.exam;
    return '' +
      '<div class="view">' +
        '<p class="tag">' + T('معتمد', 'Approved') + '</p>' +
        '<h1>' + T('الامتحان جاهز للطبع.', 'The exam is ready to print.') + '</h1>' +
        '<p class="sub">' + num(exam.questions.length) + T(' أسئلة · ', ' questions · ') + (en() ? LEVEL_EN[exam.difficulty] : LEVEL_AR[exam.difficulty]) + '</p>' +
        engineLine(exam) +
        '<a class="btn" href="' + (cfg.base || '') + '/exams/' + exam.id + '/paper.pdf">' + T('نزّل الامتحان PDF', 'Download the exam PDF') + '</a>' +
        '<p class="hint">' + T('ورقة الأسئلة بس، من غير إجابات', 'The question paper only, without answers') + '</p>' +
        '<a class="btn save" href="' + (cfg.base || '') + '/exams/' + exam.id + '/key.pdf">' + T('نزّل نموذج الإجابة PDF', 'Download the answer key PDF') + '</a>' +
        '<p class="hint">' + T('الإجابات في ملف لوحده، اختياري', 'The answers in their own file, optional') + '</p>' +
        '<button class="btn ghost" type="button" data-act="reopen">' + T('عدّل الأسئلة', 'Edit the questions') + '</button>' +
        '<button class="alt" type="button" data-act="restart">' + T('امتحان تاني', 'Another exam') + '</button>' +
      '</div>';
  }

  function editSheet() {
    var question = S.editing;
    var draft = S.draft;
    if (!question || !draft) return '';
    var body = '';
    if (question.kind === 'mcq') {
      body = '<p class="lbl">' + T('الاختيارات، وعلّمي الإجابة الصح', 'The options, and mark the right one') + '</p>' +
        draft.options.map(function (option, index) {
          return '<div class="optrow">' +
            '<input type="radio" name="right" value="' + index + '"' + (draft.answer === option ? ' checked' : '') + ' data-act="mark-right" data-index="' + index + '">' +
            '<input class="range" type="text" value="' + esc(option) + '" data-opt="' + index + '">' +
            '</div>';
        }).join('');
    } else if (question.kind === 'tf') {
      body = '<p class="lbl">' + T('الإجابة الصح', 'The right answer') + '</p>' +
        '<div class="seg" role="group">' +
          '<button type="button" data-act="tf-answer" data-value="true" aria-pressed="' + (draft.answer === 'true' ? 'true' : 'false') + '">' + T('صح', 'True') + '</button>' +
          '<button type="button" data-act="tf-answer" data-value="false" aria-pressed="' + (draft.answer === 'false' ? 'true' : 'false') + '">' + T('غلط', 'False') + '</button>' +
        '</div>';
    } else {
      body = '<p class="lbl">' + T('الكلمة الناقصة', 'The missing word') + '</p>' +
        '<input class="range" type="text" id="answer" value="' + esc(draft.answer) + '">';
    }
    return '<div class="sheet" role="dialog" aria-modal="true">' +
      '<div class="card">' +
        '<p class="lbl">' + T('نص السؤال', 'Question text') + '</p>' +
        '<textarea class="range" id="qprompt" rows="4">' + esc(draft.prompt) + '</textarea>' +
        body +
        '<button class="btn" type="button" data-act="save-question">' + T('اتحفظ', 'Save') + '</button>' +
        '<button class="btn ghost" type="button" data-act="delete-question">' + T('امسح السؤال', 'Delete the question') + '</button>' +
        '<button class="alt" type="button" data-act="close-sheet">' + T('إلغاء', 'Cancel') + '</button>' +
      '</div>' +
    '</div>';
  }

  function icon(name) {
    if (name === 'book') return '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5Z"/><path d="M4 5.5v15"/></svg>';
    if (name === 'text') return '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 6h16M4 12h12M4 18h8"/></svg>';
    return '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg>';
  }

  function screen() {
    if (S.busy) {
      return '<div class="load"><span class="spin"></span>' + (S.loading || T('بجهّز الأسئلة…', 'Building the questions…')) + '</div>';
    }
    if (S.screen === 'summary') return summaryScreen();
    if (S.screen === 'lesson') return lessonScreen();
    if (S.screen === 'setup') return setupScreen();
    if (S.screen === 'review') return reviewScreen();
    if (S.screen === 'approved') return approvedScreen();
    return startScreen();
  }

  function render() {
    var host = $('#view');
    if (!host) return;
    host.innerHTML = screen() + (S.editing ? editSheet() : '');
    host.focus({ preventScroll: true });
  }

  /* ---------- actions ---------- */

  function rememberTyped() {
    var lesson = $('#lesson');
    if (lesson) S.text = lesson.value;
    var prompt = $('#qprompt');
    if (prompt && S.draft) S.draft.prompt = prompt.value;
    var answer = $('#answer');
    if (answer && S.draft) S.draft.answer = answer.value;
    var options = document.querySelectorAll('[data-opt]');
    if (options.length && S.draft) {
      Array.prototype.forEach.call(options, function (input) {
        S.draft.options[Number(input.getAttribute('data-opt'))] = input.value;
      });
    }
  }

  function loadSummaries() {
    S.screen = 'summary';
    S.loading = T('بجيب ملخصاتك…', 'Loading your summaries…');
    render();
    api('/exams/api/summaries/').then(function (data) {
      S.summaries = data.summaries || [];
      S.loading = '';
      render();
    }).catch(function (error) {
      S.loading = '';
      render();
      toast(error.message);
    });
  }

  function uploadLesson() {
    var file = S.attach;
    if (!file || !window.FMTY_UPLOAD) return;
    S.busy = true;
    S.status = T('بنرفع الملف…', 'Uploading the file…');
    render();
    window.FMTY_UPLOAD.send(file, { base: '', csrf: CSRF }, function (pct) {
      S.status = T('بنرفع الملف… ' + pct + '٪', 'Uploading the file… ' + pct + '%');
      var line = $('.status-line');
      if (line) line.textContent = S.status;
    }).then(function (uploadId) {
      S.busy = false;
      S.status = '';
      S.uploadId = uploadId;
      S.screen = 'setup';
      render();
    }).catch(function (error) {
      S.busy = false;
      S.status = '';
      render();
      toast(error.message);
    });
  }

  function generate() {
    var body = {
      source_kind: S.summaryId ? 'summary' : 'text',
      types: S.types,
      count: Number(S.count),
      difficulty: S.difficulty,
      language: en() ? 'en' : 'ar'
    };
    if (S.summaryId) body.summary_id = S.summaryId;
    else if (S.uploadId) body.upload_id = S.uploadId;
    else body.text = S.text;
    S.busy = true;
    S.loading = T('بجهّز الأسئلة…', 'Building the questions…');
    render();
    api('/exams/api/exams/', { method: 'POST', body: body }).then(function (data) {
      S.exam = data.exam;
      S.busy = false;
      S.screen = 'review';
      render();
    }).catch(function (error) {
      S.busy = false;
      render();
      toast(error.message);
    });
  }

  function saveQuestion() {
    rememberTyped();
    var draft = S.draft;
    if (!draft.prompt.trim()) return toast(T('اكتبي نص السؤال الأول.', 'Write the question first.'));
    var body = { prompt: draft.prompt.trim(), answer: (draft.answer || '').trim() };
    if (S.editing.kind === 'mcq') body.options = draft.options.map(function (option) { return option.trim(); });
    if (!body.answer) return toast(T('اكتبي الإجابة الصح.', 'Write the right answer.'));
    var path = S.editing.id
      ? '/exams/api/exams/' + S.exam.id + '/questions/' + S.editing.id + '/'
      : '/exams/api/exams/' + S.exam.id + '/questions/';
    var method = S.editing.id ? 'PATCH' : 'POST';
    if (!S.editing.id) body.kind = S.editing.kind;
    api(path, { method: method, body: body }).then(function () {
      return api('/exams/api/exams/' + S.exam.id + '/');
    }).then(function (data) {
      S.exam = data.exam;
      S.editing = null;
      S.draft = null;
      render();
    }).catch(function (error) { toast(error.message); });
  }

  function deleteQuestion() {
    if (!S.editing || !S.editing.id) { S.editing = null; S.draft = null; return render(); }
    api('/exams/api/exams/' + S.exam.id + '/questions/' + S.editing.id + '/delete/', { method: 'POST' })
      .then(function (data) {
        S.exam = data.exam;
        S.editing = null;
        S.draft = null;
        render();
      }).catch(function (error) { toast(error.message); });
  }

  function approve() {
    api('/exams/api/exams/' + S.exam.id + '/approve/', { method: 'POST' }).then(function (data) {
      S.exam = data.exam;
      S.screen = 'approved';
      render();
    }).catch(function (error) { toast(error.message); });
  }

  function reopen() {
    api('/exams/api/exams/' + S.exam.id + '/reopen/', { method: 'POST' }).then(function (data) {
      S.exam = data.exam;
      S.screen = 'review';
      render();
    }).catch(function (error) { toast(error.message); });
  }

  function onAction(event) {
    var button = event.target.closest('[data-act]');
    if (!button) return;
    var act = button.getAttribute('data-act');

    if (act === 'pick-summary') return loadSummaries();
    if (act === 'paste-lesson') { S.summaryId = null; S.screen = 'lesson'; return render(); }
    if (act === 'use-summary') {
      S.summaryId = Number(button.getAttribute('data-id'));
      S.screen = 'setup';
      return render();
    }
    if (act === 'lesson-ready') {
      rememberTyped();
      if (S.attach) return uploadLesson();
      if (S.text.trim().length < 40) return toast(T('الصقي نص الدرس كامل، أو ارفعي ملفه.', 'Paste the whole lesson, or attach its file.'));
      S.uploadId = null;
      S.screen = 'setup';
      return render();
    }
    if (act === 'toggle-type') {
      var kind = button.getAttribute('data-kind');
      var index = S.types.indexOf(kind);
      if (index === -1) S.types.push(kind);
      else if (S.types.length > 1) S.types.splice(index, 1);
      else return toast(T('اختاري نوع واحد على الأقل.', 'Pick at least one type.'));
      S.types = KINDS.filter(function (entry) { return S.types.indexOf(entry) !== -1; });
      if (S.count < S.types.length) S.count = S.types.length;
      return render();
    }
    if (act === 'level') { S.difficulty = button.getAttribute('data-level'); return render(); }
    if (act === 'generate') return generate();
    if (act === 'edit') {
      var id = Number(button.getAttribute('data-id'));
      var question = S.exam.questions.filter(function (item) { return item.id === id; })[0];
      if (!question) return;
      S.editing = question;
      S.draft = {
        prompt: question.prompt,
        answer: question.answer,
        options: (question.options || []).slice()
      };
      return render();
    }
    if (act === 'add') {
      S.editing = { id: null, kind: 'fill', position: S.exam.questions.length + 1 };
      S.draft = { prompt: '', answer: '', options: [] };
      return render();
    }
    if (act === 'mark-right') {
      var chosen = Number(button.getAttribute('data-index'));
      rememberTyped();
      S.draft.answer = S.draft.options[chosen] || '';
      return render();
    }
    if (act === 'tf-answer') { S.draft.answer = button.getAttribute('data-value'); return render(); }
    if (act === 'save-question') return saveQuestion();
    if (act === 'delete-question') return deleteQuestion();
    if (act === 'close-sheet') { S.editing = null; S.draft = null; return render(); }
    if (act === 'approve') return approve();
    if (act === 'reopen') return reopen();
    if (act === 'restart') {
      S.exam = null; S.text = ''; S.summaryId = null; S.screen = 'start';
      S.types = KINDS.slice(); S.count = 10; S.difficulty = 'medium';
      return render();
    }
    if (act === 'back') {
      if (S.screen === 'setup' && S.summaryId) { S.screen = 'summary'; return render(); }
      if (S.screen === 'setup') { S.screen = 'lesson'; return render(); }
      if (S.screen === 'review' || S.screen === 'approved') { S.screen = 'setup'; return render(); }
      S.screen = 'start';
      return render();
    }
  }

  function onInput(event) {
    var target = event.target;
    if (target.id === 'count') {
      var value = Number(target.value);
      S.count = isNaN(value) ? 0 : Math.max(1, Math.min(30, value));
      var planNode = $('#plan');
      if (planNode) {
        planNode.textContent = S.types.length
          ? T('هنوزّعهم: ', 'Split as: ') + planLine()
          : T('اختاري نوع واحد على الأقل.', 'Pick at least one type.');
      }
    }
    if (target.id === 'lesson') S.text = target.value;
    if (target.id === 'qprompt' && S.draft) S.draft.prompt = target.value;
    if (target.id === 'answer' && S.draft) S.draft.answer = target.value;
    if (target.hasAttribute && target.hasAttribute('data-opt') && S.draft) {
      var index = Number(target.getAttribute('data-opt'));
      var previous = S.draft.options[index];
      S.draft.options[index] = target.value;
      if (S.draft.answer === previous) S.draft.answer = target.value;
    }
  }

  function boot() {
    var host = $('#view');
    if (!host) return;
    host.addEventListener('click', onAction);
    host.addEventListener('input', onInput);
    host.addEventListener('change', function (event) {
      if (event.target.id !== 'lesson-file') return;
      var file = event.target.files && event.target.files[0];
      if (!file) return;
      S.attach = file;
      S.attachName = file.name;
      S.uploadId = null;
      S.text = '';
      event.target.value = '';
      render();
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
    document.addEventListener('fmty:lang', function () {
      rememberTyped();
      render();
    });
    render();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
