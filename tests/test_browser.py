import base64
import io
import os
from threading import Thread
from urllib.parse import urlsplit
from xml.etree import ElementTree

import pytest
import resvg_py
import zxingcpp
from PIL import Image
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

from app import create_app
from qr_code.frame_text import FONT_PATH, FRAME_FONTS
from qr_code.frames import FRAME_TEMPLATES

pytestmark = pytest.mark.skipif(os.environ.get("QR_BROWSER_TESTS") != "1", reason="Browser tests are opt-in")


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        with playwright.chromium.launch(channel=os.environ.get("QR_BROWSER_CHANNEL")) as chromium:
            yield chromium


@pytest.fixture(scope="module")
def app_url():
    server = make_server("127.0.0.1", 0, create_app(), threaded=True)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    thread.join(timeout=5)
    server.server_close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_frames_show_their_available_options_and_export_an_imported_font(browser, app_url, theme):
    with browser.new_page(locale="fr-FR", color_scheme=theme, viewport={"width": 390, "height": 844}) as page:
        page.goto(app_url)
        page.locator(".advanced-options > summary").click()
        page.locator(".option-section--frame > summary").click()
        frames = page.locator("#frame-style")
        no_frame = frames.get_by_role("radio", name="Aucun cadre")
        color = page.locator("#frame-color")
        color_hex = page.locator("#frame-color-hex")
        caption = page.locator("#frame-text")
        font = page.locator("#frame-font")
        upload = page.locator("#frame-font-file")
        expect(no_frame).to_be_checked()
        expect(frames.locator(".shape-choices input")).to_have_count(len(FRAME_TEMPLATES))
        expect(color).to_be_hidden()
        expect(caption).to_be_hidden()
        frames.get_by_role("radio", name="Liseré", exact=True).check()
        expect(color).to_be_visible()
        expect(color_hex).to_be_visible()
        expect(caption).to_be_hidden()
        frames.get_by_role("radio", name="Ticket kraft").check()
        expect(color).to_be_hidden()
        expect(color_hex).to_be_hidden()
        expect(caption).to_be_visible()
        frames.get_by_role("radio", name="Ballons multicolores").check()
        expect(color).to_be_hidden()
        expect(caption).to_be_visible()
        frames.get_by_role("radio", name="Ballons unis").check()
        expect(color).to_be_visible()
        expect(caption).to_be_visible()
        frames.get_by_role("radio", name="Bandeau bas").check()
        expect(color).to_be_visible()
        expect(font.locator("input[type=radio]")).to_have_count(len(FRAME_FONTS))
        expect(font.locator("img")).to_have_count(len(FRAME_FONTS))
        font.locator("summary").click()
        font.get_by_role("radio", name="Titan One").check()
        expect(font.locator("summary")).to_have_text("Titan One")
        sample = font.locator('img[src*="/titan_one.svg"]')
        expect(sample).to_be_visible()
        expect(sample).to_have_js_property("complete", True)
        assert sample.evaluate("(image) => image.naturalWidth > 0 && image.getBoundingClientRect().width === 160")
        expect(sample).to_have_css("filter", "invert(1)" if theme == "dark" else "none")
        font.locator("summary").click()
        color.fill("#174470")
        expect(color_hex).to_have_value("#174470")
        color_hex.fill("21604c")
        caption.fill("Menu du jour")
        expect(color).to_have_value("#21604c")
        expect(color_hex).to_have_value("#21604C")
        expect(upload).to_be_visible()
        upload.set_input_files(FONT_PATH / "IBM-Plex-Mono.ttf")
        expect(page.locator('#frame-custom-choice input')).to_be_checked()
        page.locator("#text").fill("https://example.org/menu")
        page.locator(".export-options > summary").click()
        page.locator("#output-format").select_option("svg")
        page.locator("#submit-button").click()
        expect(page.locator("#preview-image")).to_be_visible()
        with page.expect_download() as downloaded:
            page.locator("#download-button").click()
        svg = downloaded.value.path().read_text(encoding="utf-8")
        assert "<text" not in svg and "scale(" in svg
        assert 'fill="#21604C"' in svg
        page.locator("#reset-options").click()
        expect(no_frame).to_be_checked()
        expect(upload).to_be_hidden()
        expect(color_hex).to_have_value("#25241F")
        expect(page.locator("#preview-outdated")).to_be_visible()
        page.reload()
        assert upload.evaluate("(field) => field.files.length") == 0


def test_downloaded_preview_matches_current_inputs(browser, app_url):
    with browser.new_page(locale="en-US", viewport={"width": 390, "height": 844}) as page:
        page.add_init_script("""(() => {
          // Exercise browsers that preserve Content-Type parameters in a response blob.
          const readBlob = Response.prototype.blob;
          Response.prototype.blob = async function () {
            const blob = await readBlob.call(this);
            if (blob.type.startsWith('image/svg+xml')) {
              return new Blob([blob], { type: 'image/svg+xml; charset=utf-8' });
            }
            return blob;
          };
        })();""")
        page.goto(app_url)
        expect(page.locator('#eye-style input[value="match"]')).to_be_checked()
        page.locator("#text").fill("First preview")
        page.locator("#submit-button").click()
        preview = page.locator("#preview")
        expect(preview).to_be_visible()
        image = page.locator("#preview-image")
        first_src = image.get_attribute("src")

        page.locator("#text").fill("Current preview")
        expect(preview).to_be_visible()
        expect(image).to_have_attribute("src", first_src)
        expect(page.locator("#preview-outdated")).to_be_visible()
        expect(page.locator("#download-button")).to_be_disabled()
        expect(page.locator("#copy-button")).to_be_disabled()
        expect(page.locator("#status")).to_contain_text("Generate a new preview")

        page.locator(".advanced-options > summary").click()
        page.locator(".option-section--format > summary").click()
        page.locator(".export-options > summary").click()
        page.locator("#output-format").select_option("svg")
        page.locator("#border-size").select_option("small")
        expect(page.locator("#border-size")).to_have_accessible_description("Leave a margin of at least four modules for reliable scanning.")
        page.locator(".option-section--format > summary").click()
        page.locator("#submit-button").click()
        expect(page.locator("#preview-outdated")).to_be_hidden()
        expect(image).not_to_have_attribute("src", first_src)
        with page.expect_download() as downloaded:
            page.locator("#download-button").click()
        assert downloaded.value.suggested_filename == "qr-code.svg"
        assert downloaded.value.path().read_bytes().startswith(b"<svg")

        page.locator("#filename").fill("Mon QR: visite.png")
        expect(preview).to_be_visible()
        with page.expect_download() as renamed:
            page.locator("#download-button").click()
        assert renamed.value.suggested_filename == "Mon-QR-visite.svg"

        page.evaluate("""() => {
          Object.defineProperty(navigator, 'clipboard', { value: {
            async write(items) {
              const png = await items[0].getType('image/png');
              window.copiedImage = [...new Uint8Array(await png.slice(0, 8).arrayBuffer())];
            },
          } });
        }""")
        page.locator("#copy-button").click()
        expect(page.locator("#status")).to_have_text("Image copied to clipboard.")
        assert page.evaluate("window.copiedImage") == [137, 80, 78, 71, 13, 10, 26, 10]


