# SIM v2 — Settings Page Features

## Overview
Added a full-featured settings page with three tabs: General, Database, and Appearance.

## Features Implemented

### 1. Database Management
- **View Stats**: Database size, image count, folder count
- **Backup Database**: Creates timestamped backup in `~/.sim2/backups/`
- **Import Database**: Native file picker to import a backup (with automatic safety backup)
- **Optimize Database**: Runs VACUUM, REINDEX, and ANALYZE to optimize performance
- **Clear Database**: DANGER ZONE — deletes all images, folders, and jobs (double confirmation required)

### 2. Visual Themes
Four built-in themes:
- **Dark** (default) — Current dark theme
- **Light** — Clean white theme
- **Midnight Blue** — Deep blue-tinted dark theme
- **Solarized Dark** — Popular developer theme

Themes are stored in settings and applied on page load via CSS custom properties.

### 3. Multi-Language Support
Language selector with 10 languages:
- English, German, Spanish, French, Italian, Portuguese
- Russian, Chinese, Japanese, Korean

Language preference is stored in settings (full i18n implementation can be added later).

### 4. General Settings
- Caption model selection
- Caption system prompt editor
- Max caption tokens
- NSFW rating batch action

## Files Modified

### Backend
- `sim/api.py` — Added database management endpoints and settings keys
- `sim/pickfile.py` — New native file picker helper (Windows)

### Frontend
- `sim/static/index.html` — Settings page HTML structure
- `sim/static/style.css` — Settings page styles + theme definitions
- `sim/static/app.js` — Settings page logic, tab switching, theme application

## API Endpoints Added

- `GET /api/db/stats` — Database statistics
- `POST /api/db/backup` — Create backup
- `POST /api/db/import` — Import database (opens file picker)
- `POST /api/db/optimize` — Optimize database
- `POST /api/db/clear` — Clear all data
- `POST /api/pick_file` — Native file picker (for database import)

## Usage

1. Click the ⚙ button in the top bar to open Settings
2. Navigate between tabs: General, Database, Appearance
3. Make changes and click "💾 Save Settings"
4. Theme changes apply immediately
5. Language changes require page reload (placeholder for future i18n)

## Database Management Tips

- **Backup regularly** before major operations
- **Optimize** after bulk imports or deletions
- **Clear** is irreversible — always backup first!
- **Import** automatically creates a safety backup before replacing

## Future Enhancements

- Full i18n system with translation files
- Custom theme editor
- Database backup scheduler
- Export/import settings
- Keyboard shortcuts for settings

## Multi-language support (i18n)

How it works:
- All UI text lives in `sim/static/lang/<code>.json` — one file per language (en, de, es, fr, it, pt, ru, zh, ja, ko).
- `en.json` is the MASTER. Every other file only needs the keys it translates;
  missing keys automatically fall back to English.
- Static page text is marked in `index.html` with `data-i18n="key"` (text),
  `data-i18n-ph="key"` (placeholder) or `data-i18n-title="key"` (tooltip).
- Dynamic text (toasts, dialogs, labels, job names) calls `t("key", {var: x})`
  in `app.js`. Placeholders use `{name}` inside the JSON value.
- The active language is stored in the settings DB (`language` key) and loaded
  at startup (`initLang()` in app.js). Changing it in Settings → Appearance
  saves and reloads the page.

Adding a new language:
1. Copy `en.json` to `lang/xx.json` and translate the values (keep the keys).
2. Add `<option value="xx">Name (native)</option>` to `#set-language` in index.html.
Done — anything missing falls back to English.

Adding new UI text:
1. Add the key + English value to `en.json`.
2. Use `data-i18n="key"` in HTML or `t("key")` in app.js.
3. Optionally translate the key in the other lang files.
