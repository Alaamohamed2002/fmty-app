/* FMTY لخصلي: interactive front end, no dependencies.
   INTEGRATION: set window.FMTY_LAKHASLY_CONFIG before this script loads, with
     adapter: { summarize(req) -> Promise<{title, meta, points:[{k,t}]}>, followUp(conv, text) -> Promise<string> }
     store:   { list(kind) , get(kind,id), save(kind,item), remove(kind,id) }  (kind: 'chats' | 'saved'; each may return a Promise)
   Default adapter and store are DEMO ONLY: fictional text, in memory, nothing is sent anywhere. */
(function () {
  'use strict';
  var cfg = window.FMTY_LAKHASLY_CONFIG || {};
  // where the app's own server is, and the token its own calls need
  var SERVER = window.FMTY_LAKHASLY_SERVER || { base: '', csrf: '' };
  var $ = function (s) { return document.querySelector(s); };
  var view = $('#view');
  var root = document.documentElement;

  /* theme (same key as the rest of the site) */
  function setTheme(t, persist) { root.dataset.theme = t; var m = $('#theme-color'); if (m) m.setAttribute('content', t === 'light' ? '#f4f5f7' : '#0b0c10'); if (persist) { try { localStorage.setItem('fmty-theme', t); } catch (e) {} } }
  setTheme(root.dataset.theme, false);
  $('#theme-toggle').addEventListener('click', function () { setTheme(root.dataset.theme === 'light' ? 'dark' : 'light', true); });

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  var ICON = {
    cam: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 8h3l1.5-2h7L17 8h3v11H4Z"/><circle cx="12" cy="13" r="3.6"/></svg>',
    img: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><circle cx="9" cy="10" r="1.7"/><path d="m4 17 5-4.5 4 3.5 3-2.5 4 3.5"/></svg>',
    pdf: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8Zm0 0v5h5M9 13h6m-6 4h4"/></svg>',
    chat: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 14.5a3.5 3.5 0 0 1-3.5 3.5H9l-4.5 3V6.5A3.5 3.5 0 0 1 8 3h8.5A3.5 3.5 0 0 1 20 6.5Z"/></svg>',
    mark: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 4h10a1 1 0 0 1 1 1v15l-6-4-6 4V5a1 1 0 0 1 1-1Z"/></svg>',
    srch: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4 4"/></svg>',
    lft: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 6-6 6 6 6"/></svg>',
    x: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>',
    arr: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 12H5m6-6-6 6 6 6"/></svg>'
  };

  /* ---------- DEMO adapter and store (fictional, in memory) ---------- */
  var DEMO_POINTS = [
    { k: 'الفكرة', t: 'النبات بيحوّل ضوء الشمس والماء وثاني أكسيد الكربون لسكر وأكسجين.' },
    { k: 'مكانه', t: 'في البلاستيدات الخضراء جوه ورقة النبات.' },
    { k: 'اللي بيحتاجه', t: 'ضوء، وماء من الجذور، وثاني أكسيد الكربون من الهواء.' },
    { k: 'الناتج', t: 'جلوكوز يخزّنه النبات، وأكسجين يخرج في الهواء.' }
  ];
  var demoAdapter = {
    demo: true,
    summarize: function (req) {
      return new Promise(function (res) {
        setTimeout(function () {
          var n = req.length === 'short' ? 2 : req.length === 'long' ? 4 : 3;
          res({ title: 'مثال: البناء الضوئي', meta: describe(req) + ' · ' + ({ short: 'قصير', medium: 'متوسط', long: 'مفصّل' }[req.length]), points: DEMO_POINTS.slice(0, n), demo: true });
        }, 900);
      });
    },
    followUp: function () { return Promise.resolve('ده رد تجريبي. لما الأداة تتوصل، هرد عليكي من الدرس نفسه.'); }
  };
  var mem = {
    chats: [
      { id: 'c1', title: 'مثال: درس البناء الضوئي', when: 'النهارده', count: 3, msgs: [{ r: 'u', t: 'لخصلي صفحات ٣ لـ ٦' }, { r: 'a', points: DEMO_POINTS }, { r: 'u', t: 'ممكن تبسّط الجزء التاني؟' }] },
      { id: 'c2', title: 'مثال: سؤال عن الجذور', when: 'النهارده', count: 2, msgs: [{ r: 'u', t: 'الجذور بتعمل إيه؟' }, { r: 'a', text: 'الجذور بتمتص الماء والأملاح من التربة. (رد تجريبي)' }] },
      { id: 'c3', title: 'مثال: الدورة الدموية', when: 'امبارح', count: 2, msgs: [{ r: 'u', t: 'لخصلي الدورة الدموية' }, { r: 'a', points: [{ k: 'الفكرة', t: 'القلب بيضخ الدم في الشرايين ويرجع من الأوردة.' }] }] }
    ],
    saved: [
      { id: 's1', title: 'مثال: البناء الضوئي', meta: 'صفحات ٣ لـ ٦ · متوسط · النهارده', points: DEMO_POINTS.slice(0, 3) },
      { id: 's2', title: 'مثال: الدورة الدموية', meta: '٥ صفحات · قصير · امبارح', points: [{ k: 'الفكرة', t: 'القلب بيضخ الدم في الشرايين ويرجع من الأوردة.' }] },
      { id: 's3', title: 'مثال: قوانين نيوتن', meta: '٨ صفحات · مفصّل · من يومين', points: [{ k: 'القانون الأول', t: 'الجسم بيفضل على حالته لحد ما قوة تأثر عليه.' }] }
    ]
  };
  var demoStore = {
    list: function (k) { return mem[k].slice(); },
    get: function (k, id) { return mem[k].filter(function (x) { return x.id === id; })[0] || null; },
    save: function (k, item) { var i = mem[k].map(function (x) { return x.id; }).indexOf(item.id); if (i < 0) mem[k].unshift(item); else mem[k][i] = item; return item; },
    remove: function (k, id) { mem[k] = mem[k].filter(function (x) { return x.id !== id; }); }
  };
  var adapter = cfg.adapter || demoAdapter, store = cfg.store || demoStore;
  var isDemo = !cfg.adapter;
  if (!isDemo) { var dn = $('#demo-note'); if (dn) dn.remove(); }
  function P(v) { return v && typeof v.then === 'function' ? v : Promise.resolve(v); }

  /* ---------- state ---------- */
  var S = { files: [], kind: null, text: '', pagesTotal: 0, sel: {}, mode: 'some', length: 'medium', from: '', to: '', result: null, saved: false, convId: null, token: 0 };
  function reset() { S.files.forEach(function (f) { if (f.url) URL.revokeObjectURL(f.url); }); S.files = []; S.kind = null; S.text = ''; S.pagesTotal = 0; S.sel = {}; S.mode = 'some'; S.length = 'medium'; S.from = ''; S.to = ''; S.result = null; S.saved = false; S.convId = null; }
  function toast(msg) { var t = document.createElement('div'); t.className = 'toast'; t.setAttribute('role', 'status'); t.textContent = msg; document.body.appendChild(t); setTimeout(function () { t.remove(); }, 2600); }
  var AR = '٠١٢٣٤٥٦٧٨٩';
  /* the server refuses these too; saying it here saves her a long upload */
  var MAX_IMAGE_BYTES = 12 * 1024 * 1024;
  var SUMMARY_TIMEOUT_MS = 300000;
  function n2a(n) { return String(n).replace(/\d/g, function (d) { return AR[d]; }); }
  function selList() { return Object.keys(S.sel).map(Number).sort(function (a, b) { return a - b; }); }
  function describe(req) {
    if (req.kind === 'text') return 'نص ملصوق';
    if (req.kind === 'images') return n2a(req.files.length) + (req.files.length === 1 ? ' صورة' : ' صور');
    return 'الملف كله';
  }

  /* ---------- pdf page count, read from a bounded slice of the file ----------
     Reading the whole file as text blocked the page on a big scan, which is what made
     «لخصلي» spin with no result. Only the start and the end of the file are read: the
     page tree and the trailer both live there. If the count cannot be found, 0 means
     "unknown" and the range the person types is checked on the server instead. */
  function countPdfPages(file) {
    return new Promise(function (res) {
      var CHUNK = 512 * 1024;
      var parts = [];
      var start = file.slice(0, CHUNK);
      var end = file.size > CHUNK ? file.slice(Math.max(0, file.size - CHUNK)) : null;
      var done = 0, total = end ? 2 : 1;
      function finish() {
        done += 1;
        if (done < total) return;
        try {
          var s = parts.join('');
          var c = s.match(/\/Count\s+(\d+)/g), best = 0;
          (c || []).forEach(function (x) { var v = parseInt(x.replace(/\D/g, ''), 10); if (v > best) best = v; });
          if (!best) {
            var m = s.match(/\/Type\s*\/Page(?![s\w])/g);
            best = m ? m.length : 0;
          }
          res(best || 0);
        } catch (e) { res(0); }
      }
      function read(blob, index) {
        var r = new FileReader();
        r.onerror = finish;
        r.onload = function () { parts[index] = r.result; finish(); };
        r.readAsText(blob, 'latin1');
      }
      read(start, 0);
      if (end) read(end, 1);
    });
  }

  function parseRange(str, max) {
    var out = {}, ok = true;
    String(str).replace(/[٠-٩]/g, function (d) { return AR.indexOf(d); }).split(/[,،\s]+/).filter(Boolean).forEach(function (p) {
      var m = p.match(/^(\d+)(?:-(\d+))?$/); if (!m) { ok = false; return; }
      var a = +m[1], b = m[2] ? +m[2] : a; if (a > b || a < 1 || (max && b > max)) { ok = false; return; }
      for (var i = a; i <= b; i++) out[i] = 1;
    });
    return ok ? out : null;
  }

  /* ---------- views ---------- */
  function setView(html, tab) {
    view.innerHTML = '<div class="view">' + html + '</div>';
    $('#tab-chats').toggleAttribute('aria-current', tab === 'chats'); $('#tab-saved').toggleAttribute('aria-current', tab === 'saved');
    if (tab === 'chats') $('#tab-chats').setAttribute('aria-current', 'page'); if (tab === 'saved') $('#tab-saved').setAttribute('aria-current', 'page');
    if (tab !== 'chats') $('#tab-chats').removeAttribute('aria-current'); if (tab !== 'saved') $('#tab-saved').removeAttribute('aria-current');
    var h = view.querySelector('h1'); if (h) { h.setAttribute('tabindex', '-1'); }
  }
  function head(t, s) { return '<div class="tag">لخصلي</div><h1>' + esc(t) + '</h1><p class="sub">' + esc(s) + '</p>'; }

  function vUpload() {
    setView(head('ارفع صورة أو PDF، أو الصق الدرس.', 'الصور والـPDF والنص الملصوق كلهم بيتلخصوا، والملخص بيتحفظ في حسابك. اللي بنقراه من الصور ممكن يكون فيه غلط.') +
      '<div class="card"><div class="opts">' +
      '<label class="opt main"><span class="oi">' + ICON.cam + '</span><span><b>صوّر صفحة</b><span class="d">افتح الكاميرا وصوّر من الكتاب</span></span><input type="file" accept="image/*" capture="environment" data-pick="camera" aria-label="صوّر صفحة"></label>' +
      '<label class="opt"><span class="oi">' + ICON.img + '</span><span><b>ارفع صور</b><span class="d">من الاستوديو، كام صفحة مع بعض</span></span><input type="file" accept="image/*" multiple data-pick="images" aria-label="ارفع صور"></label>' +
      '<label class="opt"><span class="oi">' + ICON.pdf + '</span><span><b>ارفع PDF</b><span class="d">الملف كله زي ما هو، مهما كان حجمه</span></span><input type="file" accept="application/pdf,.pdf" data-pick="pdf" aria-label="ارفع PDF"></label>' +
      '</div></div><button class="alt" type="button" data-act="paste">الصق النص وابدأ</button>');
  }
  function lengthSeg() {
    return '<div class="lbl"><span>طول الملخص</span></div><div class="seg" role="group" aria-label="طول الملخص">' +
      [['short', 'قصير'], ['medium', 'متوسط'], ['long', 'مفصّل']].map(function (p) { return '<button type="button" data-len="' + p[0] + '" aria-pressed="' + (S.length === p[0]) + '">' + p[1] + '</button>'; }).join('') + '</div>';
  }
  function canGo() {
    if (S.kind === 'text') return S.text.trim().length > 0;
    if (S.kind === 'images') return S.files.length > 0;
    if (S.kind === 'pdf') return S.files.length > 0;
    return false;
  }
  function vPages() {
    var body = head(S.kind === 'text' ? 'الصق النص.' : 'الملف جاهز.', S.kind === 'text' ? 'الصق الدرس هنا، وأنا أطلعلك ملخصه.' : 'هيتلخص الملف كله زي ما هو. مش محتاج تختار صفحات.') + '<div class="card">';
    if (S.kind === 'text') {
      body += '<label class="sr" for="txt">نص الدرس</label><textarea class="range" id="txt" placeholder="الصق نص الدرس هنا">' + esc(S.text) + '</textarea>';
    } else if (S.kind === 'pdf') {
      var f = S.files[0];
      body += '<div class="file"><span class="fi">PDF</span><div><b>' + esc(f.name) + '</b><small>' + (S.pagesTotal ? n2a(S.pagesTotal) + ' صفحة' : 'ملف PDF') + ' · ' + fileSize(f.file.size) + '</small></div><button class="x" type="button" data-act="clear" aria-label="شيل الملف">' + ICON.x + '</button></div>';
      body += '<p class="hint">بنقرا الملف كله على السيرفر. لو الملف مصوّر (سكانر) بياخد وقت أطول.</p>';
    } else {
      body += '<div class="lbl" style="margin-top:0"><span>الصور</span><em id="selcount">' + n2a(S.files.length) + ' صور</em></div><div class="pages" id="grid">';
      S.files.forEach(function (f, i) { body += '<span class="pg" aria-label="صورة ' + n2a(i + 1) + '"><img src="' + f.url + '" alt=""><n>' + n2a(i + 1) + '</n></span>'; });
      body += '</div><label class="opt" style="margin-top:12px;min-height:52px"><span class="oi" style="width:36px;height:36px">+</span><span><b style="font-size:14px">زوّد صور</b></span><input type="file" accept="image/*" multiple data-pick="more" aria-label="زوّد صور"></label>';
      body += '<button class="alt" type="button" data-act="clear">ابدأ من الأول</button>';
    }
    body += lengthSeg() + '<button class="btn" type="button" id="go">لخّصلي ' + ICON.arr + '</button></div>';
    setView(body);
    updateCount();
  }
  function arabicDigits(value) {
    return String(value || '').replace(/[٠-٩]/g, function (d) { return AR.indexOf(d); }).replace(/[^0-9]/g, '');
  }
  function fileSize(bytes) {
    if (!bytes) return '';
    var mb = bytes / (1024 * 1024);
    return mb >= 1 ? n2a(Math.round(mb)) + ' ميجا' : n2a(Math.max(1, Math.round(bytes / 1024))) + ' كيلو';
  }
  function updateCount() {
    var c = $('#selcount'), n = selList().length;
    if (c) c.textContent = n ? n2a(n) + (S.kind === 'images' ? ' صور مختارة' : ' صفحات مختارة') : 'لسه ما اخترتيش';
    var g = $('#go'); if (g) g.disabled = !canGo();
    Array.prototype.forEach.call(view.querySelectorAll('[data-pg]'), function (b) { b.setAttribute('aria-pressed', String(!!S.sel[b.dataset.pg])); });
  }
  function vLoading(line) {
    setView(head('بلخّص…', 'ثواني.') + '<div class="card"><div class="load" role="status"><span class="spin"></span><span id="loadline">' + esc(line || 'بقرا الدرس وبطلّع أهم النقط') + '</span></div></div>');
  }
  function loadLine(text) { var el = $('#loadline'); if (el) el.textContent = text; }
  function ptsHtml(pts) { return pts.map(function (p) { return '<div class="pt"><span><b>' + esc(p.k) + ':</b> ' + esc(p.t) + '</span></div>'; }).join(''); }
  function vResult() {
    var r = S.result;
    setView(head('الملخص جاهز.', r.meta) + '<div class="card res"><h2>' + esc(r.title) + '</h2>' + (r.demo ? '<div class="meta">ملخص تجريبي بمحتوى مثال، مش من ملفك</div>' : '') + ptsHtml(r.points) +
      '<button class="btn save" type="button" data-act="save" aria-pressed="' + S.saved + '">' + ICON.mark + '<span>' + (S.saved ? 'اتحفظ في ملخصاتي' : 'احفظ الملخص') + '</span></button>' +
      '<div class="act"><button class="btn ghost" type="button" data-act="copy">انسخ</button><button class="btn ghost" type="button" data-act="notes">احفظه في النوتس</button><button class="btn ghost" type="button" data-act="exam">اعمل امتحان منه</button></div>' +
      '<button class="btn ghost" type="button" data-act="new">ملخص جديد</button></div>' +
      '<p class="hint">المحادثة دي اتحفظت في <a href="#/chats" style="color:var(--lt);font-weight:700">المحادثات</a>. الحفظ في «ملخصاتي» بيحصل لما تدوسي «احفظ الملخص».</p>');
  }
  function row(icon, title, small, d2, href) {
    return '<a class="item" href="' + href + '"><span class="oi">' + icon + '</span><span style="flex:1;min-width:0"><b>' + esc(title) + '</b><small>' + esc(small) + '</small>' + (d2 ? '<span class="d2" style="display:block">' + esc(d2) + '</span>' : '') + '</span><span class="chev">' + ICON.lft + '</span></a>';
  }
  function vSaved(q) {
    P(store.list('saved')).then(function (items) {
      var f = (q || '').trim(); if (f) items = items.filter(function (x) { return (x.title + ' ' + x.meta).indexOf(f) > -1; });
      setView(head('ملخصاتي.', 'اللي حفظتيه، بعنوان الدرس، من غير ما تدوّري في المحادثات.') +
        '<div class="search">' + ICON.srch + '<label class="sr" for="q">دوّر في ملخصاتك</label><input id="q" type="search" placeholder="دوّر في ملخصاتك" value="' + esc(q || '') + '"></div>' +
        (items.length ? '<div class="card list">' + items.map(function (x) { return row(ICON.mark, x.title, x.meta, x.points[0] ? x.points[0].t : '', '#/saved/' + x.id); }).join('') + '</div>' : '<div class="card"><p class="empty">' + (f ? 'مفيش نتيجة.' : 'لسه محفظتيش ملخصات. بعد أي تلخيص دوسي «احفظ الملخص».') + '</p></div>') +
        (isDemo ? '<p class="hint">أمثلة تجريبية بمحتوى مش حقيقي</p>' : ''), 'saved');
      var qi = $('#q'); if (qi && q) { qi.focus(); qi.setSelectionRange(qi.value.length, qi.value.length); }
    });
  }
  function vSavedOne(id) {
    P(store.get('saved', id)).then(function (x) {
      if (!x) { location.hash = '#/saved'; return; }
      setView('<div class="tag">ملخصاتي</div><h1>' + esc(x.title) + '</h1><p class="sub">' + esc(x.meta) + '</p><div class="card res">' + ptsHtml(x.points) +
        '<div class="act"><button class="btn ghost" type="button" data-act="copy1">انسخ</button><button class="btn ghost" type="button" data-act="notes1">احفظه في النوتس</button><button class="btn ghost" type="button" data-act="del" data-id="' + esc(x.id) + '">امسح الملخص</button></div></div><a class="alt" href="#/saved">رجوع لملخصاتي</a>', 'saved');
      view._cur = x;
    });
  }
  function vChats(q) {
    P(store.list('chats')).then(function (items) {
      var f = (q || '').trim(); if (f) items = items.filter(function (x) { return x.title.indexOf(f) > -1; });
      var groups = {}; items.forEach(function (x) { (groups[x.when] = groups[x.when] || []).push(x); });
      var html = Object.keys(groups).map(function (g) { return '<div class="sec">' + esc(g) + '</div><div class="card list">' + groups[g].map(function (x) { return row(ICON.chat, x.title, n2a(x.count) + ' رسايل', '', '#/chat/' + x.id); }).join('') + '</div>'; }).join('');
      setView(head('المحادثات.', 'ارجعي لأي محادثة قديمة وكمّلي من مكان ما وقفتي.') +
        '<div class="search">' + ICON.srch + '<label class="sr" for="q">دوّر في المحادثات</label><input id="q" type="search" placeholder="دوّر في المحادثات" value="' + esc(q || '') + '"></div>' +
        (html || '<div class="card"><p class="empty">' + (f ? 'مفيش نتيجة.' : 'مفيش محادثات لسه. ابدئي بتلخيص أول درس.') + '</p></div>') + (isDemo ? '<p class="hint">أمثلة تجريبية بمحتوى مش حقيقي</p>' : ''), 'chats');
      var qi = $('#q'); if (qi && q) { qi.focus(); qi.setSelectionRange(qi.value.length, qi.value.length); }
    });
  }
  function msgHtml(m) { return m.r === 'u' ? '<div class="m u">' + esc(m.t) + '</div>' : '<div class="m a">' + (m.points ? ptsHtml(m.points) : esc(m.text)) + '</div>'; }
  function vChat(id) {
    P(store.get('chats', id)).then(function (c) {
      if (!c) { location.hash = '#/chats'; return; }
      S.convId = c.id;
      setView('<div class="tag">المحادثات</div><h1>' + esc(c.title) + '</h1><p class="sub">كمّلي من مكان ما وقفتي.</p><div class="card"><div class="msgs" id="msgs">' + c.msgs.map(msgHtml).join('') + '</div>' +
        '<form class="ask" id="ask"><label class="sr" for="askin">اكتبي سؤالك</label><input class="range" id="askin" placeholder="اسألي عن الدرس" autocomplete="off"><button class="btn" type="submit">ابعت</button></form></div><a class="alt" href="#/chats">رجوع للمحادثات</a>', 'chats');
    });
  }

  /* ---------- router ---------- */
  function route() {
    var h = location.hash.replace(/^#\/?/, '').split('/'); var r = h[0] || '', id = h[1];
    S.token++;
    if (r === 'saved') return id ? vSavedOne(id) : vSaved();
    if (r === 'chats') return vChats();
    if (r === 'chat') return vChat(id);
    if (r === 'pages' && S.kind) return vPages();
    if (r === 'result' && S.result) return vResult();
    if (r !== '') { location.hash = '#/'; return; }
    vUpload();
  }
  window.addEventListener('hashchange', route);

  /* ---------- events ---------- */
  function addFiles(list, kind, more) {
    var arr = Array.prototype.slice.call(list || []); if (!arr.length) return;
    if (kind === 'pdf') {
      reset(); S.kind = 'pdf'; S.files = [{ name: arr[0].name, file: arr[0] }]; S.mode = 'all';
      countPdfPages(arr[0]).then(function (n) { S.pagesTotal = n; location.hash = '#/pages'; if (location.hash === '#/pages') vPages(); });
      return;
    }
    if (!more) reset(); S.kind = 'images';
    arr.forEach(function (f) {
      if (!/^image\//.test(f.type)) return;
      if (f.size > MAX_IMAGE_BYTES) { toast('صورة أكبر من ١٢ ميجا: ' + f.name); return; }
 S.files.push({ name: f.name, file: f, url: URL.createObjectURL(f) }); S.sel[S.files.length] = 1; });
    if (!S.files.length) { S.kind = null; toast('الملف ده مش صورة'); return; }
    if (location.hash === '#/pages') vPages(); else location.hash = '#/pages';
  }
  view.addEventListener('change', function (e) {
    var t = e.target;
    if (t.dataset && t.dataset.pick) { addFiles(t.files, t.dataset.pick === 'pdf' ? 'pdf' : 'images', t.dataset.pick === 'more'); t.value = ''; }
  });
  view.addEventListener('input', function (e) {
    var t = e.target;
    if (t.id === 'txt') { S.text = t.value; updateCount(); }
    if (t.id === 'q') { var cur = location.hash.indexOf('#/chats') === 0 ? vChats : vSaved; cur(t.value); }
  });
  function run() {
    var req = { kind: S.kind, files: S.files.map(function (f) { return f.file; }), text: S.text, pages: [], mode: 'all', length: S.length };
    req.onProgress = function (pct) {
      if (pct < 100) loadLine('بنرفع الملف… ' + n2a(pct) + '٪');
      else loadLine('الملف وصل. بنقراه دلوقتي…');
    };
    var tk = ++S.token; vLoading();
    /* A phone uploading a big file can sit here for minutes. Say what is happening,
       and stop waiting on our own if nothing comes back. */
    var timer = setTimeout(function () {
      if (tk !== S.token) return;
      S.token += 1;
      setView(head('خد وقت أطول من المتوقع.', 'الملف كبير، أو النت فصل في النص. جرّبي تاني لما النت يبقى أحسن.') +
        '<div class="card"><button class="btn" type="button" data-act="new">رجوع</button></div>');
    }, SUMMARY_TIMEOUT_MS);
    P(adapter.summarize(req)).then(function (r) {
      clearTimeout(timer);
      if (tk !== S.token) return;
      S.result = r; S.saved = false;
      var id = 'c' + Date.now(); S.convId = id;
      P(store.save('chats', { id: id, title: r.title, when: 'النهارده', count: 2, msgs: [{ r: 'u', t: 'لخصلي ' + r.meta }, { r: 'a', points: r.points }] }));
      location.hash = '#/result'; if (location.hash === '#/result') vResult();
    }).catch(function (err) {
      clearTimeout(timer);
      if (tk !== S.token) return;
      var message = (err && err.message) || 'جرّبي تاني بعد شوية.';
      if (err && err.status === 400 && !err.code) message = 'السيرفر رفض الملف. جرّبي تاني بعد شوية.';
      if (err && err.name === 'TypeError') message = 'الاتصال فصل أثناء الرفع. جرّبي تاني والنت أحسن.';
      setView(head('مش جاهز لسه.', message) + '<div class="card"><button class="btn" type="button" data-act="new">رجوع</button></div>');
    });
  }
  view.addEventListener('click', function (e) {
    var b = e.target.closest('button,[data-pg]'); if (!b) return;
    var d = b.dataset;
    if (d.len) { S.length = d.len; Array.prototype.forEach.call(view.querySelectorAll('[data-len]'), function (x) { x.setAttribute('aria-pressed', String(x.dataset.len === S.length)); }); return; }
    if (b.id === 'go') return run();
    switch (d.act) {
      case 'paste': reset(); S.kind = 'text'; return vPages(), (location.hash = '#/pages');
      case 'clear': case 'new': reset(); if (location.hash === '#/') vUpload(); else location.hash = '#/'; return;
      case 'save':
        if (S.saved) { location.hash = '#/saved'; return; }
        P(store.save('saved', { id: 's' + Date.now(), title: S.result.title, meta: S.result.meta, points: S.result.points })).then(function () { S.saved = true; vResult(); toast('اتحفظ في ملخصاتي'); });
        return;
      case 'notes': case 'notes1':
        var noteSource = d.act === 'notes' ? S.result : view._cur; if (!noteSource) return;
        var noteBody = (noteSource.points || []).map(function (p) { return p.k + ': ' + p.t; }).join('\n');
        fetch((SERVER.base || '') + '/notes/api/create/', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-CSRFToken': SERVER.csrf, Accept: 'application/json' },
          credentials: 'same-origin',
          body: JSON.stringify({ title: noteSource.title || 'نوتة من لخصلي', body: noteBody, source: 'summary', lesson: noteSource.title || '' })
        }).then(function (r) { return r.json().then(function (data) { if (!r.ok) throw new Error(data.message || 'حصلت مشكلة.'); return data; }); })
          .then(function () { toast('اتحفظ في النوتس — تفتحيه من «النوتس»'); })
          .catch(function (e) { toast(e.message || 'مقدرناش نحفظ النوتة'); });
        return;
      case 'copy': case 'copy1':
        var src = d.act === 'copy' ? S.result : view._cur; if (!src) return;
        var txt = src.title + '\n' + src.points.map(function (p) { return '- ' + p.k + ': ' + p.t; }).join('\n');
        (navigator.clipboard ? navigator.clipboard.writeText(txt) : Promise.reject()).then(function () { toast('اتنسخ'); }, function () { toast('مقدرناش ننسخ، جرّبي تحددي النص'); });
        return;
      case 'exam': document.dispatchEvent(new CustomEvent('fmty:exam-from-summary', { detail: S.result })); toast('أداة الامتحانات لسه مش متوصلة'); return;
      case 'del': if (confirm('تمسحي الملخص ده؟')) { P(store.remove('saved', d.id)).then(function () { toast('اتمسح'); location.hash = '#/saved'; }); } return;
    }
  });
  view.addEventListener('submit', function (e) {
    if (e.target.id !== 'ask') return; e.preventDefault();
    var inp = $('#askin'), v = inp.value.trim(); if (!v) return;
    P(store.get('chats', S.convId)).then(function (c) {
      c.msgs.push({ r: 'u', t: v }); inp.value = ''; $('#msgs').insertAdjacentHTML('beforeend', msgHtml({ r: 'u', t: v }));
      P(adapter.followUp(c, v)).then(function (a) { c.msgs.push({ r: 'a', text: a }); c.count = c.msgs.length; P(store.save('chats', c)); $('#msgs').insertAdjacentHTML('beforeend', msgHtml({ r: 'a', text: a })); });
    });
  });

  window.FMTY_LAKHASLY = { route: route, state: S };
  route();
})();
