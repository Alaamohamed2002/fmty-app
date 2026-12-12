# FMTY — Django build (milestone 1: real accounts)

Separate repository for the Django version of FMTY. The public demo on GitHub Pages
(`Alaamohamed2002/fmty`) stays as it is; this project is the real application and is
not deployed anywhere yet.

This milestone does one thing: **the landing page, login and registration now talk to
a database.** An account is a real row in the `accounts_user` table, the password is
stored hashed by Django, and logging in and out creates and ends a real session.
The eight tools, the contact form, password reset and deployment are not part of it.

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
python manage.py test          # 28 behaviour tests, no browser needed
```

They cover: registration writes one user with a hashed password, role and name;
duplicate emails are rejected regardless of case; short, common and numeric passwords
are rejected; missing or invalid fields are rejected; the login form keeps what was
typed after an error; wrong password and unknown email give the same message; `next`
is honoured only for same-site URLs; logout needs POST; CSRF is enforced; the landing
page is indexable while the auth pages are `noindex`; the sitemap lists only `/`;
the favicon and apple-touch-icon are referenced and present.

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
