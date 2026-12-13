# Getting FMTY (Django) online

Nothing here has been done. Every item that costs money or creates an account is a
decision for Alaa, not something to be set up on her behalf. Facts below were read from
each provider's own pages on 13 December 2026 and will drift; check the page before
choosing.

## What has to be true before the public sees it

1. `FMTY_DEBUG=0`, a real `FMTY_SECRET_KEY`, `FMTY_ALLOWED_HOSTS` and `FMTY_SITE_URL`
   set to the real host. With `DEBUG=0` the settings turn on HTTPS redirect, secure
   cookies and HSTS.
2. HTTPS in front of the app (host-provided or a proxy).
3. `python manage.py collectstatic` run, and the files served. The project now does this
   itself through WhiteNoise, so the host needs no separate static server.
4. Postgres or MySQL instead of SQLite once more than one worker runs
   (`FMTY_DB_ENGINE=postgres` is wired; see "The database" below).
5. A shared cache for the login throttle (Redis) so the limit is not per worker.
6. A real email sender, otherwise password reset only prints to the server log.
7. `python manage.py check --deploy` clean (it is clean today with the production
   environment set), then a first sign-up and a first reset tried by hand on the host.

## The host: alwaysdata, Free plan

Chosen on 13 December 2026. The one hard requirement that decides this is the database:
the app keeps her notes, summaries, tasks and exams in a file on disk, so a host that
wipes its filesystem on every restart loses her work.

| Option | What the provider says (their own pages) | Verdict |
| --- | --- | --- |
| **alwaysdata, Free** | 0 €/month, "available for life": 1 GB SSD, 256 MB RAM, ¼ CPU, 3 days of backups, an `alwaysdata.net` address for sites. All offers, Free included, have unlimited sites, domains and databases, and Let's Encrypt SSL. Python 2.4 to 3.15 behind uWSGI, with `pip` and `venv` per account. (alwaysdata.com/en/offers, help.alwaysdata.com "choose its PaaS", "Websites", "Python") | **Chosen.** Real disk that persists, HTTPS included, no card, no monthly expiry, and room for a second site next to it. |
| PythonAnywhere, Free | 100 CPU seconds a day, 512 MiB disk, **1 web app with 1 worker and 1 month expiry**, 2 consoles; accounts created after 2026-01-15 also lose MySQL and the daily scheduled task. (help.pythonanywhere.com/pages/FreeAccountsFeatures) | Her account already runs يومي, and one free account holds one web app. A second account would be needed, and 100 CPU seconds a day is thin for a Django app that builds PDFs. |
| Render, Free | Free web services exist but spin down after 15 minutes idle, and the docs say of free instances "Do not use them for production applications". A persistent disk can only be attached to a **paid** service; without one "any changes you make to a service's local files are lost every time the service redeploys or restarts". (render.com/docs/free, render.com/docs/disks) | Not for a database. Her notes would vanish on the next deploy. |
| Hugging Face Spaces, Free | Docker spaces run free, but the disk is ephemeral: "its content will be lost if your Space restarts or is stopped", and persistent storage is a paid add-on. (huggingface.co/docs/hub/spaces-storage) | Same problem as Render. |
| Koyeb | The free Starter plan is closed to new sign-ups. | Out. |

Two catches on alwaysdata Free, both worth knowing before she signs up:

- **Restricted mode.** An account with no card and no payment history is technically
  restricted: requests can take a little longer because of stricter filtering, and
  sending mail from their SMTP servers can be limited. It does not block the site. A
  card on file (even unused) lifts it, and that is her call, not a requirement.
- **Inactivity.** A free profile less than a year old must log in to the admin interface
  every 120 days or the profile is suspended until the next login. The site comes back
  as soon as she logs in.

The free plan gives an address like `fmty.alwaysdata.net`. A domain of her own is a
separate decision.

## What she has to do herself (alwaysdata)

These are the exact steps. Steps 1 and 7 need her name, her email and her decisions;
everything after that is copy-paste.

