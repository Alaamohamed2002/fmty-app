/* FMTY لخصلي: the interface in Arabic or English.

   The shared contract (same as the exam screens):
     localStorage key 'fmty-lang', values 'ar' | 'en', Arabic by default
     <html lang> and <html dir> follow the choice
     a `fmty:lang` event fires on document with detail.lang after every change

   Only interface words are translated. Lesson text, summaries and anything the person
   typed are never touched: this walks text nodes and swaps a node only when its whole
   text is one of the interface strings below. The page state lives in lakhasly.js and
   is not touched, so switching language keeps whatever is half-typed.
*/
(function () {
  'use strict';
  var KEY = 'fmty-lang';
  var EN = {
    'لخصلي': 'Lakhassly',
    'الأدوات': 'Tools',
    'الرئيسية': 'Home',
    'المحادثات': 'Conversations',
    'ملخصاتي': 'My summaries',
    'ارفع صورة أو PDF، أو الصق الدرس.': 'Upload a photo or a PDF, or paste the lesson.',
    'الصور والـPDF والنص الملصوق كلهم بيتلخصوا، والملخص بيتحفظ في حسابك. اللي بنقراه من الصور ممكن يكون فيه غلط.':
      'Photos, PDFs and pasted text are all summarised, and the summary is kept in your account. Text read from a photo can contain mistakes.',
    'صوّر صفحة': 'Photograph a page',
    'لسه مش متوصل': 'not connected yet',
    'افتح الكاميرا وصوّر من الكتاب': 'Open the camera and shoot the book',
    'ارفع صور': 'Upload photos',
    'من الاستوديو، كام صفحة مع بعض': 'From your gallery, a few pages at once',
    'ارفع PDF': 'Upload a PDF',
    'وتختار الصفحات اللي عايزها': 'and pick the pages you need',
    'الصق النص وابدأ': 'Paste the text and start',
    'طول الملخص': 'Summary length',
    'قصير': 'Short',
    'متوسط': 'Medium',
    'مفصّل': 'Detailed',
    'الصق النص.': 'Paste the text.',
    'اختار الصفحات.': 'Pick the pages.',
    'الصق الدرس هنا، وأنا أطلعلك ملخصه.': 'Paste the lesson here and I will summarise it.',
    'اختار الصفحات اللي في الدرس، مش لازم الملف كله.': 'Pick the pages of the lesson; the whole file is not needed.',
    'نص الدرس': 'Lesson text',
    'الصفحات': 'Pages',
    'الكل': 'All',
    'صفحات محددة': 'Selected pages',
    'اكتب أرقام الصفحات، زي ٣-٦ أو ١،٤،٩': 'Type page numbers, like 3-6 or 1,4,9',
    'الصور': 'Photos',
    'زوّد صور': 'Add more photos',
    'ابدأ من الأول': 'Start over',
    'لخّصلي': 'Summarise',
    'لسه ما اخترتيش': 'nothing picked yet',
    'بلخّص…': 'Summarising…',
    'ثواني.': 'One moment.',
    'بقرا الدرس وبطلّع أهم النقط': 'Reading the lesson and picking the key points',
    'الملخص جاهز.': 'Your summary is ready.',
    'اتحفظ في ملخصاتي': 'Saved to my summaries',
    'احفظ الملخص': 'Save summary',
    'انسخ': 'Copy',
    'اعمل امتحان منه': 'Make an exam from it',
    'ملخص جديد': 'New summary',
    'ملخصاتي.': 'My summaries.',
    'اللي حفظتيه، بعنوان الدرس، من غير ما تدوّري في المحادثات.':
      'What you saved, under the lesson title, without searching through conversations.',
    'دوّر في ملخصاتك': 'Search your summaries',
    'مفيش نتيجة.': 'Nothing found.',
    'لسه محفظتيش ملخصات. بعد أي تلخيص دوسي «احفظ الملخص».':
      'Nothing saved yet. After a summary, press “Save summary”.',
    'امسح الملخص': 'Delete summary',
    'رجوع لملخصاتي': 'Back to my summaries',
    'المحادثات.': 'Conversations.',
    'ارجعي لأي محادثة قديمة وكمّلي من مكان ما وقفتي.': 'Open an older conversation and carry on where you stopped.',
    'دوّر في المحادثات': 'Search conversations',
    'مفيش محادثات لسه. ابدئي بتلخيص أول درس.': 'No conversations yet. Start by summarising a lesson.',
    'كمّلي من مكان ما وقفتي.': 'Carry on where you stopped.',
    'اسألي عن الدرس': 'Ask about the lesson',
    'ابعت': 'Send',
    'رجوع للمحادثات': 'Back to conversations',
    'الملف ده مش صورة': 'That file is not a photo',
    'مش جاهز لسه.': 'Not ready yet.',
    'جرّبي تاني بعد شوية.': 'Try again in a moment.',
    'رجوع': 'Back',
    'اتنسخ': 'Copied',
    'مقدرناش ننسخ، جرّبي تحددي النص': 'Could not copy; try selecting the text',
    'أداة الامتحانات لسه مش متوصلة': 'The exam tool is not connected yet',
    'تمسحي الملخص ده؟': 'Delete this summary?',
    'اتمسح': 'Deleted',
    'النهارده': 'Today',
    'امبارح': 'Yesterday',
    'صفحة': 'page',
    'صفحات': 'pages',
    'صورة': 'photo',
    'صور': 'photos',
    'صفحة مختارة': 'pages picked',
    'مش قادرين نعرف عدد الصفحات': 'We could not read the page count',
    'الملخص': 'Summary',
    'الصفحة': 'Page',
    'صفحات مختارة': 'pages picked',
    'صور مختارة': 'photos picked',
    'نص ملصوق': 'Pasted text',
    'صفحة واحدة': 'one page',
    'تلخيص': 'Summary'
  };
  var AR = {};
  Object.keys(EN).forEach(function (ar) { AR[EN[ar]] = ar; });

  function current() {
    var stored = null;
    try { stored = localStorage.getItem(KEY); } catch (e) {}
    return stored === 'en' ? 'en' : 'ar';
  }

  function translateNode(node, toEn) {
    var text = node.nodeValue;
    var trimmed = text.trim();
    if (!trimmed) return;
    var dict = toEn ? EN : AR;
    var hit = dict[trimmed];
    if (!hit) return;
    var lead = text.slice(0, text.indexOf(trimmed));
    var tail = text.slice(text.indexOf(trimmed) + trimmed.length);
    node.nodeValue = lead + hit + tail;
  }

  function translateAttributes(root, toEn) {
    var dict = toEn ? EN : AR;
    var attrs = ['placeholder', 'aria-label', 'title'];
    Array.prototype.forEach.call(root.querySelectorAll('*'), function (el) {
      attrs.forEach(function (name) {
        var value = el.getAttribute(name);
        if (value && dict[value.trim()]) el.setAttribute(name, dict[value.trim()]);
      });
    });
  }

  function apply(lang) {
    var toEn = lang === 'en';
    var root = document.body;
    if (!root) return;
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    var node = walker.nextNode();
    while (node) { translateNode(node, toEn); node = walker.nextNode(); }
    translateAttributes(root, toEn);

    document.documentElement.lang = toEn ? 'en' : 'ar';
    document.documentElement.dir = toEn ? 'ltr' : 'rtl';
    var titleAr = document.documentElement.getAttribute('data-title-ar') || 'FMTY — لخصلي';
    var titleEn = document.documentElement.getAttribute('data-title-en') || 'FMTY — Lakhassly';
    document.title = toEn ? titleEn : titleAr;
    var globe = document.getElementById('lang-toggle');
    if (globe) {
      globe.setAttribute('aria-label', toEn ? 'Switch to Arabic' : 'التبديل للإنجليزي');
      globe.setAttribute('title', toEn ? 'English' : 'العربية');
    }
    // typed text, messages and summaries follow their own direction, not the interface's
    Array.prototype.forEach.call(document.querySelectorAll('#txt, #askin, .m, .pt, .card.res h2, #view h1'), function (el) {
      if (el.id === 'view' || el.tagName === 'H1') return;
      el.setAttribute('dir', 'auto');
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-lang]'), function (el) {
      el.hidden = el.getAttribute('data-lang') !== (toEn ? 'en' : 'ar');
    });
  }

  var pending = null;
  function schedule(lang) {
    if (pending) clearTimeout(pending);
    pending = setTimeout(function () { pending = null; apply(lang); }, 40);
  }

  var lang = current();
  function announce() {
    document.dispatchEvent(new CustomEvent('fmty:lang', { detail: { lang: lang } }));
  }

  function boot() {
    apply(lang);
    announce();
    // the screen re-renders itself; keep the words in the chosen language
    var view = document.getElementById('view');
    if (view && window.MutationObserver) {
      new MutationObserver(function () { schedule(lang); }).observe(view, { childList: true, subtree: true, characterData: true });
    }
    var globe = document.getElementById('lang-toggle');
    if (globe) {
      globe.addEventListener('click', function () {
        lang = lang === 'en' ? 'ar' : 'en';
        try { localStorage.setItem(KEY, lang); } catch (e) {}
        apply(lang);
        announce();
      });
    }
  }

  window.FMTY_I18N = { get: function () { return lang; }, apply: apply, strings: EN };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
