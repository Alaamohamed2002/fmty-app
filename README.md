# FMTY — Django build (milestone 1: real accounts)

Separate repository for the Django version of FMTY. The public demo on GitHub Pages
(`Alaamohamed2002/fmty`) stays as it is; this project is the real application and is
not deployed anywhere yet.

Two milestones are in the repo so far.

1. **Accounts.** The landing page, login and registration talk to a database. An
   account is a real row in the `accounts_user` table, the password is stored hashed
   by Django, and logging in and out creates and ends a real session.
2. **لخصلي, backend foundation.** Account-owned conversations and saved summaries,
   private to the account that made them, plus a real local summary of Arabic text.

The eight tool screens, the contact form and deployment are not part of either.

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

Still placeholder or missing (unchanged from the demo, tracked before release):

- The eight tool cards on the landing point at `#features`; no tool pages yet.
- «نسيت الباسورد؟» still says it is not connected — there is no password reset yet.
- The footer links «تواصل» and «الخصوصية» point at `/contact` and `/privacy`,
  which do not exist yet (they will 404).
- The terms sentence on the registration card has no links, because the terms and
  privacy pages do not exist yet.
- The globe button in the landing nav is a language placeholder.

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
python manage.py test          # 62 behaviour tests, no browser needed
```

Accounts: registration writes one user with a hashed password, role and name;
duplicate emails are rejected regardless of case; short, common and numeric passwords
are rejected; missing or invalid fields are rejected; the login form keeps what was
typed after an error; wrong password and unknown email give the same message; `next`
is honoured only for same-site URLs; logout needs POST; CSRF is enforced; the landing
page is indexable while the auth pages are `noindex`; the sitemap lists only `/`;
the favicon and apple-touch-icon are referenced and present.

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

1. Real domain: `FMTY_SITE_URL`, `FMTY_ALLOWED_HOSTS`, `FMTY_SECRET_KEY`, `FMTY_DEBUG=0`.
2. HTTPS in front (proxy or host), then `SECURE_PROXY_SSL_HEADER` already handles the
   forwarded header; check `manage.py check --deploy` is clean.
3. Production database (Postgres) and backups; static files served by the host or a
   CDN (`collectstatic`).
4. Email: password reset and email verification need an SMTP account. Until then the
   «نسيت الباسورد؟» control stays unconnected.
5. Login rate limiting / lockout (e.g. `django-axes`) before the site is public.
6. Terms, privacy and contact pages — the footer and the registration card link to them.
7. Decide where it is deployed (the demo stays on GitHub Pages meanwhile).
