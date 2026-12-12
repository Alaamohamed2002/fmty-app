# FMTY — Django build (milestone 1: real accounts)

Separate repository for the Django version of FMTY. The public demo on GitHub Pages
(`Alaamohamed2002/fmty`) stays as it is; this project is the real application and is
not deployed anywhere yet.

Seven milestones are in the repo so far.

1. **Accounts.** The landing page, login and registration talk to a database. An
   account is a real row in the `accounts_user` table, the password is stored hashed
   by Django, and logging in and out creates and ends a real session.
2. **لخصلي, backend foundation.** Account-owned conversations and saved summaries,
   private to the account that made them, plus a real local summary of Arabic text.
3. **Password reset.** Django's own token reset, on FMTY's screens, with the email
   kept on this machine.
4. **Hardening.** Login, sign-up and reset throttles, a password policy that refuses the
   email as the password, cookie and header settings, and a review written down in
   `docs/SECURITY.md`.
5. **اعمل امتحان (the exam tool).** Questions built from a lesson on this machine by
   fixed rules, a review screen the teacher edits, then two separate PDFs: the paper
   without answers, and the answer key.
6. **اشرحلي (the lesson chat).** Its own page: pick a saved summary or paste lesson
   text, then ask questions that are answered from that lesson only. The lesson and the
   question go to Google's Gemini API; the key stays on the server.

7. **خطة المذاكرة (the study roadmap).** The student types a field and gets the ordered
   path, with a free source and a small project for every step. The content is one data
   file, so adding a track is a data change.

Four of the eight tool cards, the contact form and deployment are not built.

## What is real, and what is still a placeholder

Real:

- Landing page served by Django at `/`, indexable, same design and Arabic copy.
- `/register/` creates the account, signs the person in and lands them on `/`.
- `/login/` checks email + password against the database.
- `/logout/` (POST only) ends the session; the landing nav switches between
  «دخول / تسجيل» and the person's name + «خروج».
- Server-side validation with the same Arabic wording the page already used
  (short password, weak password, taken email, bad email, bad name, wrong login).
- CSRF protection on both forms; auth pages are `noindex`; `/robots.txt` and
  `/sitemap.xml` list only the landing page.
- `/admin/` for staff accounts (Django admin).
- `/exams/` builds an exam from a saved summary or pasted lesson text, lets the teacher
  fix any question, and after approval downloads the paper and the answer key as two
  PDFs with real, selectable Arabic.
- `/ask/` answers questions about one lesson. A saved summary is loaded on the server by
  id and checked against the account; pasted lesson text comes from the page itself.
- `/lakhli/` is the لخصلي tool page: photos, scanned PDFs, pasted text, saved summaries,
  and the Arabic/English switch.

Still placeholder or missing (unchanged from the demo, tracked before release):

- Four of the eight tool cards on the landing («خطة اليوم», «ترتيب المهام», «رسائل دينية
  لطيفة», «حاجة تسلّي») still point at `#features` and carry a «قريبًا» badge so they do
  not look like working buttons.
- «نسيت الباسورد؟» on the login card opens the real reset flow. It sends mail only
  through the local backend until a sending account is set up.
- The footer links «تواصل» and «الخصوصية» point at `/contact` and `/privacy`,
  which do not exist yet (they will 404).
- The terms sentence on the registration card has no links, because the terms and
  privacy pages do not exist yet.
- The globe button in the landing nav is a language placeholder.

## Password reset

Django's own reset flow: a token in a one-use link that expires after three hours. The
screens reuse the auth card, so it looks like the rest of FMTY. `/password-reset/`,
`/password-reset/sent/`, `/password-reset/<uid>/<token>/` and `/password-reset/done/`
are all `noindex`.

Nothing is sent to a real inbox by default: `EMAIL_BACKEND` defaults to the console
backend, so the mail is printed in the `runserver` output and nowhere else. To read it
as a file instead:

```bash
FMTY_EMAIL_BACKEND=django.core.mail.backends.filebased.EmailBackend python manage.py runserver
# messages land in ./mail/ (git-ignored)
```

Set `FMTY_EMAIL_BACKEND` to an SMTP backend and `FMTY_FROM_EMAIL` to a real sender only
when a sending account exists. The reset page answers the same way whether or not the
address has an account, so it cannot be used to find out who is registered.

## لخصلي backend (conversations and saved summaries)

Every record belongs to one account and is only reachable by that account. A row that
belongs to someone else answers exactly like a row that does not exist (404), so the
API cannot be used to discover other people's data. There is no public or shared
record anywhere in this app.

| Endpoint | What it does |
| --- | --- |
| `GET /lakhli/capabilities/` | what is real and what is still a placeholder, no login needed |
| `GET/POST /lakhli/conversations/` | list my conversations / start one |
| `GET /lakhli/conversations/<id>/` | one conversation with its messages |
| `POST /lakhli/conversations/<id>/messages/` | send text, get a real summary back |
| `POST /lakhli/conversations/<id>/follow-up/` | asks about a summary — answers 501 «لسه مش متوصل» |
| `GET/POST /lakhli/summaries/` | list my saved summaries / save one by `message_id` |
| `GET/DELETE /lakhli/summaries/<id>/` | read or delete one of mine |

