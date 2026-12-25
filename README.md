<p align="center">
  <img src="static/img/icon-192.png" width="96" alt="SubsidySaathi logo">
</p>

<h1 align="center">SubsidySaathi</h1>
<p align="center"><b>Find the government help you can get, in English, Hindi and Urdu.</b><br>
A product of <a href="https://ibtidaatech.com">Ibtidaa Tech</a>: <i>From Beginning to Impact</i></p>

<p align="center">
  <a href="https://one-subsidy-awareness-app.onrender.com"><b>Live app</b></a> ·
  <a href="#features">Features</a> ·
  <a href="#un-sustainable-development-goals">SDGs</a> ·
  <a href="#run-it-on-your-computer">Run locally</a> ·
  <a href="#json-api">API</a> ·
  <a href="#mcp-server">MCP</a>
</p>

> The live app runs on Render's free plan, so the first visit after a quiet spell can take about a minute to wake up.

SubsidySaathi (साथी / ساتھی = companion) is the new version of the **1_subsidy-awareness-app**. The first version
listed 20 sample subsidies. This one covers **78 real central government schemes**, written from official portals and
PIB releases, and helps a family answer three questions: *What can I get? Am I eligible? What do I need to apply?*

![Home page](docs/screenshots/home.png)

## Features

**Find**
- **78 central schemes** in 10 groups: farming, health, home / food / energy, pension and insurance, jobs and business,
  education, women and children, disability and seniors, minorities and tribes, useful tools.
- **Typo-tolerant search** in English, Hindi, Urdu and Hinglish: `scholership`, `kisan pension`, `ghar`, `منریگا`,
  `ठेले पर सब्ज़ी` all work. Rare words count more than common ones, so the best match comes first.
- **Filters**: category, who it is for (farmers, women, students, workers, business, seniors, disability, youth),
  type of help (cash, loan, subsidy, insurance, pension, savings, free food, free service) and how to apply.
- **Scheme pages** with what you get, who can apply, who cannot, documents, steps, official link, helpline, the
  running ministry and the date the facts were checked. Recently changed schemes carry a clear note
  (for example the Ujjwala refill cut and MGNREGA being replaced by VB-G RAM G).

**Keep**
- **Saved schemes and document ticks** work without an account (kept in the browser).
- **Sign in with Google** (optional) keeps them in your account, so they follow you to every phone and computer.
  The account holds only your Google name and email, your saved schemes and your ticked documents. Signing out
  removes the copy on that device; **Delete my account and data** removes everything.
- **Feedback admin** (`/admin`) for the owner's Google account: "wrong info" reports, useful / not useful counts,
  the schemes reported most, mark done or delete.

**Check**
- **Eligibility checker** in three short steps (about you, work and study, home and family). Every question can be
  skipped. Results come in three groups: *Strong match*, *Possible match* (a detail is missing, or the final list is
  made from government data such as SECC) and *Open to everyone*, each with **"Why" reasons** and what is still to check.
  Schemes that do not fit are listed with the reason.
- **Document checklist** that merges the papers all your schemes need, most needed first, with tick boxes that stay on
  your device.
- **Compare** up to three schemes side by side.

**Keep and share**
- **Checklist PDF** in English, Hindi or Urdu (right-to-left Urdu prints correctly), with tick boxes, steps and links.
- **WhatsApp share** and the phone's own share sheet. Shared links carry scheme names only, never your answers.
- **Saved schemes** on your device, no login.

**Ask**
- **Ask SubsidySaathi**: a free AI answers in your language **only from the scheme facts in this app**, cites the schemes
  it used as links, and drops any scheme it invents. Long numbers (Aadhaar, phone, account) are removed before a
  question leaves the server. When the AI is busy, the app answers from its own search.

**For everyone**
- **Three languages** across the whole interface, scheme names and summaries; Urdu pages are right-to-left.
- **Voice input** (speak your search or question) and **read aloud**, using the browser's own speech engine.
- **Helplines page**: 18 free national numbers, tap to call.
- **Fraud warning** on every key page: schemes never ask for money, OTP or PIN on a call; report at 1930.
- **Installable app (PWA)**: works like an app on Android and desktop, and pages you opened stay readable offline.
- **Dark mode**, large touch targets, keyboard friendly, print-friendly pages.

**For developers**
- **JSON API** (no key, CORS open) and an **MCP server** with six tools, so Claude, VS Code, Cursor or any app can use
  the same data.
- **The old routes still work**: `/`, `/subsidy/<id>` (ids 1-20 now open the matching real scheme) and `POST /search`
  (same JSON shape as before).

| Scheme page in Urdu | Eligibility results |
|---|---|
| ![Urdu scheme page](docs/screenshots/urdu.png) | ![Results](docs/screenshots/results.png) |

| Hindi on a phone | Checklist PDF in Hindi | Helplines |
|---|---|---|
| ![Mobile Hindi](docs/screenshots/mobile_hi.png) | ![PDF](docs/screenshots/checklist-pdf-hindi.png) | ![Helplines](docs/screenshots/helplines.png) |

## UN Sustainable Development Goals

