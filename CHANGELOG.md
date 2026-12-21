# Changelog

## Unreleased - 2026-12-21: shared Firebase, Google sign-in, feedback admin

### New
- Optional connection to the shared Ibtidaa Tech "sdg" Firebase project (IbtidaaSDG): feedback and accounts are
  kept in Firestore under `apps/subsidysaathi/`, so Render restarts no longer wipe them.
- Sign in with Google (optional): saved schemes and document ticks follow you across devices. First sign-in on a
  device merges what was saved before; later changes sync within a second. Sign out clears the device copy;
  "Delete my account and data" removes the account and the Firebase user.
- Account page (`/account`) in English, Hindi and Urdu, with what is and is not stored.
- Feedback admin (`/admin`) for the owner's verified Google account: totals, most-reported schemes, filter, mark done,
  delete.
- `scripts/firebase_setup.py`: sets up or reuses the shared project and writes the Render variables.

### Changed
- CSS, JS and the offline cache now use a content hash, so every update reaches installed apps.
- Personal pages are never cached by the service worker or the browser; `/healthz` shows storage and sign-in state.
- Layout fix for pages that sat against the left edge (helplines, about, compare, developers).

## 1.0.0 - 2026-12-16: SubsidySaathi

The subsidy awareness app is rebuilt and renamed **SubsidySaathi**, with the Ibtidaa Tech look.

### Kept from the first version
- Home page listing schemes, a details page per scheme, keyword search and the Google fallback link.
- The same Render service, build command and start command (`gunicorn app:app`).
- Old links: `/subsidy/1` to `/subsidy/20` now open the matching real scheme; `POST /search` keeps its JSON shape.

### New
- 78 real central schemes, checked against official sources, replacing the sample and generated data files.
- English, Hindi and Urdu (right-to-left) interface, scheme names and summaries.
- Eligibility checker with reasons, three result groups and a merged document checklist.
- Typo-tolerant multilingual search with filters; compare up to three schemes; saved schemes.
- Ask SubsidySaathi: free AI answers grounded only in the app's data, with a built-in fallback.
- Checklist PDF in three languages, WhatsApp and native share.
- Voice input and read aloud; helplines page; fraud warning.
- Installable PWA with offline reading, dark mode, new logo, favicon and social card.
- JSON API, MCP server (six tools), anonymous feedback, per-visitor limits, security headers, sitemap.
- Test suite (pytest) and `scripts/check_data.py`.

### Removed
- `data/subsidies_100.json`, `data/indian_government_subsidies.json`, root `subsidies.json` (sample / generated
  entries) and `todo_list.db` (unused).
- `data/subsidies.json`, `static/script.js`, `static/styles.css` (replaced by `data/schemes.json` and `static/css`,
  `static/js`).
