# QR Code Converter

A small Flask web app that generates customizable QR codes from links, text, Wi-Fi credentials, email, phone, SMS, contact cards, or locations.

The app does not store submitted QR code content. It renders a web page, accepts form input, generates the QR code on the server, and returns an image preview that can be downloaded or copied from the browser. If optional Supabase analytics are enabled, the app only stores minimal event counters such as `server_visit` and `qr_generated`.

## Features

- supports QR codes for text/URL, Wi-Fi, email, phone, SMS, vCard contact, and location
- generates PNG or SVG files with Python
- shows a preview before download
- can copy the generated QR code image to the clipboard
- supports solid colors and gradients
- supports custom foreground, secondary, and background colors
- supports transparent backgrounds
- customizes module shapes and QR eye styles
- supports central logos with cleaned QR modules underneath
- supports logo size, resolution quality, error correction, and margin size
- displays readability warnings for risky settings
- sanitizes the output file name automatically
- ready for local development, Docker, and Render

## Tech Stack

- Python 3
- Flask for the web app
- `qrcode` + Pillow to generate PNG and SVG QR codes
- Waitress for production serving
- Docker for deployment packaging
- optional Supabase events for lightweight usage analytics

## Project Structure

```text
.
|-- app.py
|-- bootstrap.py
|-- Dockerfile
|-- LICENSE
|-- analytics.py
|-- render.yaml
|-- serve.py
|-- qr_payload.py
|-- qr_service.py
|-- qr_code/
|   |-- __init__.py
|   |-- export.py
|   |-- options.py
|   |-- payload.py
|   |-- rendering.py
|   `-- service.py
|-- requirements.txt
|-- requirements-dev.txt
|-- templates/
|   `-- index.html
|-- static/
|   |-- icon.png
|   |-- css/
|   |   |-- base.css
|   |   |-- delight.css
|   |   |-- forms.css
|   |   |-- language-switcher.css
|   |   |-- layout.css
|   |   |-- preview.css
|   |   `-- style.css
|   `-- js/
|       |-- app.js
|       |-- color-utils.js
|       |-- delight.js
|       |-- form-options.js
|       |-- saved-styles.js
|       |-- i18n.js
|       |-- language.js
|       |-- preview.js
|       `-- qr-api.js
`-- tests/
    |-- test_analytics.py
    |-- test_app.py
    |-- test_qr_payload.py
    `-- test_qr_service.py
```

## Local Installation

### Windows PowerShell

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

## Local Run

For a production-like local run:

```powershell
python serve.py
```

For the Flask development server:

```powershell
python app.py
```

Then open:

```text
http://127.0.0.1:10000
```

If you run `app.py`, the default local URL is:

```text
http://127.0.0.1:5000
```

If a local `.venv` exists, `app.py` and `serve.py` automatically reuse it even when they are started from another Python interpreter.

Waitress and Flask both cap request bodies at 3 MiB. The server allows two simultaneous generations per process by default and replies with `503` and `Retry-After` while all slots are in use. Set `QR_MAX_CONCURRENT_RENDERS` to adjust the limit for the available memory and CPU.

## Docker

Build the image:

```powershell
docker build -t qr-code-converter .
```

Run the container:

```powershell
docker run --rm -p 10000:10000 -e PORT=10000 qr-code-converter
```

Open:

```text
http://127.0.0.1:10000
```

## Deploy on Render

This repository now includes:

- a `Dockerfile`
- a `render.yaml`
- a `/health` endpoint for Render health checks

### Recommended setup

1. Push this repository to GitHub.
2. In Render, create a new Blueprint or Web Service from the repository.
3. Let Render build from the included `Dockerfile`.
4. Use `/health` as the health check path.

If you use the included `render.yaml`, Render can read the service definition directly from the repo root.

### Optional Analytics

For minimal server-side counters, create this Supabase table:

```sql
create table public.analytics_events (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  event_name text not null check (
    event_name in ('server_visit', 'qr_generated')
  )
);

alter table public.analytics_events enable row level security;

create index analytics_events_created_at_idx
on public.analytics_events (created_at desc);

create index analytics_events_event_name_idx
on public.analytics_events (event_name);
```

Then add these Render environment variables:

```text
SUPABASE_URL=https://xxxxx.supabase.co
SUPABASE_SECRET_KEY=sb_secret_xxxxx
ANALYTICS_ENABLED=true
```

The secret key must stay server-side only. When enabled, the app queues a `server_visit` event for `/` and a `qr_generated` event after a successful `/api/qr-code` generation. A single background worker sends events to Supabase. Analytics are best effort and events can be dropped when the queue is full or delivery fails.

Useful Supabase queries:

```sql
select event_name, count(*) as total
from public.analytics_events
group by event_name;
```

```sql
select
  date_trunc('day', created_at)::date as day,
  event_name,
  count(*) as total
