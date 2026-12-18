# 😀 botyaraemoji

Self-hosted web emoji picker on Flask. Browse emojis by category, **search them by
name, tag, shortcode or slang in English and Russian**, click to copy — recents are
remembered automatically. No accounts, no cloud.

## Features

- Emoji catalog organized by categories (`emojis.py`)
- **Bilingual search** — 1 879 emojis, ~39 000 keywords (EN + RU): CLDR names and
  tags, shortcodes (`thumbs_up`, `rofl`), curated slang (`лол`, `круто`, `краш`) and
  phrases (`доброе утро`, `happy birthday`)
- Search understands both languages at once, ё/е, Russian word endings
  (`собаки` → `собака`) and category names (`флаги`, `animals`)
- **Recents** — the emojis you use most stay on top
- Copy on click
- 8 themes (Catppuccin, Nord, Dracula, Rosé Pine) with per-theme accent colors
- Settings persist server-side per client IP (`data/settings.json`)
- Single-page vanilla JS frontend, no build step

## Quick start

```bash
pip install -r requirements.txt
python app.py                     # http://0.0.0.0:5000
```

Environment variables:

| Variable               | Default | Meaning                                                   |
| ---------------------- | ------- | --------------------------------------------------------- |
| `BOTYARA_HOST`         | `0.0.0.0` | Bind address                                            |
| `BOTYARA_PORT` / `PORT`| `5000`    | Port                                                    |
| `BOTYARA_DEBUG`        | off       | `1`/`true` enables the Werkzeug debugger (never in prod!) |
| `BOTYARA_TRUST_PROXY`  | off       | Trust `X-Forwarded-For` / `X-Real-IP` behind a reverse proxy |

## API

| Endpoint        | Description                                                              |
| --------------- | ------------------------------------------------------------------------ |
| `GET /`         | The picker                                                               |
| `GET /api/emojis` | Catalog: categories with `name_en` / `name_ru` and emoji lists          |
| `GET /api/search` | `?q=<query>&lang=en|ru&limit=240` — ranked results with localized names |
| `GET /api/settings` | Settings of the calling client                                       |
| `POST /api/settings` | Whitelisted settings update (`lang`, `theme`, `accent`, `recent`)    |
| `GET /api/health`   | Emoji/keyword counts                                                  |

Search response:

```json
{
  "query": "собака", "lang": "ru", "total": 8, "truncated": true,
  "results": [{"emoji": "🐕", "name": "собака", "category": "animals"}]
}
```

Ranking: exact name → name prefix → name word → exact tag/shortcode → tag prefix →
substring, with a small language bonus for the UI language and a popularity bonus so
`сердце`/`баг` land on ❤️/🐛 rather than anatomical hearts and baguettes.

## Project layout

```
app.py                     Flask app, settings storage, API
emoji_search.py            Search index, ranking, normalization
emoji_keywords.json        Generated bilingual keyword index (do not edit)
emojis.py                  Emoji catalog (categories → emojis)
tools/build_emoji_keywords.py  Regenerates emoji_keywords.json
templates/index.html       Single page UI
static/js/app.js           Frontend logic
static/css/style.css       Themes and layout
tests/                     unittest suite (API + search)
```

## Searching / keyword data

`emoji_keywords.json` is generated from
[emojibase-data](https://github.com/milesj/emojibase) (MIT, built on Unicode CLDR)
plus curated slang and phrases from this repository. To rebuild it (network needed
only here):

```bash
python tools/build_emoji_keywords.py            # downloads emojibase-data
python tools/build_emoji_keywords.py --check    # verify the committed file is fresh
```

## Adding emojis

Append entries to `EMOJI_DATA` in `emojis.py` — categories are plain data, no code
changes needed. Then rebuild the keyword index (otherwise the new emoji shows up in
the grid but is not searchable):

```bash
python tools/build_emoji_keywords.py
```

## Tests

```bash
python -m unittest discover -s tests -t .
```

## License

MIT — see [LICENSE](LICENSE). Emoji names/tags come from Unicode CLDR via
emojibase-data (MIT); the bundled fonts keep their original licenses.
