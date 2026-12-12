# Where the Quran text came from

`quran.json` in this folder is the only Quran text in the app. Nothing here was typed
by hand, and the app never fetches text from the internet at runtime.

- **Downloaded from:** `https://api.alquran.cloud/v1/quran/quran-uthmani`
  (provider `api.alquran.cloud`, edition `quran-uthmani`), on 2026-12-12.
- **Underlying text:** the Uthmani Quran text published by Tanzil.net, which is the
  edition that API serves.
- **Shape of the file:** 114 surahs, 6236 ayahs, each ayah as `{"n": <number in surah>,
  "t": "<text>"}`, with the source recorded in the file's own `source` block.
- **One adjustment:** this edition puts the basmala at the start of the first ayah of
  every surah. It is not part of that ayah, so it is kept in the surah's own `basmala`
  field instead (except Al-Fatiha, where it is ayah 1, and At-Tawbah, which has none).
  No other character of the text was changed.
- **Why bundled:** her connection is slow, so the text ships with the app instead of
  being fetched every time a page opens.

The adhkar and seerah data are prepared separately and are not in this file.

## The adhkar and the hadith (added 2026-12-12)

- **`adhkar.json`** — حصن المسلم (د. سعيد بن علي بن وهف القحطاني), the printed text as
  digitised on shamela.ws (https://shamela.ws/book/31307), chapters 25, 27 and 28: 45
  adhkar with the book's own footnotes, printed page numbers and page URLs.
- **`hadith.json`** — 20 short hadith, 10 from صحيح البخاري and 10 from صحيح مسلم, each read
  from its own page on sunnah.com; the stored `url` is that page.
- **`PROVENANCE.md`** — the dataset task's own note on how both were checked, kept as it
  arrived.

**Licence, written down so it is not forgotten:** the adhkar file has **no stated licence**
from the publisher or from shamela.ws. That is acceptable for Alaa's own app, where the
book is credited, but it is **not** cleared for a public launch: before publishing, ask
مؤسسة الجريسي / the author's estate, or link to the book instead of shipping its text.

**Quran attribution:** the Quran text in `quran.json` is the Tanzil Uthmani text (reached
through api.alquran.cloud). Tanzil's terms require crediting the Tanzil Project and
linking to tanzil.net wherever the text is shown, so the mushaf tab and the games page
both carry that credit and link.