from public.analytics_events
group by day, event_name
order by day desc;
```

## Usage

1. Choose a QR code type.
2. Fill in the fields for that type.
3. Choose an output file name.
4. Open advanced options if you want to customize the design.
5. Click `Generate preview`.
6. Download or copy the generated QR code.

Supported QR code types:

- Link or free-form text
- Wi-Fi network
- Email
- Phone call
- SMS
- Contact card with structured first and last name fields
- Location

Advanced options include:

- PNG or SVG export
- named styles saved locally in the browser, with an optional copy of the current logo
- resolution quality
- error correction level
- QR code margin
- foreground/background colors
- gradients
- transparent background
- module and eye shapes
- central logo

The readability panel gives non-blocking warnings about low contrast, transparency, small margins, circular finder patterns, and large logos. A four-module margin and square finder patterns are the defaults. The "match" option keeps square finder patterns for decorative module shapes that do not scan reliably as finder patterns.

PNG exports are capped at 4,096 pixels per side. Logos must be PNG, JPEG, or WebP, fit within 4,096 pixels per side and 8 megapixels, and occupy at most 2 MiB. For phone, SMS, and contact numbers, use an explicit international prefix to generate an internationally dialable number. Local numbers keep their local digits regardless of the interface language.

## Frontend Notes

Frontend behavior is split by responsibility:

- `static/js/language.js`: language metadata and translated text resources.
- `static/js/i18n.js`: browser-language detection, language menu, and text application.
- `static/js/color-utils.js`: color normalization, picker/hex sync, and color easter-egg checks.
- `static/js/form-options.js`: form validation, conditional fields, and advanced options.
- `static/js/saved-styles.js`: saves, applies, renames, and deletes local style presets in IndexedDB.
- `static/js/delight.js`: small contextual surprises. Search for `delightRules` to adjust those hidden UI messages.
- `static/js/preview.js`: preview state, downloads, and clipboard copy.
- `static/js/qr-api.js`: QR generation API call and response handling.
- `static/js/app.js`: orchestration and event binding.
- `static/css/style.css`: CSS entry point that imports `base.css`, `layout.css`, `forms.css`, `preview.css`, `delight.css`, and `language-switcher.css`.

Backend QR generation is split by responsibility:

- `analytics.py`: optional Supabase event tracking for server visits and successful QR generations.
- `qr_code/options.py`: constants, request errors, option resolution, color validation, and file-name sanitization.
- `qr_code/rendering.py`: module/eye drawing, color masks, logo preparation, and SVG shape helpers.
- `qr_code/export.py`: PNG/SVG byte generation.
- `qr_code/payload.py`: typed QR payload builders for text, Wi-Fi, email, phone, SMS, contact, and location.
- `qr_code/service.py`: public QR service API and file-format dispatch.
- `qr_service.py` and `qr_payload.py`: thin compatibility imports for older local imports and tests.

## API Endpoint

The main generation endpoint is:

```text
POST /api/qr-code
```

It accepts form data or JSON. Common fields include:

- `qr_type`
- `text`
- `filename`
- `phone_number`
- `contact_first_name`
- `contact_last_name`
- `contact_org`
- `contact_phone`
- `contact_email`
- `contact_url`
- `output_format`
- `foreground_color`
- `foreground_color_2`
- `background_color`
- `color_mode`
- `module_style`
- `eye_style`
- `quality`
- `error_correction`
- `border_size`
- `transparent_background`
- `logo`
- `logo_size`

The endpoint returns an image attachment with either `image/png` or `image/svg+xml` and sends `Cache-Control: no-store`. Without JavaScript, the text form posts directly to the endpoint and downloads the attachment. Invalid inputs return a JSON error with HTTP `400`. Waitress can reject oversized requests before Flask handles them.

## Where Is the File Saved?

Because this is a web app, the browser controls where the file is saved:

- either the file goes to the default download folder
- or the browser opens a `Save As` dialog, depending on its settings

## Run Tests

```powershell
pytest
```

The test suite verifies that PNG and SVG exports decode with ZXing. To also run the Chromium browser tests in PowerShell, install the browser and enable the browser tests.

```powershell
python -m playwright install --only-shell chromium
$env:QR_BROWSER_TESTS = '1'
python -m pytest
```

GitHub Actions runs the suite on Python 3.13, builds the Docker image, and checks runtime dependencies for known vulnerabilities. Update and verify the pins in `requirements.txt` when upgrading production dependencies.

## License

Copyright (c) 2026 Gob-coder-dev. All rights reserved.

This project is proprietary. The source code is available for viewing only.
Use, modification, distribution, sublicensing, sale, or commercial exploitation
is not permitted without prior written permission.