def test_builtin_logo_and_emoji_export_and_preserve_preview_while_browsing(browser, app_url):
    with browser.new_page(locale="fr-FR", viewport={"width": 390, "height": 844}, color_scheme="dark") as page:
        page.goto(app_url)
        payload = "https://example.org/logo"
        page.locator("#text").fill(payload)
        page.locator(".advanced-options > summary").click()
        page.locator(".option-section--logo > summary").click()
        tiles = page.locator(".logo-presets .logo-tile")
        expect(tiles).to_have_count(28)
        sizes = tiles.evaluate_all("(tiles) => tiles.map(tile => [tile.offsetWidth, tile.offsetHeight])")
        assert all(w == h == sizes[0][0] and w >= 44 for w, h in sizes)
        for label in ("LinkedIn", "Facebook", "Spotify", "X (Twitter)", "Twitter (oiseau)", "Lien web"):
            expect(page.get_by_role("button", name=label, exact=True)).to_be_visible()
        wifi = page.get_by_role("button", name="Wi-Fi", exact=True)
        wifi.click()
        expect(wifi).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#error-correction")).to_have_value("high")
        selected_logo = page.locator("#selected-logo-preview")
        expect(selected_logo).to_be_visible()
        assert selected_logo.evaluate("""async (image) => {
            await image.decode();
            const canvas = document.createElement('canvas');
            canvas.width = canvas.height = image.naturalWidth;
            const context = canvas.getContext('2d');
            context.drawImage(image, 0, 0);
            const middle = Math.floor(canvas.height / 2);
            const pixels = (x) => [...context.getImageData(x, middle, 1, 1).data];
            return pixels(8).every(channel => channel === 255) &&
                pixels(20).some(channel => channel < 255);
        }""")
        page.locator("#submit-button").click()
        expect(page.locator("#preview-image")).to_be_visible()

        with page.expect_download() as downloaded:
            page.locator("#download-button").click()
        with Image.open(downloaded.value.path()) as image:
            code, = zxingcpp.read_barcodes(image.convert("RGB"), formats=zxingcpp.BarcodeFormat.QRCode)
            assert code.text == payload

        opener = page.locator("#open-emoji-picker")
        dialog = page.locator("#emoji-picker")
        search = dialog.locator("#emoji-search")
        opener.click()
        expect(search).to_be_focused()
        expect(dialog.locator("#emoji-status")).to_contain_text("3953")
        dialog.locator("#emoji-next").click()
        expect(dialog.locator("#emoji-status")).to_contain_text("49")
        search.fill("informaticienne peau legerement mate")
        emoji = dialog.get_by_role("button", name="informaticienne\u202f: peau légèrement mate")
        expect(emoji).to_be_visible()
        search.press("Escape")
        expect(dialog).to_be_hidden()
        expect(opener).to_be_focused()
        expect(page.locator("#download-button")).to_be_enabled()

        opener.click()
        emoji.click()
        expect(dialog).to_be_hidden()
        expect(wifi).to_have_attribute("aria-pressed", "false")
        expect(page.locator("#saved-logo-name")).to_have_text("Émoji 👩🏽‍💻")
        expect(page.locator("#preview-outdated")).to_be_visible()
        page.locator(".export-options > summary").click()
        page.locator("#output-format").select_option("svg")
        page.locator("#submit-button").click()
        expect(page.locator("#download-button")).to_be_enabled()
        with page.expect_download() as downloaded:
            page.locator("#download-button").click()
        svg = downloaded.value.path().read_text(encoding="utf-8")
        logo = ElementTree.fromstring(svg).find(".//{http://www.w3.org/2000/svg}image")
        encoded = logo.get("href").split(",", 1)[1]
        with Image.open(io.BytesIO(base64.b64decode(encoded))) as embedded:
            rgb = embedded.convert("RGB")
            top_edge = rgb.crop((0, 0, rgb.width, max(1, rgb.height // 16)))
            assert top_edge.getextrema() == ((255, 255),) * 3
        image = Image.open(io.BytesIO(resvg_py.svg_to_bytes(svg_string=svg))).convert("RGB")
        code, = zxingcpp.read_barcodes(image, formats=zxingcpp.BarcodeFormat.QRCode)
        assert code.text == payload
        page.locator("#remove-logo").click()
        expect(page.locator("#selected-logo")).to_be_hidden()
        expect(page.locator("#error-correction")).to_have_value("medium")


def test_solid_logo_color_survives_saved_style_and_can_revert_to_original(browser, app_url):
    with browser.new_page(locale="fr-FR", viewport={"width": 390, "height": 844}) as page:
        page.goto(app_url)
        page.locator(".advanced-options > summary").click()
        page.locator(".option-section--logo > summary").click()
        controls = page.locator("#logo-color-options")
        expect(controls).to_be_hidden()
        page.get_by_role("button", name="Wi-Fi", exact=True).click()
        expect(controls).to_be_visible()
        mode = controls.locator("#logo-color-mode")
        hex_code = controls.locator("#logo-color-hex")
        mode.select_option("solid")
        hex_code.fill("ffee33")
        hex_code.press("Enter")
        expect(hex_code).to_have_value("#FFEE33")

        page.get_by_role("button", name="Instagram", exact=True).click()
        expect(page.locator("#saved-logo-name")).to_have_text("Instagram")
        expect(hex_code).to_have_value("#FFEE33")
        selected = page.locator("#selected-logo-preview")

        def badge_color():
            return selected.evaluate("""async (image) => {
                await image.decode();
                const canvas = document.createElement('canvas');
                canvas.width = canvas.height = image.naturalWidth;
                const context = canvas.getContext('2d');
                context.drawImage(image, 0, 0);
                return [...context.getImageData(25, 128, 1, 1).data];
            }""")

        assert badge_color() == [255, 238, 51, 255]
        page.locator("#saved-style-new").click()
        page.locator("#saved-style-name").fill("Logo jaune")
        page.locator("#saved-style-logo").check()
        page.locator("#saved-style-save").click()
        expect(page.locator("#saved-style-dialog")).to_be_hidden()
        page.reload()
        page.locator(".advanced-options > summary").click()
        page.locator("#saved-style-picker > summary").click()
        page.get_by_role("button", name="Logo jaune", exact=True).click()
        page.locator(".option-section--logo > summary").click()
        expect(mode).to_have_value("solid")
        expect(hex_code).to_have_value("#FFEE33")
        assert badge_color() == [255, 238, 51, 255]
        custom_src = selected.get_attribute("src")
        mode.select_option("original")
        expect(hex_code).to_be_hidden()
        expect(selected).not_to_have_attribute("src", custom_src)
        assert badge_color() != [255, 238, 51, 255]


def test_invalid_email_has_a_field_error_then_can_be_corrected(browser, app_url):
    with browser.new_page(locale="fr-FR", viewport={"width": 390, "height": 640}) as page:
        page.goto(app_url)
        page.locator("#qr-type").select_option("email")
        email = page.locator("#email-to")
        email.fill("adresse-invalide")
        page.locator("#submit-button").click()
        expect(email).to_be_focused()
        expect(email).to_have_attribute("aria-invalid", "true")
        expect(email).to_have_accessible_description("Saisissez une adresse e-mail valide.")
        expect(page.locator("#preview")).to_be_hidden()

        email.fill("qr@example.com")
        expect(page.locator("#qr-field-error")).to_have_count(0)
        page.locator("#submit-button").click()
        expect(page.locator("#preview-image")).to_be_in_viewport(ratio=1)
        expect(page.locator("#preview-title")).to_be_focused()


def test_localized_errors_point_to_the_field_that_needs_correction(browser, app_url):
    with browser.new_page(locale="fr-FR", viewport={"width": 390, "height": 844}) as page:
        page.goto(app_url)
        submit = page.locator("#submit-button")
        error = page.locator("#qr-field-error")

        page.locator("#qr-type").select_option("contact")
        last_name = page.locator("#contact-last-name")
        expect(last_name).to_have_attribute("required", "")
        page.locator("#contact-first-name").fill("Camille")
        submit.click()
        expect(last_name).to_be_focused()
        expect(error).to_have_text("Saisissez le nom du contact.")

        page.locator("#qr-type").select_option("location")
        latitude = page.locator("#location-latitude")
        latitude.fill("91")
        page.locator("#location-longitude").fill("2,35")
        submit.click()
        expect(latitude).to_be_focused()
        expect(latitude).to_have_attribute("aria-describedby", "qr-field-error")
        expect(error).to_have_text("Saisissez une latitude comprise entre −90 et 90.")
        page.locator(".leaflet-control-zoom-in").wait_for()
        page.locator("#language-button").click()
        page.locator('button[data-language="es"]').click()
        expect(error).to_have_text("Introduce una latitud entre −90 y 90.")
        expect(page.locator(".leaflet-control-zoom-in")).to_have_accessible_name("Acercar")
        page.locator("#language-button").click()
        page.locator('button[data-language="fr"]').click()

        page.locator("#qr-type").select_option("text")
        page.locator("#text").fill("Validation de l’aperçu")
        page.locator(".advanced-options > summary").click()
        page.locator(".option-section--colors > summary").click()
        color = page.locator("#foreground-color-hex")
        color.fill("#FFFFFF")
        submit.click()
        expect(color).to_be_focused()
        expect(error).to_contain_text("une couleur de QR")
        color.fill("#000000")
        expect(error).to_have_count(0)

        page.locator(".option-section--logo > summary").click()
        logo = page.locator("#logo")
        logo.set_input_files({"name": "invalid.png", "mimeType": "image/png", "buffer": b"not an image"})
        submit.click()
        expect(logo).to_be_focused()
        expect(logo).to_have_attribute("aria-describedby", "logo-hint qr-field-error")
        expect(error).to_contain_text("Utilisez un logo PNG")


def test_inline_location_map_syncs_coordinates_and_generates_location_qrs(browser, app_url):
    with browser.new_page(locale="fr-FR", viewport={"width": 390, "height": 844}) as page:
        tile = io.BytesIO()
        Image.new("RGB", (256, 256), "#E5EDE5").save(tile, "PNG")
        page.route("https://tile.openstreetmap.org/**", lambda route: route.fulfill(
            content_type="image/png", body=tile.getvalue(),
        ))
        french_searches = []
        world_searches = []

        def find_address(route):
            french_searches.append(route.request.url)
            route.fulfill(headers={"Access-Control-Allow-Origin": "*"}, json={"results": [] if "London" in route.request.url else [
                {"x": 2.295, "y": 48.858, "kind": "street", "fulltext": "Avenue Anatole France, 75007 Paris"},
                {"x": 2.293, "y": 48.857, "kind": "housenumber", "fulltext": "12 Avenue Anatole France, 75007 Paris"},
                {"x": 2.294597, "y": 48.858819, "kind": "housenumber", "fulltext": "5 Avenue Anatole France, 75007 Paris"},
            ]})

        def find_place(route):
            world_searches.append(route.request.url)
            if len(world_searches) == 1:
                route.fulfill(status=503, headers={"Access-Control-Allow-Origin": "*"}, json={})
                return
            route.fulfill(headers={"Access-Control-Allow-Origin": "*"}, json={"features": [{
                "geometry": {"type": "Point", "coordinates": [-0.0754, 51.5055]},
                "properties": {"name": "Tower Bridge", "city": "London"},
            }]})

        page.route("https://data.geopf.fr/geocodage/completion/**", find_address)
        page.route("https://photon.komoot.io/**", find_place)
        page.goto(app_url)
        assert not page.locator("head script[src*='leaflet']").count()
        qr_type = page.locator("#qr-type")
        picker = page.locator("#location-map-picker")
        expect(picker).to_be_hidden()
        qr_type.select_option("location")
        expect(picker).to_be_visible()
        latitude = page.locator("#location-latitude")
        longitude = page.locator("#location-longitude")
        latitude.fill("48,8566")
        longitude.fill("2.3522")
        selection = picker.locator("#location-map-selection")
        expect(selection).to_contain_text("48.8566, 2.3522")
        expect(latitude).to_have_value("48,8566")
        marker = picker.locator(".leaflet-marker-icon")
        expect(marker).to_be_visible()
        surface = picker.locator("#location-map")
        surface.click(position={"x": 80, "y": 120})
        expect(latitude).not_to_have_value("48,8566")
        expect(longitude).not_to_have_value("2.3522")
        clicked = latitude.input_value()
        marker.drag_to(surface, target_position={"x": 155, "y": 172})
        expect(latitude).not_to_have_value(clicked)

        query = picker.locator("#location-search")
        top = surface.bounding_box()["y"]
        query.fill("5 avenue Anatole France Paris")
        listbox = picker.get_by_role("listbox")
        expect(listbox).to_be_visible()
        expect(listbox.get_by_role("option").first).to_have_text("5 Avenue Anatole France, 75007 Paris")
        expect(listbox.get_by_text("Rue uniquement")).to_be_visible()
        assert surface.bounding_box()["y"] == top
        assert len(french_searches) == 1 and not world_searches
        query.press("ArrowDown")
        expect(listbox.get_by_role("option").first).to_have_attribute("aria-selected", "true")
        query.press("Enter")
        expect(listbox).to_be_hidden()
        expect(latitude).to_have_value("48.858819")
        expect(longitude).to_have_value("2.294597")
        expect(page.locator("#preview")).to_be_hidden()

        query.fill("Tower Bridge London")
        expect(picker.locator("#location-search-status")).to_have_text("Aucun lieu trouvé en France.")
        assert not world_searches
        listbox.get_by_role("option", name="Rechercher dans le monde").click()
        expect(picker.locator("#location-search-status")).to_have_text("Impossible de joindre le service de recherche.")
        expect(listbox.get_by_role("option", name="Saisir les coordonnées")).to_be_visible()
        query.press("ArrowDown")
        query.press("Enter")
        listbox.get_by_role("option", name="Tower Bridge, London").click()
        assert len(world_searches) == 2
        expect(latitude).to_have_value("51.5055")
        expect(longitude).to_have_value("-0.0754")

        qr_type.select_option("text")
        expect(picker).to_be_hidden()
        qr_type.select_option("location")
        expect(marker).to_be_visible()
        expect(selection).to_contain_text("51.5055, -0.0754")

        page.locator("#submit-button").click()
        expect(page.locator("#download-button")).to_be_enabled()
        with page.expect_download() as downloaded:
            page.locator("#download-button").click()
        with Image.open(downloaded.value.path()) as image:
            code, = zxingcpp.read_barcodes(image.convert("RGB"), formats=zxingcpp.BarcodeFormat.QRCode)
            assert code.text == "geo:51.5055,-0.0754"

        hint = page.locator("#location-directions-hint")
        expect(hint).to_be_hidden()
        page.locator('input[name="location_action"][value="directions"]').check()
        expect(hint).to_be_visible()
        expect(page.locator("#preview-outdated")).to_be_visible()
        expect(page.locator("#download-button")).to_be_disabled()
        expect(latitude).to_have_value("51.5055")
        expect(longitude).to_have_value("-0.0754")

        page.locator("#submit-button").click()
        expect(page.locator("#download-button")).to_be_enabled()
        with page.expect_download() as downloaded:
            page.locator("#download-button").click()
        with Image.open(downloaded.value.path()) as image:
            code, = zxingcpp.read_barcodes(image.convert("RGB"), formats=zxingcpp.BarcodeFormat.QRCode)
            assert code.text == "https://www.google.com/maps/dir/?api=1&destination=51.5055%2C-0.0754"


@pytest.mark.parametrize("width", [390, 1440])
def test_whatsapp_and_event_forms_export_qr_codes(browser, app_url, width):
    with browser.new_page(locale="fr-FR", timezone_id="Europe/Paris", viewport={"width": width, "height": 900}) as page:
        page.goto(app_url)
        qr_type = page.locator("#qr-type")
        submit = page.locator("#submit-button")
        number = page.locator("#whatsapp-number")
        download = page.locator("#download-button")

        qr_type.select_option("whatsapp")
        number.fill("06 12 34 56 78")
        submit.click()
        expect(number).to_have_attribute("aria-invalid", "true")
        page.locator("#whatsapp-number-region").select_option("FR")
        expect(page.locator("#whatsapp-number-encoded")).to_contain_text("+33612345678")
        page.locator("#whatsapp-message").fill("Café & thé ?")
        submit.click()
        expect(download).to_be_enabled()
        with page.expect_download() as downloaded:
            download.click()
        with Image.open(downloaded.value.path()) as image:
            code, = zxingcpp.read_barcodes(image.convert("RGB"), formats=zxingcpp.BarcodeFormat.QRCode)
            assert code.text == "https://wa.me/33612345678?text=Caf%C3%A9%20%26%20th%C3%A9%20%3F"

        qr_type.select_option("event")
        expect(number).to_be_disabled()
        expect(download).to_be_disabled()
        expect(page.locator("#event-timezone")).to_have_value("Europe/Paris")
        page.locator("#event-title").fill("Café à Paris")
        page.locator("#event-start").fill("2027-07-14T18:00")
        end = page.locator("#event-end")
        end.fill("2027-07-14T17:00")
        submit.click()
        expect(end).to_have_attribute("aria-invalid", "true")
        end.fill("2027-07-14T20:00")
        page.locator("#event-location").fill("Paris")
        submit.click()
        expect(download).to_be_enabled()
        with page.expect_download() as downloaded:
            download.click()
        with Image.open(downloaded.value.path()) as image:
            code, = zxingcpp.read_barcodes(image.convert("RGB"), formats=zxingcpp.BarcodeFormat.QRCode)
            assert b"BEGIN:VEVENT\r\n" in code.bytes
            assert b"DTSTART:20270714T160000Z\r\nDTEND:20270714T180000Z\r\n" in code.bytes
            assert "SUMMARY:Café à Paris\r\nLOCATION:Paris".encode("utf-8") in code.bytes


@pytest.mark.parametrize("width", [390, 1440])
def test_phone_sms_and_contact_share_the_country_selector(browser, app_url, width):
    with browser.new_page(locale="fr-FR", viewport={"width": width, "height": 900}) as page:
        page.goto(app_url)
        qr_type = page.locator("#qr-type")
        download = page.locator("#download-button")

        def exported_payload():
            page.locator("#submit-button").click()
            expect(download).to_be_enabled()
            with page.expect_download() as downloaded:
                download.click()
            with Image.open(downloaded.value.path()) as image:
                code, = zxingcpp.read_barcodes(image.convert("RGB"), formats=zxingcpp.BarcodeFormat.QRCode)
                return code.bytes.decode("utf-8")

        qr_type.select_option("phone")
        region = page.locator("#phone-number-region")
        number = page.locator("#phone-number")
        face = page.locator(".phone-region-face").first
        expect(face).to_have_text("Pays")
        region_box = region.bounding_box()
        number_box = number.bounding_box()
        assert abs(region_box["y"] - number_box["y"]) <= 1
        assert region_box["width"] < number_box["width"]

        page.locator("#phone-number").fill("02 1234 5678")
        region.select_option("IT")
        expect(region.locator('option[value="IT"]')).to_have_text("Italie 🇮🇹 (+39)")
        expect(face).to_have_text("+39")
        flag = face.locator("img")
        expect(flag).to_be_visible()
        assert flag.evaluate("(image) => image.decode().then(() => image.naturalWidth)") > 0
        expect(page.locator("#phone-number-encoded")).to_contain_text("+390212345678")
        assert exported_payload() == "tel:+390212345678"
        region.select_option("")
        expect(face).to_have_text("Pays")
        expect(flag).to_be_hidden()
        expect(download).to_be_disabled()
        assert exported_payload() == "tel:0212345678"

        qr_type.select_option("sms")
        page.locator("#sms-number-region").select_option("FR")
        page.locator("#sms-number").fill("+44 20 8366 1177")
        expect(page.locator("#sms-number-encoded")).to_contain_text("+442083661177")
        page.locator("#sms-message").fill("Bonjour & salut")
        assert exported_payload() == "sms:+442083661177?body=Bonjour%20%26%20salut"

        qr_type.select_option("contact")
        page.locator("#contact-first-name").fill("Jean")
        page.locator("#contact-last-name").fill("Dupont")
        page.locator("#contact-phone-region").select_option("FR")
        page.locator("#contact-phone").fill("06 12 34 56 78")
        expect(page.locator("#contact-job-title")).to_be_hidden()
        page.get_by_text("Plus de détails", exact=True).click()
        page.locator("#contact-job-title").fill("Ingénieur")
        page.locator("#contact-second-phone-region").select_option("GB")
        page.locator("#contact-second-phone").fill("020 8366 1177")
        page.locator("#contact-street").fill("1 rue du Port")
        page.locator("#contact-city").fill("Paris")
        page.locator("#contact-postal-code").fill("75001")
        page.locator("#contact-country").fill("France")
        payload = exported_payload()
        assert "TEL;TYPE=CELL:+33612345678" in payload
        assert "TEL;TYPE=VOICE:+442083661177" in payload
        assert "TITLE:Ingénieur" in payload
        assert "ADR:;;1 rue du Port;Paris;;75001;France" in payload


@pytest.mark.parametrize("width", [390, 1440])
def test_preview_does_not_move_generation_controls(browser, app_url, width):
    with browser.new_page(locale="fr-FR", viewport={"width": width, "height": 900}, reduced_motion="reduce") as page:
        page.goto(app_url)
        page.locator("#text").fill("https://example.com")
        submit = page.locator("#submit-button")
        submit.scroll_into_view_if_needed()
        document_top = "(element) => element.getBoundingClientRect().top + scrollY"
        before = submit.evaluate(document_top)
        frame_before = page.locator(".preview-frame").bounding_box()
        submit.click()
        expect(page.locator("#preview-image")).to_be_visible()
        expect(page.locator("#preview-image")).to_be_in_viewport(ratio=1)
        expect(page.locator("#download-button")).to_be_enabled()
        assert abs(submit.evaluate(document_top) - before) <= 1
        assert abs(page.locator(".preview-frame").bounding_box()["height"] - frame_before["height"]) <= 1


def test_shape_samples_support_keyboard_selection_and_reset(browser, app_url):
    with browser.new_page(locale="fr-FR", viewport={"width": 390, "height": 844}) as page:
        page.goto(app_url)
        page.locator(".advanced-options > summary").click()
        page.locator(".option-section--shapes > summary").press("Space")
        modules = page.get_by_role("group", name="Forme des modules")
        eyes = page.get_by_role("group", name="Contour des yeux")
        center = page.get_by_role("group", name="Centre des yeux")
        expect(modules.get_by_role("radio")).to_have_count(26)
        expect(modules.locator('input:is([value="sculpted"], [value="arabesque"], [value="notched"], [value="fine_dots"])')).to_have_count(0)
        assert modules.locator("input").evaluate_all("(inputs) => inputs.slice(0, 6).map(input => input.value)") == [
            "square", "rounded", "gapped", "circle", "horizontal", "vertical",
        ]
        expect(eyes.get_by_role("radio")).to_have_count(21)
        expect(center.get_by_role("radio")).to_have_count(23)
        automatic = eyes.get_by_role("radio", name="Identique aux modules si compatible")
        expect(automatic).to_be_checked()
        expect(eyes.locator(".shape-choice--text input")).to_have_value("match")
        expect(eyes.locator(".shape-choices input")).to_have_count(20)
        expect(eyes.locator(".shape-current")).to_be_hidden()
        expect(center.locator(".shape-choice--text input")).to_have_value("auto")
        expect(center.locator(".shape-choice--text input")).to_be_checked()
        expect(center.locator(".shape-choices input")).to_have_count(22)
        expect(center.locator(".shape-current")).to_be_hidden()
        expect(modules.locator(".shape-illustration").first).to_be_visible()
        for value in ("sparkle", "tilted_squares", "soft_plus", "diagonal_cross"):
            path = modules.locator(f'label:has(input[value="{value}"]) path')
            assert path.get_attribute("d").count("M") == 7
        expect(eyes.locator(".shape-illustration").first).to_be_visible()
        assert eyes.locator("svg path").evaluate_all("(paths) => paths.map(path => path.getAttribute('d').match(/M/g).length)") == [2] * 20
        assert center.locator('label:has(input[value^="bars"]) path:not([fill-opacity])').evaluate_all(
            "(paths) => paths.map(path => path.getAttribute('d').match(/M/g).length)"
        ) == [3, 3]

        modules.get_by_role("radio", name="Classique").focus()
        page.keyboard.press("ArrowRight")
        expect(modules.get_by_role("radio", name="Arrondi", exact=True)).to_be_checked()
        expect(modules.locator(".shape-current")).to_have_text("Arrondi")
        automatic.focus()
        page.keyboard.press("ArrowRight")
        expect(eyes.get_by_role("radio", name="Classique")).to_be_checked()
        page.keyboard.press("ArrowLeft")
        expect(automatic).to_be_checked()
        assert page.locator("#qr-form").evaluate(
            "(form) => ['module_style', 'eye_style'].map(name => new FormData(form).get(name))"
        ) == ["rounded", "match"]
        modules.get_by_role("radio", name="Ellipses liées").check()
        eyes.get_by_role("radio", name="Contour sculpté").check()
        expect(eyes.locator(".shape-current")).to_have_text("Contour sculpté")
        expect(eyes.locator(".shape-current")).to_be_visible()
        center.get_by_role("radio", name="Croix diagonale").check()
        expect(modules.locator(".shape-illustration").first).to_be_visible()
        expect(eyes.locator(".shape-illustration").first).to_be_visible()
        expect(page.locator(".readability-warning:not([hidden])")).to_have_count(0)
        assert page.locator("#qr-form").evaluate(
            "(form) => ['module_style', 'eye_style', 'eye_center'].map(name => new FormData(form).get(name))"
        ) == ["ellipse", "sculpted", "saltire"]
        page.locator("#reset-options").click()
        expect(modules.get_by_role("radio", name="Classique")).to_be_checked()
        expect(automatic).to_be_checked()
        expect(eyes.locator(".shape-current")).to_be_hidden()
        expect(center.get_by_role("radio", name="Selon le contour")).to_be_checked()
        expect(center.locator(".shape-current")).to_be_hidden()


def test_in_flight_preview_is_discarded_on_edit(browser, app_url):
    with browser.new_page(locale="en-US") as page:
        page.goto(app_url)
        page.locator("#text").fill("Previous preview")
        page.locator("#submit-button").click()
        image = page.locator("#preview-image")
        expect(image).to_be_visible()
        first_src = image.get_attribute("src")

        page.route("**/api/qr-code", lambda _route: None, times=1)
        page.locator("#text").fill("Pending preview")
        with page.expect_request("**/api/qr-code"):
            page.locator("#submit-button").click()
        expect(page.locator("#submit-button")).to_be_disabled()
        expect(image).to_have_attribute("src", first_src)
        page.locator("#text").fill("New content")
        expect(page.locator("#submit-button")).to_be_enabled()
        expect(image).to_have_attribute("src", first_src)
        page.route("**/api/qr-code", lambda route: route.fulfill(content_type="image/png", body=b"invalid image"), times=1)
        page.locator("#submit-button").click()
        expect(page.locator("#status")).to_have_attribute("data-state", "error")
        expect(image).to_have_attribute("src", first_src)
        expect(page.locator("#preview-outdated")).to_be_visible()
        expect(page.locator("#download-button")).to_be_disabled()

        page.locator("#submit-button").click()
        expect(page.locator("#preview-outdated")).to_be_hidden()
        expect(image).not_to_have_attribute("src", first_src)


def test_privacy_notice_is_linked_in_the_interface_language(browser, app_url):
    with browser.new_page(locale="es-ES", color_scheme="light", viewport={"width": 1440, "height": 900}) as page:
        errors = []
        page.on("pageerror", lambda error: errors.append(error))
        page.goto(app_url)
        disclosure = page.locator("#qr-form > .form-privacy:first-child")
        expect(disclosure.get_by_role("link")).to_have_attribute("href", "/mentions-legales/es#confidentialite")
        page.set_viewport_size({"width": 320, "height": 640})
        expect(page.locator("#qr-form .form-privacy")).to_be_visible()
        page.locator("#qr-form .form-privacy a").click()
        expect(page.get_by_role("heading", name="Aviso legal y privacidad")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth") == 320
        article = page.locator(".legal-page")
        mobile_width = article.bounding_box()["width"]
        previous_sizes = None
        for width in (320, 1024, 1440, 1920):
            page.set_viewport_size({"width": width, "height": 900})
            assert page.evaluate("document.documentElement.scrollWidth") == width
            font_sizes = article.evaluate("""element => ['p', 'h2', 'h3'].map(
                selector => parseFloat(getComputedStyle(element.querySelector(selector)).fontSize)
            )""")
            if previous_sizes:
                assert all(size - previous >= 1 for size, previous in zip(font_sizes, previous_sizes))
            previous_sizes = font_sizes
        assert article.bounding_box()["width"] > 1000 > mobile_width
        theme = page.locator("#theme-button")
        expect(theme).to_have_attribute("aria-pressed", "false")
        theme.click()
        expect(theme).to_have_attribute("aria-pressed", "true")
        languages = page.locator("#language-button")
        expect(page.locator("#language-button-code")).to_have_text("ES")
        expect(languages).to_have_accessible_name("ES Cambiar idioma")
        languages.press("Enter")
        page.keyboard.press("Tab")
        page.keyboard.press("Escape")
        expect(languages).to_be_focused()
        languages.click()
        page.locator("#language-menu").get_by_role("link", name="Français", exact=True).click()
        expect(page).to_have_title("Mentions légales et confidentialité | PixelLabo")
        expect(languages).to_have_accessible_name("FR Changer de langue")
        expect(theme).to_have_attribute("aria-pressed", "true")
        page.get_by_role("link", name="Retour au générateur").click()
        expect(languages).to_have_accessible_name("FR Changer de langue")
        expect(theme).to_have_attribute("aria-pressed", "true")
        assert not errors


def test_native_form_posts_without_adding_input_to_url(browser, app_url):
    with browser.new_page(java_script_enabled=False, accept_downloads=True) as page:
        page.goto(app_url)
        expect(page.locator("#qr-type")).to_be_hidden()
        expect(page.locator("#text")).to_have_attribute("required", "")
        expect(page.locator("#submit-button")).to_have_accessible_name("Télécharger le QR code")
        page.locator("#text").fill("private-example-value")
        page.locator("#filename-native").fill("Native export")
        with page.expect_request("**/api/qr-code") as submitted, page.expect_download() as downloaded:
            page.locator("#submit-button").click()
        request = submitted.value
        assert request.method == "POST"
        assert not urlsplit(request.url).query
        assert downloaded.value.suggested_filename == "Native-export.png"
        page.locator("#text").fill(" ")
        with page.expect_response("**/api/qr-code") as rejected:
            page.locator("#submit-button").click()
        assert rejected.value.status == 400
        expect(page.get_by_role("alert")).to_contain_text("Vérifiez que le contenu")


def test_site_link_easter_eggs_use_the_current_origin(browser, app_url):
    with browser.new_page(locale="en-US") as page:
        page.goto(app_url)
        text = page.locator("#text")
        message = page.locator("#content-delight")
        for address in (app_url, f"{app_url}/?source=test", urlsplit(app_url).netloc):
            text.fill(address)
            expect(message).to_contain_text("QRception")

        text.fill(f"{app_url}/health")
        expect(message).to_contain_text("Still alive")
        text.fill("http://127.0.0.1:1/")
        expect(message).to_have_text("Developer mode detected.")
        text.fill("https://example.com/")
        expect(message).to_be_hidden()


def test_palette_suggestions_apply_and_undo_without_changing_content(browser, app_url):
    with browser.new_page(locale="fr-FR", viewport={"width": 390, "height": 844}) as page:
        page.goto(app_url)
        page.locator("#text").fill("https://example.org")
        page.locator(".advanced-options > summary").click()
        page.locator(".option-section--colors > summary").click()
        foreground = page.locator("#foreground-color-hex")
        background = page.locator("#background-color-hex")
        foreground.fill("#6D83B5")
        background.fill("#A4B5DB")

        trigger = page.get_by_role("button", name="Suggérer des corrections")
        choices = page.locator("#palette-choices")
        trigger.click()
        expect(choices.get_by_role("button")).to_have_count(3)
        expect(choices.get_by_role("button").first).to_contain_text("Équilibrer toute la palette")
        choices.get_by_role("button", name="Conserver la couleur du QR").click()
        expect(foreground).to_have_value("#6D83B5")
        expect(background).not_to_have_value("#A4B5DB")
        expect(page.locator("#contrast-warning")).to_be_hidden()
        expect(page.locator("#text")).to_have_value("https://example.org")
        page.locator("#submit-button").click()
        expect(page.locator("#preview-image")).to_be_visible()
        page.get_by_role("button", name="Annuler la correction").click()
        expect(background).to_have_value("#A4B5DB")
        expect(page.locator("#contrast-warning")).to_be_visible()
        expect(page.locator("#download-button")).to_be_disabled()

        page.locator("#color-mode").select_option("horizontal")
        page.locator("#foreground-color-2-hex").fill("#7995C1")
        trigger.click()
        expect(choices.get_by_role("button")).to_have_count(4)
        choices.get_by_role("button", name="Conserver la couleur secondaire").click()
        expect(page.locator("#foreground-color-2-hex")).to_have_value("#7995C1")
        expect(page.locator("#contrast-warning")).to_be_hidden()


def test_contextual_easter_eggs_in_editor_sections(browser, app_url):
    with browser.new_page(locale="fr-FR") as page:
        page.goto(app_url)

        def check(target, key):
            message = page.evaluate(
                "(key) => qrLanguageConfig.translations[document.documentElement.lang]['delight.' + key]", key
            )
            expect(page.locator(f"#{target}-delight")).to_have_text(message)
            expect(page.locator(f"#{target}-delight")).to_be_visible()

        text = page.locator("#text")
        for value, key in (
            ("https://youtu.be/dQw4w9WgXcQ", "rickGive"),
            ("https://www.google.com/search?q=qr+code", "google"),
            ("https://teampeps.fr/", "teamPeps"),
            ("42", "answer42"),
            ("bonjour", "hello"),
        ):
            text.fill(value)
            check("content", key)

        page.locator(".export-options > summary").click()
        filename = page.locator("#filename")
        for value, key in (("rickroll", "rickGive"), ("secret", "secret"), ("test", "test"), ("qr-code", "defaultFile")):
            filename.fill(value)
            check("filename", key)
        text.fill("https://youtu.be/dQw4w9WgXcQ")
        filename.fill("rickroll")
        check("filename", "rickDown")

        page.locator("#qr-type").select_option("contact")
        page.locator("#contact-first-name").fill("François")
        page.locator("#contact-org").fill("Clair Obscur")
        check("contact", "clairObscur")
        page.locator("#qr-type").select_option("wifi")
        page.locator("#wifi-ssid").fill("liber-tea")
        page.locator("#wifi-password").fill("up right down down down")
        check("wifi", "helldivers")

        page.locator(".advanced-options > summary").click()
        page.locator(".option-section--colors > summary").click()
        foreground = page.locator("#foreground-color-hex")
        foreground.fill("#FFFFFF")
        check("color", "hiddenQr")
        expect(page.locator(".option-section--colors #color-delight + #contrast-warning")).to_be_visible()
        page.locator("#color-mode").select_option("horizontal")
        foreground.fill("#0055A4")
        page.locator("#foreground-color-2-hex").fill("#EF4135")
        check("color", "france")
        for _ in range(10):
            page.locator("#reset-options").click()
        check("reset", "reset")


def test_theme_follows_system_and_remembers_manual_choice_in_cookie(browser, app_url):
    with browser.new_page(locale="fr-FR", color_scheme="dark", viewport={"width": 390, "height": 844}) as page:
        page.goto(app_url)
        body = page.locator("body")
        toggle = page.get_by_role("button", name="Thème sombre")
        expect(body).to_have_css("background-color", "rgb(23, 23, 25)")
        expect(toggle).to_have_attribute("aria-pressed", "true")
        expect(toggle.locator(".theme-sun")).to_be_visible()
        assert not page.context.cookies()

        page.emulate_media(color_scheme="light")
        expect(body).to_have_css("background-color", "rgb(250, 250, 248)")
        expect(toggle).to_have_attribute("aria-pressed", "false")
        expect(toggle.locator(".theme-moon")).to_be_visible()
        assert not page.context.cookies()

        toggle.press("Enter")
        expect(body).to_have_css("background-color", "rgb(23, 23, 25)")
        assert [(cookie["name"], cookie["value"]) for cookie in page.context.cookies()] == [("qr_theme", "dark")]
        page.reload()
        expect(body).to_have_css("background-color", "rgb(23, 23, 25)")
        expect(toggle).to_have_attribute("aria-pressed", "true")

        page.emulate_media(color_scheme="dark")
        toggle.click()
        expect(body).to_have_css("background-color", "rgb(250, 250, 248)")
        assert [(cookie["name"], cookie["value"]) for cookie in page.context.cookies()] == [("qr_theme", "light")]
        page.reload()
        expect(body).to_have_css("background-color", "rgb(250, 250, 248)")
        expect(toggle).to_have_attribute("aria-pressed", "false")


@pytest.mark.parametrize("width", [320, 390, 901, 1440, 1920])
def test_workspace_uses_desktop_columns_and_mobile_stack(browser, app_url, width):
    with browser.new_page(locale="fr-FR", viewport={"width": width, "height": 800}) as page:
        page.goto(app_url)
        page.locator(".advanced-options > summary").click()
        form, result = [page.locator(selector).bounding_box() for selector in ("#qr-form", ".result")]
        if width > 900:
            assert result["x"] >= form["x"] + form["width"]
            expect(page.locator(".preview-empty")).to_be_visible()
        else:
            assert result["y"] >= form["y"] + form["height"]
            expect(page.locator(".preview-empty")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth") == width

        page.locator("#language-button").focus()
        page.keyboard.press("Enter")
        page.keyboard.press("Tab")
        page.keyboard.press("Escape")
        expect(page.locator("#language-button")).to_be_focused()
        page.evaluate("window.scrollTo(0, 300)")
        assert page.locator(".language-switcher").bounding_box()["y"] < 0


@pytest.mark.parametrize("viewport", [{"width": 901, "height": 600}, {"width": 1366, "height": 768}])
def test_desktop_can_update_and_download_without_scrolling_back(browser, app_url, viewport):
    with browser.new_page(locale="fr-FR", viewport=viewport) as page:
        page.goto(app_url)
        page.locator("#text").fill("https://example.com")
        page.locator(".advanced-options > summary").click()
        page.locator(".option-section--format > summary").click()
        page.locator("#border-size").select_option("small")
        page.locator(".option-section--shapes > summary").click()
        page.locator("#reset-options").scroll_into_view_if_needed()
        scroll_before = page.evaluate("window.scrollY")
        assert scroll_before > 0

        submit = page.locator("#submit-button")
        download = page.locator("#download-button")
        expect(submit).to_be_in_viewport(ratio=1)
        expect(download).to_be_disabled()
        submit.click()
        expect(page.locator("#preview-image")).to_be_in_viewport(ratio=1)
        expect(download).to_be_in_viewport(ratio=1)
        with page.expect_download() as downloaded:
            download.click()
        assert downloaded.value.suggested_filename == "qr-code.png"
        assert page.evaluate("window.scrollY") == scroll_before

        page.locator(".export-options > summary").click()
        page.locator("#filename").fill("Mon QR")
        expect(download).to_be_enabled()
        page.locator("#output-format").select_option("svg")
        expect(download).to_be_disabled()
        expect(page.locator("#status")).to_contain_text("Aperçu à actualiser")
        submit.click()
        expect(page.locator("#preview-image")).to_be_in_viewport(ratio=1)
        with page.expect_download() as downloaded:
            download.click()
        assert downloaded.value.suggested_filename == "Mon-QR.svg"


def test_advanced_options_keep_content_visible_and_state_when_resized(browser, app_url):
    with browser.new_page(viewport={"width": 1366, "height": 768}) as page:
        page.goto(app_url)
        advanced = page.locator(".advanced-options > summary")
        expect(page.locator("#text")).to_be_visible()
        expect(page.locator("#foreground-color-hex")).to_be_hidden()
        submit = page.locator("#submit-button")
        submit.click()
        expect(page.locator("#text")).to_be_focused()
        page.locator("#text").fill("Resize test")
        advanced.click()
        expect(page.locator("#text")).to_be_visible()
        expect(page.locator(".advanced-content > .option-section")).to_have_count(5)
        expect(page.locator(".advanced-content > .option-section[open]")).to_have_count(0)
        colors = page.locator(".option-section--colors > summary")
        colors.click()
        color = page.locator("#foreground-color-hex")
        color.fill("invalid")
        colors.click()
        advanced.click()
        submit.click()
        expect(color).to_be_focused()
        color.fill("#003366")

        page.set_viewport_size({"width": 390, "height": 844})
        expect(color).to_be_visible()
        expect(page.locator("#text")).to_have_value("Resize test")
        expect(color).to_have_value("#003366")
        expect(page.locator("#qr-form #submit-button")).to_be_visible()
        page.set_viewport_size({"width": 1366, "height": 768})
        expect(color).to_be_visible()
        expect(color).to_have_value("#003366")
        expect(page.locator(".result #submit-button")).to_be_visible()

        export_summary = page.locator(".export-options > summary")
        export_summary.focus()
        export_summary.press("Enter")
        page.locator("#filename").fill("Resize test")
        export_summary.focus()
        page.set_viewport_size({"width": 390, "height": 844})
        expect(export_summary).to_be_focused()
        expect(page.locator("#filename")).to_be_visible()
        expect(page.locator("#filename")).to_have_value("Resize test")


def test_saving_a_style_requires_non_default_settings(browser, app_url):
    with browser.new_page(viewport={"width": 1366, "height": 768}) as page:
        page.goto(app_url)
        save = page.locator("#saved-style-new")
        expect(save).to_be_hidden()
        page.locator(".advanced-options > summary").click()
        page.locator("#saved-style-picker > summary").click()
        expect(page.locator("#saved-style-list li")).to_have_count(0)
        manage = page.locator("#saved-style-manage")
        expect(manage).to_be_visible()
        expect(manage).to_be_disabled()
        expect(save).to_be_visible()
        expect(save).to_be_disabled()
        page.locator("#text").fill("Content alone")
        expect(save).to_be_disabled()

        page.locator(".option-section--colors > summary").click()
        color = page.locator("#foreground-color-hex")
        color.fill("#003366")
        expect(save).to_be_enabled()
        color.fill("000000")
        expect(save).to_be_disabled()

        page.locator(".option-section--logo > summary").click()
        logo = io.BytesIO()
        Image.new("RGB", (40, 40), "red").save(logo, "PNG")
        page.locator("#logo").set_input_files({"name": "mark.png", "mimeType": "image/png", "buffer": logo.getvalue()})
        expect(save).to_be_enabled()
        page.locator("#remove-logo").click()
        expect(save).to_be_disabled()

        page.locator(".export-options > summary").click()
        page.locator("#output-format").select_option("svg")
        expect(save).to_be_enabled()
        page.locator("#reset-options").click()
        expect(save).to_be_disabled()


def test_saved_styles_restore_options_and_optional_logo_after_reload(browser, app_url):
    with browser.new_page(locale="en-US", viewport={"width": 390, "height": 844}) as page:
        page.goto(app_url)
        page.locator("#qr-type").select_option("wifi")
        page.locator("#wifi-ssid").fill("Demo network")
        page.locator("#wifi-password").fill("example-password")
        page.locator(".advanced-options > summary").click()
        page.locator(".option-section--format > summary").click()
        page.locator(".export-options > summary").click()
        page.locator("#output-format").select_option("svg")
        page.locator(".option-section--colors > summary").click()
        page.locator("#foreground-color-hex").fill("#003366")
        page.locator("#error-correction").select_option("quartile")
        page.locator(".option-section--logo > summary").click()
        logo = io.BytesIO()
        Image.new("RGB", (40, 40), "red").save(logo, "PNG")
        page.locator("#logo").set_input_files({"name": "mark.png", "mimeType": "image/png", "buffer": logo.getvalue()})
        page.locator("#logo-size").fill("25")
        page.locator(".option-section--shapes > summary").click()
        page.locator('#module-style input[value="star"]').check()
        page.locator('#eye-center input[value="heart"]').check()

        def save_style(name, with_logo=False):
            page.locator("#saved-style-new").click()
            expect(page.get_by_role("dialog", name="Save current style")).to_be_visible()
            page.locator("#saved-style-name").fill(name)
            if with_logo:
                page.locator("#saved-style-logo").check()
            page.locator("#saved-style-save").click()
            expect(page.locator("#saved-style-dialog")).to_be_hidden()
            expect(page.locator("#saved-style-status")).to_have_text(f"Style “{name}” saved.")

        save_style("Plain blue")
        save_style("Branded", with_logo=True)
        page.reload()
        page.locator(".advanced-options > summary").click()
        page.locator("#text").fill("https://example.org/new-content")
        page.locator("#saved-style-picker > summary").click()
        page.get_by_role("button", name="Branded", exact=True).click()
        expect(page.locator("#saved-style-picker-status")).to_contain_text("applied")
        expect(page.locator("#qr-type")).to_have_value("text")
        expect(page.locator("#text")).to_have_value("https://example.org/new-content")
        expect(page.locator("#wifi-password")).to_have_value("")
        expect(page.locator("#output-format")).to_have_value("svg")
        expect(page.locator("#foreground-color")).to_have_value("#003366")
        expect(page.locator("#logo-size-output")).to_have_text("25%")
        expect(page.locator("#saved-logo-name")).to_have_text("mark.png")
        expect(page.locator('#module-style input[value="star"]')).to_be_checked()
        expect(page.locator('#eye-center input[value="heart"]')).to_be_checked()
        expect(page.locator("#error-correction")).to_have_value("high")

        with page.expect_response("**/api/qr-code") as generated:
            page.locator("#submit-button").click()
        assert generated.value.ok

        expect(page.locator("#preview")).to_be_visible()
        with page.expect_download() as branded_file:
            page.locator("#download-button").click()
        assert "<image " in branded_file.value.path().read_text(encoding="utf-8")

        page.locator("#saved-style-picker > summary").click()
        page.get_by_role("button", name="Plain blue", exact=True).click()
        expect(page.locator("#preview")).to_be_visible()
        expect(page.locator("#preview-outdated")).to_be_visible()
        expect(page.locator("#download-button")).to_be_disabled()
        expect(page.locator("#saved-logo-name")).to_be_hidden()
        expect(page.locator("#error-correction")).to_have_value("quartile")
        assert page.evaluate("document.documentElement.scrollWidth") == 390
        with page.expect_response("**/api/qr-code") as plain:
            page.locator("#submit-button").click()
        assert plain.value.ok
        expect(page.locator("#preview")).to_be_visible()
        with page.expect_download() as plain_file:
            page.locator("#download-button").click()
        assert "<image " not in plain_file.value.path().read_text(encoding="utf-8")


def test_saved_styles_rename_validate_and_delete(browser, app_url):
    with browser.new_page(locale="en-US") as page:
        page.goto(app_url)
        page.locator(".advanced-options > summary").click()
        page.locator(".option-section--format > summary").click()
        page.locator("#border-size").select_option("small")
        picker = page.locator("#saved-style-picker > summary")
        page.locator("#saved-style-new").click()
        page.locator("#saved-style-save").click()
        status = page.locator("#saved-style-status")
        dialog_status = page.locator("#saved-style-dialog-status")
        expect(dialog_status).to_have_text("Enter a name for the style.")
        page.locator("#saved-style-name").fill("Example")
        page.locator("#saved-style-name").press("Enter")
        expect(status).to_contain_text("saved")

        page.locator("#saved-style-new").click()
        page.locator("#saved-style-name").fill("example")
        page.locator("#saved-style-save").click()
        expect(dialog_status).to_have_text("A style already has this name.")
        page.locator("#saved-style-cancel").click()

        picker.press("Enter")
        expect(page.get_by_role("button", name="Example", exact=True)).to_be_visible()
        page.locator("#saved-style-manage").click()
        page.get_by_role("button", name="Rename Example").click()
        expect(page.get_by_role("dialog", name="Rename “Example”")).to_be_visible()
        page.locator("#saved-style-name").fill("Renamed")
        page.locator("#saved-style-save").click()
        picker_status = page.locator("#saved-style-picker-status")
        expect(picker_status).to_contain_text("Renamed")
        page.reload()
        page.locator(".advanced-options > summary").click()
        picker.click()
        expect(page.get_by_role("button", name="Renamed", exact=True)).to_be_visible()
        page.locator("#saved-style-manage").click()
        page.once("dialog", lambda dialog: dialog.accept())
        page.get_by_role("button", name="Delete Renamed").click()
        expect(picker_status).to_contain_text("deleted")
        page.reload()
        page.locator(".advanced-options > summary").click()
        picker.click()
        expect(page.locator("#saved-style-list li")).to_have_count(0)
        expect(page.locator("#saved-style-manage")).to_be_disabled()


def test_generation_still_works_when_style_storage_is_unavailable(browser, app_url):
    with browser.new_page(locale="en-US") as page:
        page.add_init_script("Object.defineProperty(window, 'indexedDB', { get() { throw new Error('Storage disabled'); } })")
        page.goto(app_url)
        page.locator(".advanced-options > summary").click()
        expect(page.locator("#saved-style-status")).to_contain_text("unavailable")
        page.locator("#text").fill("Generate without browser storage")
        page.locator("#submit-button").click()
        expect(page.locator("#preview")).to_be_visible()