| Goal | How SubsidySaathi contributes |
|---|---|
| **SDG 1: No Poverty** | Many poor families miss cash support, pensions and insurance they are entitled to, simply because they never hear of them or cannot work out if they qualify. SubsidySaathi puts PM-KISAN, pensions (APY, PM-SYM, NSAP), Jan Dhan, PMJJBY / PMSBY, PMAY and more in one place with a plain eligibility check. This supports **target 1.3** (social protection systems for all) and **target 1.4** (equal rights to economic resources and financial services). |
| **SDG 10: Reduced Inequalities** | Most scheme portals are English-first and text-heavy. Hindi and Urdu, voice input, read-aloud, simple words and a phone-first design reach people who are usually left out: women, SC / ST and minority families, persons with disability and older people. Schemes made for these groups (Stand-Up India, PM-JANMAN, minority and SC / ST scholarships, ADIP, Vayoshri) are easy to find. This supports **target 10.2** (social and economic inclusion of all). |
| **SDG 2: Zero Hunger** | Free ration (PMGKAY / NFSA), One Nation One Ration Card, PM POSHAN mid-day meals, Anganwadi nutrition, the TB nutrition allowance and farmer income support are all covered, so families and small farmers can claim the food and farm help they are due. This supports **target 2.1** (access to safe, nutritious food) and **target 2.3** (incomes of small-scale food producers). |

## Where the facts come from

Each scheme in [`data/schemes.json`](data/schemes.json) was written from its official portal, PIB press releases and
ministry notices. Every scheme shows the date its facts were checked:

- **2026-12-16**: re-checked for this release (PM-KISAN, PM-JAY and Vay Vandana, KCC, PM-KUSUM, PMAY-U 2.0, Ujjwala,
  PM Surya Ghar, VB-G RAM G, Stand-Up India, PMEGP, PM SVANidhi, PM Internship, PM-VBRY, Ni-kshay Poshan).
- **2026-06-30**: written from official sources up to June 2026.

Rules change often. The app always links to the official site and asks people to confirm there before applying.
Visitors can report wrong or old information from any scheme page. To edit a scheme, change `data/schemes.json`, then
run `python scripts/check_data.py` and the tests.

## Run it on your computer

Windows CMD (Python 3.11, 3.12 or 3.13):

```bat
cd 1_subsidy-awareness-app
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python app.py
```

Open http://127.0.0.1:5000. Run the tests with `python -m pytest -q`.

macOS / Linux: the same, with `source .venv/bin/activate`.

No key is needed. Optional environment variables make the AI faster or more reliable (all have free tiers):

| Variable | What it does |
|---|---|
| `POLLINATIONS_API_KEY` | Pollinations key (the app works without one) |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Cloudflare Workers AI as the second choice |
| `GROQ_API_KEY` | Groq as the third choice |
| `GEMINI_API_KEY` | Google Gemini as the fourth choice |
| `SUBSIDYSAATHI_AI_PER_HOUR` | AI answers per visitor per hour (default 20) |
| `SUBSIDYSAATHI_CLOUD_TEXT_PER_DAY` | Keyed AI calls per day for the whole app (default 500) |
| `SUBSIDYSAATHI_AI_OFFLINE=1` | Turn the AI off (the built-in answer is used) |
| `FIREBASE_SERVICE_ACCOUNT` | Shared "sdg" Firebase server key (base64 JSON). Turns on Firestore and Google sign-in |
| `FIREBASE_WEB_CONFIG` | The web app config for the sign-in button (base64 JSON, public by design) |
| `SUBSIDYSAATHI_ADMIN_EMAILS` | Google accounts that may open `/admin` (default `khurramrashid0786@gmail.com`) |
| `SECRET_KEY` | Optional. Without it a key is made once and kept in Firestore |

## Deploy on Render

Nothing changes in the Render settings:

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app` (gunicorn reads `gunicorn.conf.py`: one worker, eight threads, 120 s timeout)
- Python version: pinned to 3.12 by `.python-version`

Push to `main` and Render redeploys. Environment variables from the table above can be added in Render's
**Environment** tab if you want them; none are required.

Without Firebase, feedback ("was this useful?", "report wrong info") is saved in SQLite, which Render's free plan
wipes on every deploy or restart, and Google sign-in stays hidden. Everything else works the same.

## Shared Firebase (optional): Firestore + Google sign-in

All Ibtidaa Tech SDG apps share one Firebase project, **IbtidaaSDG** (project ID `ibtidaasdg`), and one Firestore
database. Each app keeps its own folder, so data never mixes:

```
apps/
  subsidysaathi/  feedback/<id>   users/<firebase uid>   meta/secret
  rotibank/       ...
