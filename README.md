# FMTY — the Django app

FMTY is an Arabic study app for teachers and students: an account, the tools a teacher
needs around a lesson, and the material a student needs to study it. This repository is
the real application, served by Django with a database behind it.

The public demo on GitHub Pages (`Alaamohamed2002/fmty`) is a separate thing: a static
front end that stays as it is. The Django app itself is live at https://fmty.alwaysdata.net/.

## What is in it

Every page below is a real Django view with its own data, private to the signed-in
account.

- **Accounts.** Register, log in, log out, and a password reset by email. Passwords are
  hashed by Django; the session is a real session.
- **لخصلي (summaries).** Paste lesson text, or upload a photo or a PDF, and get a summary.
  The summary is saved on the account, and the lesson can be discussed afterwards.
- **النوتس (notes).** A free notebook: write a note, open it, edit it, delete it. Any
  لخصلي summary can be saved into it with one button, carrying the lesson name and the
  date, and edited afterwards.
- **اشرحلي (lesson chat).** Ask questions about one lesson and get answers from that
  lesson only. The text goes to Google's Gemini API; the key stays on the server.
- **اعمل امتحان (exams).** Questions built from a lesson, a review screen to edit them,
  then two PDFs: the paper without answers, and the answer key.
- **خطة اليوم (day plan)** and **ترتيب المهام (task board).** One shared list of tasks:
  the day plan lays them inside free time windows, the board sorts them into columns.
- **الرسائل الدينية (religious section).** The mushaf, adhkar, hadith and the seerah,
  read from bundled data files whose sources are written down in `faith/`.
- **رأيك (feedback).** A form that saves what people say; staff can read it, nobody else.
- **حسابي (my account).** Her details and a change-password flow.
- **Notifications.** A bell in the header with an unread dot, and the same notifications
  by email when a mail backend is configured.

The interface is Arabic by default and switches to English from the globe button in the
header; the switch is remembered in the browser. Dark and light themes work the same way.

## Run it locally

Python 3.10 or newer.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then fill in what you need
python manage.py migrate
python manage.py runserver
```

Then open http://127.0.0.1:8000/.

Reading photos and scanned PDFs needs the `tesseract` binary installed on the machine,
with the Arabic language data. The app keeps its own language data in `tessdata/`. Without
tesseract everything else still works and those two uploads say they are not available.

## Configuration

Settings are read from the environment; `.env.example` lists the names. The ones that
matter most:

- `FMTY_SECRET_KEY` — required in production, generated for you when running locally.
- `FMTY_DEBUG` — `0` in production. With `DEBUG=0` the settings turn on the HTTPS
  redirect, secure cookies and HSTS.
- `FMTY_ALLOWED_HOSTS`, `FMTY_SITE_URL`, `FMTY_CSRF_TRUSTED_ORIGINS` — the real host.
- `FMTY_EMAIL_*` and `FMTY_FROM_EMAIL` — the mail backend used for password reset and
  for notification email.
- `GEMINI_API_KEY` — for اشرحلي. Read from the environment only, never from a file in the
  repository, and never sent to the browser.

No key, no database and no `.env` file is committed here. `db.sqlite3` is ignored.

## Tests

```bash
python manage.py test
```

The suite covers the pages, the API endpoints, the language switch, and the privacy rule
that one account cannot see another account's data. The OCR tests skip themselves when
tesseract is not installed.

## Docs

- `docs/SECURITY.md` — what the app does about passwords, sessions, throttling and uploads.
- `docs/DEPLOY.md` — what has to be true before the public sees it, and the hosting
  options with their current facts.

The app is deployed and live at https://fmty.alwaysdata.net/ (alwaysdata, Python 3.12, WSGI).