JSON in, JSON out; POSTs need the CSRF token in the `X-CSRFToken` header. All of it
needs a signed-in account (401 otherwise).

**What the summary actually is.** `lakhli/processing.py` splits the Arabic text into
sentences, scores each one by how often its words repeat (after normalising harakat
and the alef/ya/ta-marbuta forms), and returns the strongest sentences in their
original order, as `•` lines. It runs inside the app: no network call, no provider,
no model. Every message it produces carries `engine: "local-extractive-1"` so the
interface can label it honestly instead of calling it AI.

**What is deliberately not built, and says so:**

- Reading text out of a PDF or a photo of a page. `extract_text_from_upload` raises
  `CapabilityUnavailable`, the capabilities endpoint reports `summarize_upload: false`,
  and no file is ever stored: an upload post is refused and a test asserts that no
  file appears on disk.
- Follow-up questions about a summary (`follow_up: false`, HTTP 501 with an Arabic
  message). It never invents an answer.
- A saved summary keeps the summary text only, never the lesson text, the images or
  the PDF, so it cannot be used to rebuild the original document.

Try it with fictional data:

```bash
python manage.py seed_lakhli_demo            # demo@fmty.local, one conversation + one saved summary
```

The seeded lesson is made up (a fictional photosynthesis lesson). The account has no
usable password, so it cannot be signed into by accident.

## اعمل امتحان (the exam tool)

The teacher picks a saved summary or pastes lesson text, chooses the question types
(multiple choice, true/false, fill in the blank), a total and a level, and gets
questions built on this machine by fixed rules, not by a model. Every answer is a word
or a sentence from that lesson; a blank is never placed on a filler word, and a fill-in
answer appears exactly once in its sentence. Ten questions over three types split 4/3/3.

The review screen shows the questions as the class will see them, with the answer
visible and editable inside the edit sheet. After «اعتمد الامتحان» two files download:
`/exams/<id>/paper.pdf` with no answer line anywhere, and `/exams/<id>/key.pdf` with
every answer. The key refuses to download until the exam is approved.

The level changes how much help a question gives (whole sentence vs the clause around
the blank, and how similar the wrong options are), not the skill it asks for. Making
levels mean "recall / apply / two steps" needs a model.

The lesson text is never stored: it is read on the request and dropped, so an exam
cannot be used to rebuild the document it came from. Everything is scoped to the
signed-in account, and another account gets 404 on the exam, its questions and its files.

## اشرحلي (the lesson chat)

`/ask/` is its own page. She picks a saved summary or pastes lesson text, then asks;
the answer comes from that lesson only, in the language of the question, and says so
when the lesson does not cover it. 20 questions per hour per account.

The lesson and the question go to Google's Gemini API, which she approved, and the page
says so in one line. The key is read from the environment, sent in the `x-goog-api-key`
header (never a URL), and never appears in a page, a script, a JSON body or a log line.
Every failure has its own Arabic message: key missing, busy, upstream error, timeout,
throttle. Model pinned: `gemini-3.5-flash-lite`, the one tested live on 12 Dec 2026.

## خطة المذاكرة (the study roadmap)

`/roadmap/` is public: it holds no account data, so a student can use it before signing
up. She types a field («فرونت اند», «فرونت إند», «تطوير الويب», «frontend», «web dev» all
match the same track) and gets the steps in order, each with how many weeks, why it comes
there, the goal, what to learn, a small project, and the resources as links with their
provider, kind and language.

Nothing matching gives a plain answer and the list of tracks, never the nearest track.
Matching folds the differences that should not decide it: Arabic alef and ta-marbuta,
harakat and tatweel, English case.

The content is `roadmap/data/tracks.json`, copied from the content brief as sent, with
every link opened and checked on 12 Dec 2026. One of them (the TypeScript study plan)
turned out to answer 404 that day and was replaced with the live course page. Adding a
track is editing that file; no code names a track, and a test refuses a step without
learn/project/resources or a resource that is not https, free and credited.

## Run it locally

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open <http://127.0.0.1:8000/>. The database is SQLite at `db.sqlite3` (git-ignored).

Create a staff account for the admin:

```bash
python manage.py createsuperuser        # asks for email + password
```

## Tests

```bash
python manage.py test          # 216 behaviour tests, no browser needed
```

Accounts: registration writes one user with a hashed password, role and name;
duplicate emails are rejected regardless of case; short, common and numeric passwords
are rejected; missing or invalid fields are rejected; the login form keeps what was
typed after an error; wrong password and unknown email give the same message; `next`
is honoured only for same-site URLs; logout needs POST; CSRF is enforced; the landing
page is indexable while the auth pages are `noindex`; the sitemap lists only `/`;
the favicon and apple-touch-icon are referenced and present.

Password reset: the login card links to it; a known address gets exactly one Arabic
email with a working link; an unknown or inactive address gets the same redirect and no
mail; the link opens the set-password form, the new password works and the old one does
not; the link stops working after one use; a made-up token shows the invalid-link page;
mismatched and weak passwords are refused; the POST needs CSRF; the mail never contains
the password.

