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