```

Firestore rules (`firestore.rules`) block every browser; only the app's server reads and writes, with the
Admin SDK. Accounts are read when needed, never all at start-up, to stay inside the free daily reads.

Set it up from this repository once (Windows CMD). If another SDG app already ran it, the project, database and
rules are reused and only this app's web app is added:

```bat
npm install -g firebase-tools
:: Google Cloud CLI: https://cloud.google.com/sdk/docs/install
python scripts\firebase_setup.py --project-id ibtidaasdg --apps subsidysaathi
```

Then turn on the Google provider once (Authentication > Sign-in method > Google > Enable), and paste
`firebase-setup\render_env_subsidysaathi.txt` into Render > Environment > Add from .env. The `firebase-setup`
folder holds a private key and is in `.gitignore`.

Endpoints used by the page: `POST /auth/google` (Firebase ID token in, session out), `POST /auth/logout`,
`GET`/`POST /me/state` (saved schemes and ticks), `POST /me/delete`. They need the session cookie and a CSRF token,
are never cached, and are not part of the public API.

## JSON API

| Method | Path | What it does |
|---|---|---|
| GET | `/api/schemes` | All schemes. Filters: `cat`, `for`, `kind`, `mode`, or `slugs=a,b` |
| GET | `/api/schemes/<slug>` | One scheme with documents, steps and rules |
| GET | `/api/search?q=...` | Typo-tolerant search |
| GET | `/api/categories` | Categories with counts |
| POST | `/api/eligibility` | Profile in, likely and possible schemes with reasons out |
| POST | `/api/ask` | `{"question": "...", "lang": "hi"}`, grounded AI answer |
| GET | `/api/helplines` | National helplines |
| POST | `/search` | Version 1 endpoint, same response shape: `{"keyword": "..."}` |

Add `?lang=hi` or `?lang=ur` for translated names and summaries. Full examples on the app's
[API & MCP page](https://one-subsidy-awareness-app.onrender.com/developers).

```bash
curl -X POST https://one-subsidy-awareness-app.onrender.com/api/eligibility -H "Content-Type: application/json" \
  -d '{"age": 34, "gender": "female", "area": "rural", "income": 150000, "roles": ["farmer"], "flags": ["has_land"], "flags_known": true}'
```

## MCP server

Six read-only tools on the bundled data (works offline, no key): `search_schemes`, `get_scheme`,
`check_eligibility`, `document_checklist`, `list_categories`, `helplines`.

```bat
python mcp_server.py            :: stdio, for Claude Desktop / Claude Code / VS Code / Cursor
python mcp_server.py --http     :: Streamable HTTP on http://127.0.0.1:8000/mcp
```

Claude Desktop (`claude_desktop_config.json`):

```json
{"mcpServers": {"subsidysaathi": {"command": "python", "args": ["C:\\full\\path\\to\\1_subsidy-awareness-app\\mcp_server.py"]}}}
```

## Project structure

```
app.py                 Flask entry point (gunicorn app:app)
gunicorn.conf.py       Render / gunicorn settings
mcp_server.py          MCP server entry point
data/schemes.json      78 schemes: facts, translations, rules
subsidysaathi/
  web.py               pages, JSON API, PWA files, old routes
  eligibility.py       explainable rules engine
  search.py            typo-tolerant multilingual search
  ask.py, llm.py       grounded AI answers (Pollinations -> Cloudflare -> Groq -> Gemini -> built-in)
  pdf.py               checklist PDF (fpdf2 + HarfBuzz, Noto fonts)
  i18n.py              English, Hindi, Urdu interface text
  mcp_server.py        MCP tools
  db.py, guard.py      anonymous feedback, per-visitor limits
  store.py             SQLite or Firestore (apps/subsidysaathi/...) document store
  accounts.py          Google sign-in accounts: saved schemes and document ticks
scripts/firebase_setup.py   one-command setup of the shared "sdg" Firebase project
firestore.rules, firebase.json   Firestore locked to servers only
templates/, static/    pages, CSS, JS, service worker, icons
tests/                 pytest suite (pages in 3 languages, rules, search, API, PDF, AI, MCP)
```

## Disclaimer

SubsidySaathi is an independent awareness tool. It is **not a government website**, does not take applications and does
not decide eligibility; only the official authority can approve a benefit. It covers central government schemes; for
state schemes use [myScheme](https://www.myscheme.gov.in/).

## Credits

- Built by **[Ibtidaa Tech](https://ibtidaatech.com)** · [LinkedIn](https://www.linkedin.com/company/ibtidaatech/) ·
  [YouTube](https://www.youtube.com/@IbtidaaTech) · [Instagram](https://www.instagram.com/ibtidaatech/) ·
  [WhatsApp channel](https://whatsapp.com/channel/0029Vb6R2Pq0wajovObeUw1d) · ibtidaatech@gmail.com
- Developer: **Khurram Rashid** · [GitHub](https://github.com/khurramrashidd) ·
  [LinkedIn](https://www.linkedin.com/in/khurramrashidd)
- Fonts: Noto Sans, Noto Sans Devanagari and Noto Naskh Arabic (SIL Open Font License, see `assets/fonts/OFL.txt`).
- Scheme facts: official Government of India portals and PIB releases, linked from every scheme.

## Licence

© 2026 Ibtidaa Tech. All rights reserved. The code is here to read. To use, copy or change it, ask ibtidaatech@gmail.com
first. Parts made by others keep their own licences. See [LICENSE](LICENSE).
