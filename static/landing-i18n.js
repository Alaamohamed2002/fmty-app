/* FMTY landing page: the same Arabic or English switch as the rest of the app.

   Same contract as lakhli/i18n.js: localStorage 'fmty-lang' ('ar' by default), the
   html lang and dir follow it, and a 'fmty:lang' event fires after each change. This file
   carries the marketing page's own words, because they are longer sentences than the
   interface strings the shared file holds.

   Only this page's own copy is touched. Nothing the person typed is translated.
*/
(function () {
  'use strict';
  var KEY = 'fmty-lang';

  var EN = {
    'FMTY — أدوات للمدرس والطالب: حضّر وذاكر على طريقتك': 'FMTY — tools for teachers and students: prepare and study your way',
    'FMTY — الرئيسية': 'FMTY — Home',
    'FMTY — حضّر وذاكر على طريقتك': 'FMTY — prepare and study your way',
    'روح على المحتوى': 'Skip to the content',
    'المميزات': 'Features',
    'إزاي بيشتغل': 'How it works',
    'لخصلي': 'Lakhassly',
    'اشرحلي': 'Explain it',
    'عننا': 'About us',
    'خروج': 'Sign out',
    'دخول': 'Sign in',
    'تسجيل': 'Create account',
    'تواصل': 'Contact',
    'منّي ليك': 'From me to you',
    'حضّر وذاكر': 'Prepare and study',
    'على طريقتك.': 'your own way.',
    'للمدرس والطالب ولكل اللي بيذاكر حاجة. من ملخص الدرس لحد خطة اليوم.':
      'For teachers, for students, and for anyone studying something. From a lesson summary to the plan for your day.',
    'ابدأ مجانًا': 'Start for free',
    'شوف إزاي بيشتغل': 'See how it works',
    'كل حاجة في مكان واحد.': 'Everything in one place.',
    'تمانية أدوات، كل واحدة بتعمل حاجة واحدة وتعملها كويس.':
      'Eight tools, each one does a single thing and does it well.',
    'التحضير والشرح': 'Preparing and explaining',
    'ابعت نص الدرس، وارجعلك بملخص تقرا منه.': 'Send the lesson text and get a summary you can read from.',
    'عمل امتحان': 'Make an exam',
    'أسئلة جاهزة على الدرس اللي شرحته.': 'Questions ready on the lesson you just taught.',
    'مساعد الشرح': 'Explain it',
    'اسأل في اللي مش فهمته، وهو يفسّره ببساطة.': 'Ask about what you did not follow and get it explained simply.',
    'المذاكرة والتنظيم': 'Studying and organising',
    'خطة المذاكرة': 'Study roadmap',
    'قول له المنهج، ويقولك تبدأ بإيه وبعده إيه.': 'Give it the syllabus and it tells you what comes first and what follows.',
    'خطة اليوم': "Today's plan",
    'قسّم يومك بالساعات واعرف هتخلص امتى.': 'Lay your day out by the hour and know when you finish.',
    'ترتيب المهام': 'Task board',
    'اكتب اللي وراك، وهو يرتبه بالأهم الأول.': 'Write down what is on you and it sorts it by what matters most.',
    'ليك انت': 'For you',
    'رسائل دينية لطيفة': 'Gentle religious words',
    'آية وأذكار وسيرة، تشجّعك من غير ما تزنّ.': 'Quran, adhkar and seerah that lift you without weighing on you.',
    'حاجة تسلّي': 'Something light',
    'لما اليوم يبقى تقيل، حاجة خفيفة تفرّحك.': 'When the day is heavy, something small that picks you up.',
    'من أول خطوة.': 'From the first step.',
    '١': '1',
    '٢': '2',
    '٣': '3',
    'اعمل حساب': 'Create an account',
    'سجّل دخولك، واختار انت مدرس ولا طالب.': 'Sign in, and say whether you are a teacher or a student.',
    'اختار أداة': 'Pick a tool',
    'اختار من الأدوات التمانية اللي على قد شغلك.': 'Pick the one of the eight that fits the work in front of you.',
    'ابدأ شغلك': 'Get to work',
    'كمّل في الأداة اللي اخترتها، وارجع لها في أي وقت.': 'Carry on in the tool you chose, and come back to it any time.',
    'عن FMTY': 'About FMTY',
    'منّي': 'From me',
    'ليك': 'to you',
    'المدرس بيحضّر حصصه، والطالب بيذاكر، وكل واحد بيلف بين تطبيق لكل حاجة. عملنا FMTY عشان الثمانية أدوات تبقى في مكان واحد، من ملخص الدرس لحد خطة اليوم، ويبقى معاك وقت أكتر.':
      'A teacher prepares lessons, a student studies, and everyone runs between an app for every single thing. We built FMTY so the eight tools sit in one place, from a lesson summary to the plan for your day, and so you keep more of your time.',
    'ناقصك إيه في يومك؟': 'What is missing from your day?',
    'احكي لنا عن أداة نفسك تلاقيها هنا.': 'Tell us about a tool you wish were here.',
    'ابعت لنا': 'Send it to us',
    'أدوات للمدرس والطالب، منّي ليك.': 'Tools for teachers and students, from me to you.',
    'رأيك يهمنا': 'Your feedback',
    'الخصوصية': 'Privacy',
    'حسابي': 'My account',
    'النوتس': 'Notes',
    '© ٢٠٢٦ FMTY. كل الحقوق محفوظة.': '© 2026 FMTY. All rights reserved.',
    'أقسام الصفحة': 'Page sections',
    'القائمة': 'Menu',
    'اللغة العربية': 'English',
    'الوضع الفاتح': 'Light mode',
    'تغيير اللغة — قريبًا': 'Switch language',
    'تصميم FMTY الأصلي: شعار معدني لامع بحرف A ذهبي': 'The original FMTY design: a polished metal mark with a gold letter A',
    'تصميم حرف A الذهبي': 'The gold letter A mark',
    'ثمانية أدوات في مكان واحد: ملخص الدرس، امتحان جاهز، مساعد الشرح، خطة المذاكرة، خطة اليوم، ترتيب المهام، رسائل دينية لطيفة، وحاجة تسلّي.':
      'Eight tools in one place: a lesson summary, a ready exam, an explainer, a study roadmap, a plan for the day, a task board, gentle religious words, and something light.',
    'ثمانية أدوات في مكان واحد: ملخص الدرس، امتحان جاهز، مساعد الشرح، خطة المذاكرة، خطة اليوم، ترتيب المهام، رسائل دينية لطيفة، وحاجة تسلّي. للمدرس والطالب.':
      'Eight tools in one place: a lesson summary, a ready exam, an explainer, a study roadmap, a plan for the day, a task board, gentle religious words, and something light. For teachers and students.',
    'ثمانية أدوات في مكان واحد، للمدرس والطالب: من ملخص الدرس لحد خطة اليوم.':
      'Eight tools in one place, for teachers and students: from a lesson summary to the plan for your day.',
    'روابط الفوتر': 'Footer links'
  };
  var AR = {};
  Object.keys(EN).forEach(function (ar) { AR[EN[ar]] = ar; });

  function current() {
    var stored = null;
    try { stored = localStorage.getItem(KEY); } catch (e) {}
    return stored === 'en' ? 'en' : 'ar';
  }

  function swap(node, dict) {
    var text = node.nodeValue;
    var trimmed = text.trim();
    if (!trimmed) return;
    var hit = dict[trimmed];
    if (!hit) return;
    var lead = text.slice(0, text.indexOf(trimmed));
    var tail = text.slice(text.indexOf(trimmed) + trimmed.length);
    node.nodeValue = lead + hit + tail;
  }

  function apply(lang) {
    var toEn = lang === 'en';
    var dict = toEn ? EN : AR;
    var walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
    var node = walker.nextNode();
    while (node) {
      if (node.parentNode && node.parentNode.tagName !== 'SCRIPT' && node.parentNode.tagName !== 'STYLE') swap(node, dict);
      node = walker.nextNode();
    }
    ['placeholder', 'aria-label', 'title', 'content', 'alt'].forEach(function (name) {
      Array.prototype.forEach.call(document.querySelectorAll('[' + name + ']'), function (el) {
        var value = el.getAttribute(name);
        if (value && dict[value.trim()]) el.setAttribute(name, dict[value.trim()]);
      });
    });
    document.documentElement.lang = toEn ? 'en' : 'ar';
    document.documentElement.dir = toEn ? 'ltr' : 'rtl';
    document.title = toEn
      ? 'FMTY — tools for teachers and students: prepare and study your way'
      : 'FMTY — أدوات للمدرس والطالب: حضّر وذاكر على طريقتك';
  }

  function set(lang) {
    try { localStorage.setItem(KEY, lang); } catch (e) {}
    apply(lang);
    document.dispatchEvent(new CustomEvent('fmty:lang', { detail: { lang: lang } }));
  }

  function boot() {
    apply(current());
    var globe = document.querySelector('.xbtn.globe');
    if (globe) {
      globe.addEventListener('click', function () {
        set(current() === 'en' ? 'ar' : 'en');
        globe.setAttribute('aria-label', current() === 'en' ? 'Switch to Arabic' : 'التبديل للإنجليزي');
      });
    }
    document.addEventListener('fmty:lang', function (event) {
      if (event.detail && event.detail.lang) apply(event.detail.lang);
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