1. **Sign up** at alwaysdata.com on the Free plan. The account name she picks becomes the
   site address: `https://<account>.alwaysdata.net`. Use `fmty` if it is free.
2. **Pick the Python version**: Administration → Environment → Python → **3.12**.
   (The pins in `requirements.txt` have wheels for 3.10 to 3.13; 3.12 is the safest
   middle. If she picks another version, `pip install` must still succeed.)
3. **Set the environment variables**: Administration → Environment → Environment
   variables. Add these, and nothing else:

   ```
   FMTY_DEBUG=0
   FMTY_SECRET_KEY=<50 random characters, generated once>
   FMTY_ALLOWED_HOSTS=<account>.alwaysdata.net
   FMTY_SITE_URL=https://<account>.alwaysdata.net
   FMTY_CSRF_TRUSTED_ORIGINS=https://<account>.alwaysdata.net
   GEMINI_API_KEY=<her key from Google AI Studio>
   ```

   The secret key can be generated with
   `python -c "import secrets; print(secrets.token_urlsafe(50))"` in the SSH session.
   Nothing here goes into the repository.
4. **Get the code** over SSH (the address is under Administration → Remote access → SSH;
   it looks like `ssh-<account>.alwaysdata.net`):

   ```
   git clone https://github.com/Alaamohamed2002/fmty-app.git ~/fmty-app
   cd ~/fmty-app
   python -m venv .venv
   . .venv/bin/activate
   pip install -r requirements.txt
   python manage.py migrate
   python manage.py collectstatic --noinput
   python manage.py createsuperuser
   ```

   The repository is public, so the clone needs no credentials.
5. **Declare the site**: Administration → Web → Sites → Add a site.
   - Addresses: `<account>.alwaysdata.net`
   - Type: **Python WSGI**
   - Working directory: `/home/<account>/fmty-app`
   - WSGI file: `/home/<account>/fmty-app/fmty/wsgi.py`, application `application`
   - Virtualenv: `/home/<account>/fmty-app/.venv`

   If a field is named differently in the form, it is the one that points at `wsgi.py`
   and the one that points at the virtualenv.
6. **Turn on HTTPS** on that site: SSL → Let's Encrypt certificate, and tick the
   "redirect HTTP to HTTPS" option. The app also redirects on its own once
   `FMTY_DEBUG=0`, but doing it at the front is faster.
7. **Try it by hand** on `https://<account>.alwaysdata.net`: sign up with a real
   address, log in, log out, write a note, save a summary into the notes, build an exam
   and download both PDFs, then reset the password. If any of that fails, the uWSGI log
   is at `/home/<account>/admin/logs/uwsgi/<site-id>.log`.

## The database

SQLite is the default and needs no setup: the file is `~/fmty-app/db.sqlite3`, on the
1 GB disk that persists. That is enough for her and a few teachers. Two things to keep
in mind:

- alwaysdata runs a Python WSGI site on uWSGI, and with more than one worker SQLite
  starts to fight over locks. If the site is ever given more than one worker, switch.
- The Free plan also allows a MariaDB database. `FMTY_DB_ENGINE` currently knows
  `postgres` and SQLite; adding MySQL means adding `mysqlclient` to `requirements.txt`
  and a third branch in `fmty/settings.py`. Not done, because nothing needs it yet.

Backups: the Free plan keeps 3 days. A copy of `db.sqlite3` downloaded by hand now and
then is the real backup.

## Email sending options (verified facts)

| Option | Free tier as published | Notes |
| --- | --- | --- |
| **Brevo** | 300 emails a day, no time limit (help.brevo.com, "What are the limits of the Free plan?") | SMTP relay, works with Django's SMTP backend. |
| **Resend** | 100 emails a day on Free, SMTP relay available (resend.com/pricing) | Needs a verified sending domain to send from her own address. |
| **Her own mailbox (Gmail etc.)** | — | Personal mailboxes are not meant for automated app mail and can be rate-limited or blocked. |

