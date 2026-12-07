# QR Code Converter

A small Flask web app that generates customizable QR codes from links, text, Wi-Fi credentials, email, phone, SMS, contact cards, or locations.

The app renders the page, generates QR codes from submitted content on the server, and returns downloadable PNG or SVG images. Generation uses no application database. Saved styles are stored in the user's browser.

## Features

- supports QR codes for text/URL, Wi-Fi, email, phone, SMS, vCard contact, and location
- lets users choose location coordinates on a map or search by address or place name
- generates PNG or SVG files with Python
- shows a preview before download
- can copy the generated QR code image to the clipboard
- supports solid colors and gradients
- supports custom foreground, secondary, and background colors
- supports transparent backgrounds
- customizes module shapes and QR eye styles
- supports built-in icons, searchable emojis, and image uploads as central logos with cleaned QR modules underneath
- supports logo size, resolution quality, error correction, and margin size
- displays readability warnings for risky settings
- sanitizes the output file name automatically
- ready for local development, Docker, and o2switch hosting

The emoji picker ships the [Unicode Emoji 17.0 list](https://www.unicode.org/Public/17.0.0/emoji/emoji-test.txt)
with French, English, and Spanish annotations from [Emojibase 17.0.0](https://emojibase.dev/docs/datasets/).
Emoji artwork is from [Twemoji 17.0.3](https://github.com/jdecked/twemoji/releases/tag/v17.0.3),
licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and is rasterized when selected.
The [source license notices](static/logos/) ship with the assets.
Social badges use marks from [Simple Icons 11.15.0](https://github.com/simple-icons/simple-icons/tree/11.15.0)
on square backgrounds. Trademark terms remain with each brand.

When the location QR type is selected, the map below the coordinate fields loads [Leaflet 1.9.4](https://leafletjs.com/) locally and displays [OpenStreetMap tiles](https://operations.osmfoundation.org/policies/tiles/).
French address and place suggestions use the [IGN Géoplateforme autocomplete service](https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/autocompletion/).
Explicit worldwide searches use the public [Photon demo service](https://github.com/komoot/photon#demo-server) for occasional lookups.
For sustained search traffic, point the app to a dedicated Photon service and update its allowed origin in the content security policy.

## Tech Stack

- Python 3
- Flask for the web app
- `qrcode` + Pillow to generate PNG and SVG QR codes
- Phusion Passenger on o2switch
- Waitress for standalone serving and Docker

## Project Structure

```text
.
|-- app.py
|-- bootstrap.py
|-- Dockerfile
|-- LICENSE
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
|   |-- index.html
|   `-- styles.html
|-- static/
|   |-- icon.png
|   |-- css/
|   |   |-- base.css
|   |   |-- delight.css
|   |   |-- forms.css
|   |   |-- language-switcher.css
|   |   |-- layout.css
|   |   `-- preview.css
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

## Deploy on o2switch

o2switch serves the app through Phusion Passenger. The Flask WSGI callable is `app` in `app.py`.

1. Place the project sources in the application's directory. Keep the Google verification file at the project root.
2. For a new installation, use **Setup Python App** in cPanel. Set **Application Root** to the project directory, select the website's domain, and set **Application Startup File** to `app.py` and **Application Entry Point** to `app`. The existing deployment uses Python 3.11.
3. Activate the virtual environment using the command shown in cPanel and run `python -m pip install -r requirements.txt`.
4. Restart the application in cPanel and confirm that `/health` returns a status of `ok`.

The GitHub Actions deployment records the revision before asking Passenger to restart. It then verifies that the expected revision responds to `/health` and returns a PNG from the generator. If a release needs to be rolled back, revert the release commit on `main` and let CI redeploy. That run restores the dependency versions from the reverted requirements, restarts Passenger, and checks generation again. For a failed dependency install, check the remote virtualenv against the currently deployed requirements before retrying.

[o2switch's Python deployment guide](https://faq.o2switch.fr/cpanel/logiciels/hebergement-python-multi-version/)

## Legal notice and privacy

The legal notice and privacy information are available at `/mentions-legales` with English and Spanish variants. The homepage links to the notice from the generator form and footer.

Set `PRIVACY_CONTROLLER_NAME` and `PRIVACY_CONTACT_EMAIL` in the hosting environment to show the data controller's public identity and contact for privacy requests. Review the hosting-log description if archiving is enabled in cPanel. The notice describes the current default settings for raw access logs.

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
- optional frames, with caption text, a color picker on customizable templates, and built-in or imported fonts

The readability panel gives non-blocking warnings about low contrast, transparency, small margins, decorative finder patterns, and large logos. A four-module margin is the default. The editor defaults to "Match modules when compatible", which follows the square and rounded module styles and uses square finders for other styles. Several decorative finder styles change the center of each finder while keeping its square outline.

Module styles include individual shapes and patterns that join across neighboring cells, such as Volutes, facets, ribbons, and linked ellipses. Saved Sculpted and Arabesque module styles load as Volutes, Notched squares as Classic, and Fine dots as Dots. Choose the finder outline and center independently. The automatic center uses the outline's matching preset. The renderer keeps logos centered where space permits. It can move or size them down near the center to keep finder, alignment, and other function patterns clear. Logo exports use high error correction.

PNG exports are capped at 4,096 pixels per side. Logos must be PNG, JPEG, or WebP, fit within 4,096 pixels per side and 8 megapixels, and occupy at most 2 MiB. For phone, SMS, and contact numbers, use an explicit international prefix to generate an internationally dialable number. Local numbers keep their local digits regardless of the interface language.

The editor defaults to no frame. Framed exports keep a solid QR background and at least four modules of quiet zone. Transparency applies outside the frame. Captions support up to 64 characters. Imported TTF and OTF fonts are available until the page reloads and use at most 768 KiB per file. Styles saved while using an imported font use DM Sans when applied. The SVG export draws captions as paths. The bundled fonts and their licenses are in `qr_code/fonts/`.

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
- `templates/styles.html`: declares the shared stylesheets in cascade order so the browser can discover them in parallel.

Backend QR generation is split by responsibility:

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
- `eye_center` (optional, defaults to `auto`)
- `quality`
- `error_correction`
- `border_size`
- `transparent_background`
- `logo`
- `logo_size`
- `frame_style`, `frame_text`, `frame_color`, `frame_font` and the optional multipart `frame_font_file`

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

GitHub Actions runs the suite on Python 3.11 and 3.13, builds the Docker image, and checks runtime dependencies for known vulnerabilities. Update and verify the pins in `requirements.txt` when upgrading production dependencies.

## License

Copyright (c) 2026 Gob-coder-dev. All rights reserved.

This project is proprietary. The source code is available for viewing only.
Use, modification, distribution, sublicensing, sale, or commercial exploitation
is not permitted without prior written permission.