لخصلي: a summary keeps sentences from the text in their original order; the length
choices differ; short, empty and oversized text are refused; every endpoint needs a
login; another account's conversation or summary answers 404 for read, write, save and
delete; the saved text is copied on the server and never taken from the browser; a
user message cannot be saved as a summary; deleting a conversation keeps its saved
summary; deleting the account removes everything; saving needs CSRF; an uploaded file
is refused and nothing is written to disk; the seed command does not duplicate data.

Optional browser check (needs Chrome and `pip install playwright`):

```bash
python manage.py runserver 127.0.0.1:8010 &
python tools/ui_check.py            # drives the real forms, writes screenshots to /downloads/fmty-shots
```

## Settings that come from the environment

| Variable | Default | Notes |
| --- | --- | --- |
| `FMTY_SECRET_KEY` | dev-only value | must be set in production |
| `FMTY_DEBUG` | `1` | set `0` in production (turns on SSL redirect, secure cookies, HSTS) |
| `FMTY_ALLOWED_HOSTS` | `127.0.0.1,localhost` | comma separated |
| `FMTY_SITE_URL` | `http://127.0.0.1:8000` | used for canonical, Open Graph and sitemap URLs |
| `GEMINI_API_KEY` | empty | the lesson chat; without it the page says it is not set up |
| `GEMINI_API_KEY_FILE` | empty | a private file (0600) holding the same key, for hosts that prefer that |
| `FMTY_PDF_FONT` | bundled DejaVu | a `.ttf` that covers Arabic and Latin, if the bundled one is not wanted |
| `FMTY_DB_ENGINE` | sqlite | set `postgres` to use the Postgres block |
| `FMTY_DB_NAME`, `FMTY_DB_USER`, `FMTY_DB_PASSWORD`, `FMTY_DB_HOST`, `FMTY_DB_PORT` | — | Postgres connection |

`python manage.py check --deploy` lists what still has to be set for a real host
(it is expected to complain while `DEBUG=1` and no HTTPS is configured).

## Layout

```
fmty/                 project settings, urls, wsgi/asgi, context processor
accounts/             custom User (email login, name, role), forms, views, tests
lakhli/               لخصلي: conversations, messages, saved summaries, local summarizer,
                      JSON endpoints, selectors (all reads scoped to one user), seed command
exams/                اعمل امتحان: models, the question rules, the two PDFs, endpoints, tests
chat/                 اشرحلي: the page, the ask endpoint, the provider call, tests
roadmap/              خطة المذاكرة: the page, the matcher, and data/tracks.json (the content)
static/fonts/         the two DejaVu files the exam PDFs need (Arabic + Latin in one font)
templates/home.html   the landing page
templates/auth.html   the login/register card (both faces, one template)
templates/robots.txt, sitemap.xml
static/               styles.css, auth.css, script.js and assets exactly as designed
static/auth.js        the demo's auth.js, changed to submit the real forms
static/site.css       the few additions this build needs (account state in the nav,
                      44px tap targets, a server-error box)
```

### Where the design came from

`templates/home.html`, `static/styles.css`, `static/auth.css`, `static/script.js` and
`static/assets/*` come from the demo repository `Alaamohamed2002/fmty` at commit
`46a3cee` (12 Dec 2026). The only edits to `home.html` are template tags: `{% static %}`
paths, `{% url %}` links, `{{ site_url }}` for absolute URLs, and the nav block that
shows the signed-in state. `styles.css` and `auth.css` are byte-identical to the demo,
apart from removing one rule in `auth.css` (`html:not(.js) .pages{display:none}`) that
hid the forms without JavaScript — the forms are real now, so they must work without it.

### Differences from the demo, on purpose

- The demo's «نسخة تجريبية» notices and its "nothing is sent or stored" line are gone:
  something is now sent and stored.
- The switch between login and registration is a real link to `/login/` or `/register/`;
  with JavaScript it still flips the card in place and keeps what was typed, and the
  URL is updated to match.
- `auth.js` no longer blocks submission: it validates, and lets the form post when the
  fields pass. The server repeats every check.

## Before this can go live

Read `docs/SECURITY.md` for what is protected and what is still open, and
`docs/DEPLOY.md` for the hosting and email options with their published limits.

1. Real domain: `FMTY_SITE_URL`, `FMTY_ALLOWED_HOSTS`, `FMTY_SECRET_KEY`, `FMTY_DEBUG=0`.
2. HTTPS in front (proxy or host), then `SECURE_PROXY_SSL_HEADER` already handles the
   forwarded header; check `manage.py check --deploy` is clean.
3. Production database (Postgres) and backups; static files served by the host or a
   CDN (`collectstatic`).
4. Email: the reset flow is wired, but real delivery needs an SMTP account
   (`FMTY_EMAIL_BACKEND`, `FMTY_FROM_EMAIL`) and a sending domain. Until then the mail
   only appears in the server console.
5. Login rate limiting / lockout before the site is public.
6. Terms, privacy and contact pages — the footer and the registration card link to them.
7. Decide where it is deployed (the demo stays on GitHub Pages meanwhile).
