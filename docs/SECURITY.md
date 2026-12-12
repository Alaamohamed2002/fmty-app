# Security review — accounts and private data

What was checked in the code, what was fixed, and what is still open. No exploitation
was attempted; this is a read of the code plus the tests that hold the behaviour.

## Fixed in this pass

| Issue found | Fix |
| --- | --- |
| No limit on login attempts, so a password could be guessed over and over | `accounts/throttle.py`: 5 failed attempts per address + email in 15 minutes, then a calm 429 page. The block says nothing about the password, so it cannot be used to test guesses. A good login clears the count. |
| Same for sign-ups (mass account creation) and reset requests (mail bombing) | 10 sign-ups and 5 reset requests per hour per address, then 429. |
| A password could be the email or the name | `UserAttributeSimilarityValidator` added; the register form passes the name and email into `validate_password`. |
| Password reset did not exist at all | Django's own reset flow, wired to FMTY's screens: one-use token, 3 hours, same answer for known/unknown/inactive addresses. |
| A proxied deployment would have counted every visitor as one address | `fmty/middleware.py` reads `X-Forwarded-For`, off by default, on only with `FMTY_TRUST_PROXY_HEADERS=1`. |
| Huge request bodies were accepted | `DATA_UPLOAD_MAX_MEMORY_SIZE = 512 KiB`, `FILE_UPLOAD_MAX_MEMORY_SIZE = 256 KiB`; a test posts 512 KiB+ and gets 400. |
| Cookies and headers were on Django defaults | `HttpOnly` session cookie, `SameSite=Lax` for session and CSRF, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: same-origin`. Tests assert them. |

## Already safe, checked

- Passwords are hashed with Django's default (PBKDF2-SHA256) and never logged; the reset
  mail never contains a password.
- Session id is rotated on login by Django's `login()`; logout is POST-only and needs CSRF.
- Both auth forms need a CSRF token (a test posts without one and gets 403).
- Login answers the same for "no such account" and "wrong password".
- `next=` redirects are only followed for same-site URLs.
- Auth screens send `X-Robots-Tag: noindex` and `<meta name="robots" content="noindex">`,
  and the sitemap lists only the landing page.
- لخصلي data is scoped to its owner in `lakhli/selectors.py`; another account's row
  answers 404 for read, write, save and delete. Deleting an account removes everything
  it owns. No file is ever written to disk.
- `db.sqlite3`, `mail/` and `__pycache__` are git-ignored; `SECRET_KEY` comes from the
  environment and the fallback is clearly marked as development-only.

## Still open before the site is public

1. **Shared cache.** The throttle counts live in Django's cache. Locally that is
   per-process memory, so with several workers the limit is per worker. A deployment
   needs Redis (or another shared cache) via `CACHES`.
2. **Email verification.** Nothing proves an address belongs to the person who typed it.
   A typo means a lost account; a hostile person can register someone else's address.
3. **Registration tells you the address is taken.** It is friendlier, and the throttle
   limits the damage, but it does let someone test which addresses have accounts. The
   login and reset flows do not leak this.
4. **No 2FA**, no "sessions" screen to sign other devices out, and a password change does
   not end sessions opened before it.
5. **No audit log** of sign-ins and resets; useful if an account is ever disputed.
6. **HTTPS and a real `SECRET_KEY`** are settings, not code: see DEPLOY.md. Until they
   are set the site must stay off the public internet.
7. **Backups.** The database holds the only copy of accounts; a restore has never been
   rehearsed.

## اعمل امتحان (exam backend)

What is stored: the exam itself (title, types, number, level, language, status) and its
questions with their answers. The lesson text a teacher pastes is read on the request
and dropped; it is never written to a column, so an exam can never be used to rebuild
the document it came from. The only slice that stays is a short title taken from the
first line.

Scoping: every endpoint and both files go through `exams/selectors.py`, filtered by the
signed-in account. Another account gets 404 on the exam, its questions, its approval
and its PDFs (covered by `exams/tests_api.py::IsolationTests`).

Where the processing happens: `exams/generate.py` runs on our own server with fixed
rules. No network call, no model, no outside service. The page says this in both
languages rather than calling it AI.

Files: the PDFs are built in memory and streamed; nothing is written to disk for them.
The answer key refuses to download until the exam is approved, so a paper that goes to
students can never carry its own answers.

## اشرحلي (the lesson chat)

What leaves the server: the lesson text and the question, sent to Google's Gemini API
to be answered. This was her decision, and the page says it in one line, including
that the free plan lets Google use that data to improve its services.

What does not: the key. It is read from the environment (`GEMINI_API_KEY`, or
`GEMINI_API_KEY_FILE` pointing at a private file) and sent in the `x-goog-api-key`
header, never in a URL, so it cannot land in an access log. It is never in a template,
a script, a JSON body or a log line. Checked: the rendered page, every script it
loads, the templates, the chat code and the git index all contain zero copies of it.

The lesson is never taken from the browser when it is a saved summary: the view loads
it by id for the signed-in account, and a lesson that is not hers answers JSON 404.
Pasted lesson text comes from her own request and is capped at 60,000 characters
(the provider gets the first 20,000, and the prompt says the text was cut).

Limits and honesty: 20 questions per hour per account, kept in the cache, so one
account cannot use up the free daily quota. The answer is never invented when the
provider returns nothing: an empty answer is an error, not an empty bubble.

## خطة المذاكرة (the roadmap)

Public on purpose: the page holds no account data and no private content, so it needs no
sign-in. Nothing is stored from what the student types; the query is matched in memory
against one data file and forgotten. The content file is the only source of steps and
links, so the page cannot show a resource nobody verified.