Either way she needs a sending address on a domain she controls, with SPF/DKIM records,
or the reset mail will land in spam. Until then `FMTY_EMAIL_BACKEND` stays on the console
backend and no real mail leaves the machine. On alwaysdata Free, sending is also limited
while the profile is in restricted mode.

## What changed in the repository for this

- `whitenoise==6.12.0` added, its middleware placed right after `SecurityMiddleware`, and
  `STORAGES["staticfiles"]` set to WhiteNoise's compressed (non-manifest) storage. Static
  files are now served by the app itself, so a Python WSGI site needs no nginx rule.
  `WHITENOISE_MAX_AGE` is 30 days, which is safe because the file names are versioned by
  the deploy, not by content hashes.
- `reportlab` moved from 3.6.8 to 5.1.0. 3.6.8 has no wheels for Python 3.12/3.13, so a
  host on a current Python would have tried to build it and failed. The exam PDFs were
  regenerated and checked by eye after the change: Arabic shaping, the answer lines, the
  blanks and the footer all still render.
- `python manage.py check --deploy` runs clean with the production environment above.
- Nothing else changed: no secret, no host-specific path, no new setting that has to be
  filled in.

## Installing it as an app (PWA)

`static/pwa/` holds the manifest, the service worker, the install button script and the
icons built from the gold A artwork. `templates/partials/pwa_head.html` is included in
every page's `<head>`, and `static/styles.css` styles the button.

The service worker caches only `/static/` files; pages always go to the network first,
so a stale page never shows old data. Bump `CACHE_VERSION` in `sw.js` when static files
change.

One thing to know: in production Django caches templates and WhiteNoise builds its file
index at start-up, so after adding or changing these files the site needs a restart from
the alwaysdata panel (Web → Sites → Restart).

## Order of work once she approves

1. Create the host account (her name, her email) and the sending account.
2. Set the environment variables on the host; never commit them.
3. Migrate, create her staff account, try sign-up, login, logout, reset end to end.
4. Only then point a domain at it, if she wants one.
5. Keep the static demo on GitHub Pages as it is.

## What is deliberately not done here

- No account was created, no domain bought, no mail sent, no credentials handled.
- No deployment configuration was committed for a host that has not been chosen: the
  alwaysdata site is declared in their panel, not in a file here.

## Exam PDFs (اعمل امتحان)

Two files download from `/exams/<id>/paper.pdf` and `/exams/<id>/key.pdf`. They are
built with reportlab, so the host needs the three packages in `requirements.txt`
(reportlab, arabic-reshaper, python-bidi).

They also need a font that covers Arabic letters, Latin letters, digits and the marks
around them. Two DejaVu files ship in `static/fonts/` (1.7 MB) and are picked
automatically; a font missing Latin or the underscore prints boxes instead of "FMTY"
and the blank line, which is how this was caught. To use another font, point
`FMTY_PDF_FONT` at a `.ttf` that covers both scripts. If no usable font is found, the
download answers `pdf_unavailable` with a plain message instead of a broken file.

## اشرحلي (the lesson chat)

Needs one environment variable on the host: `GEMINI_API_KEY`, from Google AI Studio.
A machine that keeps it in a private file can set `GEMINI_API_KEY_FILE` instead
(mode 0600, read at start-up). No new Python dependency: the call uses `urllib`.

Model pinned: `gemini-3.5-flash-lite`, the one that was tested live on 12 Dec 2026.
`gemini-3.8-flash` answered HTTP 503 on 2 of 3 calls, so it is deliberately not used.

## Reading photos and scanned PDFs (tesseract)

Those two upload paths shell out to the `tesseract` binary, a system package rather
than a Python one, plus the two language files in `tessdata/` (5.3 MB, git-ignored).

On the live host both are in place: alwaysdata ships tesseract 5.5.0, and the two
language files were copied to `~/fmty-app/tessdata/` by hand, because they are not in
the repository. That copy has to be repeated if the project directory is ever recreated
from the repo. Checked on 13 Dec 2026 with a real screenshot: the OCR path returned 226
characters of Arabic.

Without the files the app answers `pdf_unavailable`/`ocr_unavailable` on the page and
everything else still works.
