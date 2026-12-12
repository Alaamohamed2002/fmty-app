# Getting FMTY (Django) online

Nothing here has been done. Every item that costs money or creates an account is a
decision for Alaa, not something to be set up on her behalf. Facts below were read from
each provider's own pages on 12 December 2026 and will drift; check the page before
choosing.

## What has to be true before the public sees it

1. `FMTY_DEBUG=0`, a real `FMTY_SECRET_KEY`, `FMTY_ALLOWED_HOSTS` and `FMTY_SITE_URL`
   set to the real host. With `DEBUG=0` the settings turn on HTTPS redirect, secure
   cookies and HSTS.
2. HTTPS in front of the app (host-provided or a proxy).
3. `python manage.py collectstatic` and static files served by the host.
4. Postgres instead of SQLite once more than one worker runs (`FMTY_DB_ENGINE=postgres`).
5. A shared cache for the login throttle (Redis) so the limit is not per worker.
6. A real email sender, otherwise password reset only prints to the server log.
7. `python manage.py check --deploy` clean, then a first sign-up and a first reset tried
   by hand on the real host.

## Hosting options (verified facts)

| Option | What the provider says | Fit for FMTY |
| --- | --- | --- |
| **PythonAnywhere** (she already has a free account for يومي) | Free accounts: 100 CPU seconds a day, 512 MiB disk, **1 web app with 1 web worker, expiring monthly**, 2 consoles; the free web app is served at `your-username.pythonanywhere.com` (help.pythonanywhere.com/pages/FreeAccountsFeatures, pricing page). | Easiest for Django and she knows it. The catch: one web app per account, so FMTY cannot share the free account with يومي; a second account or a paid plan is needed, and the free web address is `*.pythonanywhere.com`. |
| **Render** | Free web services exist, and the docs say of free instances: "Do not use them for production applications" (render.com/docs/free). Paid instances start above zero. | Fine for a private preview; the docs themselves say not to treat free as production. |
| **Railway / Fly.io / a small VPS** | Usage-based or monthly pricing. | More control, more setup (database, static, HTTPS, backups). |

Recommendation to put to her: a second PythonAnywhere account on the free tier for a
private first run (address `fmty.pythonanywhere.com` style), then decide about a paid
plan and a real domain once the accounts work for a few days. Nothing is registered
until she says so.

## Email sending options (verified facts)

| Option | Free tier as published | Notes |
| --- | --- | --- |
| **Brevo** | 300 emails a day, no time limit (help.brevo.com, "What are the limits of the Free plan?") | SMTP relay, works with Django's SMTP backend. |
| **Resend** | 100 emails a day on Free, SMTP relay available (resend.com/pricing) | Needs a verified sending domain to send from her own address. |
| **Her own mailbox (Gmail etc.)** | — | Personal mailboxes are not meant for automated app mail and can be rate-limited or blocked. |

Either way she needs a sending address on a domain she controls, with SPF/DKIM records,
or the reset mail will land in spam. Until then `EMAIL_BACKEND` stays on the console
backend and no real mail leaves the machine.

## Order of work once she approves

1. Create the host account (her name, her email) and the sending account.
2. Set the environment variables on the host; never commit them.
3. Migrate, create her staff account, try sign-up, login, logout, reset end to end.
4. Only then point the domain at it and turn indexing on for the landing.
5. Keep the static demo on GitHub Pages as it is.

## What is deliberately not done here

- No account was created, no domain bought, no mail sent, no credentials handled.
- No deployment configuration was committed for a host that has not been chosen.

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

Free tier is small: the app logs `prompt_tokens` and `candidates_tokens` per call and
allows 20 questions per hour per account. If the provider answers 429 or 503 the app
retries once after 1.5 s and then says «الخدمة مشغولة دلوقتي» rather than hanging.
