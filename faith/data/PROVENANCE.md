# FMTY religious content — provenance

Prepared 12 December 2026. Three JSON files, all self-contained: the app needs no network at runtime.

| File | What it holds | Source | Licence |
| --- | --- | --- | --- |
| `quran_uthmani.json` | Full Quran, Uthmani script, 114 surahs / 6236 ayahs | Tanzil Project, Quran text v1.1 (Feb 2021) | Tanzil Terms of Use — verbatim copying allowed with attribution and a link to tanzil.net |
| `adhkar_hisn_al_muslim.json` | Hisn al-Muslim: أذكار الصباح والمساء (24), أذكار النوم (13), الأذكار بعد السلام من الصلاة (8) | Print edition of حصن المسلم (Sa'id b. Ali b. Wahf al-Qahtani), مطبعة سفير, 152 pp., as digitised on shamela.ws/book/31307 | No licence stated by the edition or by shamela.ws — see the caveat below |
| `hadith_bukhari_muslim.json` | 20 short hadith, 10 from Sahih al-Bukhari and 10 from Sahih Muslim | sunnah.com, one page per hadith | Classical texts, public domain; sunnah.com was used only to read and check them |

## 1. Quran — `quran_uthmani.json`

**Source.** Downloaded from the Tanzil Project on 12 Dec 2026:
`https://tanzil.net/pub/download/index.php?quranType=uthmani&outType=txt-2&marks=true&sajdah=true&alef=true&agree=true`
(type: Uthmani; format: text with aya numbers; pause marks and sajdah signs included; rub-el-hizb signs not included). The file is `surah|ayah|text`, one ayah per line, and still carries Tanzil's own copyright block: "Tanzil Quran Text (Uthmani, Version 1.1), Copyright (C) 2007-2026 Tanzil Project". The exact download URL is stored in `meta.source_file`.

Surah names, ayah counts, revelation type and transliterated names come from Tanzil's own metadata file:
`https://tanzil.net/res/text/metadata/quran-data.xml` (marked `license="cc-by"`).

**Licence.** Tanzil's Terms of Use on the download page (`https://tanzil.net/download/`) say: "Permission is granted to copy and distribute verbatim copies of the Quran text provided here, but changing the text is not allowed. The text can be used in any website or application, provided that its source (Tanzil Project) is clearly indicated, and a link is made to tanzil.net to enable users to keep track of changes." The file keeps that notice in `meta.license`, `meta.copyright` and `meta.attribution_ar` ("المصدر: مشروع تنزيل — tanzil.net"). If the app shows Quran text it should show that attribution with a link.

**How it was checked.**
- 114 surahs, 6236 ayahs, and every surah's ayah count equals the count in Tanzil's metadata file (asserted in the build script, which fails if any surah is short or long).
- Ayah numbers run 1..n inside each surah with no gaps; the global number runs 1..6236.
- The text is copied as-is: the build reads the Tanzil file and splits on `|`, and nothing else touches the strings. A separate pass re-read the raw file and compared all 6236 ayahs against the JSON: 0 mismatches.
- Cross-check against a second distribution of the same Tanzil text, the Al Quran Cloud `quran-uthmani` edition (`https://api.alquran.cloud/v1/quran/quran-uthmani`): 2561 ayahs are byte-identical, and 5960 of 6236 are identical once pause marks and diacritics are ignored. The remaining 276 differ only in orthographic option — this file keeps Tanzil's special lam+hamza+alef ligature (ٱلْـَٔاخِرَة) where that edition writes ٱلْءَاخِرَة. No ayah content differs.
- The basmala is part of the first ayah of every surah except At-Tawba, exactly as in the Tanzil file; it is not a separate ayah. This is stated in `meta.note` so the app does not render it twice.


## 2. Adhkar — `adhkar_hisn_al_muslim.json`

**Source.** The print edition of حصن المسلم (د. سعيد بن علي بن وهف القحطاني, مطبعة سفير، الرياض، توزيع مؤسسة الجريسي، 152 صفحة, "ترقيم الكتاب موافق للمطبوع"), as digitised by المكتبة الشاملة: `https://shamela.ws/book/31307`.

Only three chapters were taken: 25 (الأذكار بعد السلام من الصلاة, printed pp. 46-51), 27 (أذكار الصباح والمساء, pp. 54-68) and 28 (أذكار النوم, pp. 68-76). Each chapter was read page by page from `https://shamela.ws/book/31307/45` through `/75`; every item carries the printed page numbers and the URL of the page it starts on.

**What is in each item.** `text` is the printed text of the dhikr, verbatim. The book's footnote markers (the small ١ ٢ ٣ in parentheses) were removed from the running text and their notes moved to `footnotes` — those notes are the author's own takhrij (البخاري، مسلم، أبو داود، الترمذي… with book/volume and hadith number) plus his commentary, e.g. the evening wording of a morning dhikr. `number_in_book` is the book's continuous number (66-73, 75-98, 99-111), `number_in_chapter` is the number inside the chapter.

**How it was checked.**
- Item counts match the book: 8 + 24 + 13. They also match the independent hisnmuslim.com digital edition of the same book (`https://www.hisnmuslim.com/api/ar/25.json`, `/27.json`, `/28.json`): 8, 24, 13, in the same order.
- Every one of the 45 texts was compared character-for-character (diacritics stripped) against that second digitisation. 39 of 45 score above 0.95 similarity. The six lower scores are explained differences, not damage: the print edition puts the evening variant ("وإذا أمسى قال…") in a footnote where the digital edition keeps it inside the text, and the print edition writes "صلى الله عليه وسلم" in full where the digital edition uses the abbreviation.
- Every item has at least one footnote, and every footnote marker in the text resolved to a note on the same page.
- Checked by hand that no page furniture ("فهرس الكتاب", page numbers, navigation) leaked into any text.

**Licence caveat.** Neither the printed edition nor shamela.ws states a licence. The book is distributed free and is reproduced in many apps, but nothing in the sources grants redistribution rights explicitly. The attribution is kept in `meta`; for anything beyond personal use, ask the publisher (مؤسسة الجريسي / the author's estate) before publishing. If that is a problem, the honest alternative is to link to the book rather than ship it.

## 3. Hadith — `hadith_bukhari_muslim.json`

**Source.** Every hadith was read from its own page on sunnah.com, and the stored `url` is that page (`https://sunnah.com/bukhari:12`, `https://sunnah.com/muslim:41`, …). Numbering is sunnah.com's primary numbering, and `in_book_reference` is filled where the page printed it.

**Selection.** Only صحيح البخاري and صحيح مسلم, and only entries whose complete published text (isnad included) is short — the stored texts run from 185 to 1092 characters. Nothing was trimmed: the isnad is kept exactly as published. Ten from each collection.

**How it was checked.**
- Each text was read from the sunnah.com page for that exact number, not reconstructed from memory or from another dataset.
- The closing words of each text were then matched against an independent digitisation of the same collection: for Bukhari the `ara-bukhari` edition of `github.com/fawazahmed0/hadith-api`, for Muslim the Muslim file of `github.com/AhmedBaset/hadith-json`. All 20 matched. The result is recorded per hadith in `cross_check`.
- Note on numbering: the fawazahmed0 Muslim file does **not** use sunnah.com numbering (its #912 is a different hadith), so Muslim numbers were taken from sunnah.com search results and then confirmed on the page itself. Do not re-number these from that dataset.

## What was deliberately left out

- **Translations, transliteration and tafsir.** Not requested, and each carries its own licence. Nothing was generated.
- **No text was written by the assistant.** Every string in the three files comes from the sources above. Where a source could not be confirmed, the item was dropped rather than filled in.
- The repo `github.com/Alaamohamed2002/fmty` currently contains only static HTML/CSS/JS (no Django project in it), so these files are plain JSON with no framework assumptions — they drop into a Django app's `data/` or `static/` folder as-is.
