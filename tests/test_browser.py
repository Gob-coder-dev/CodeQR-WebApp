import io
import os
from threading import Thread
from urllib.parse import urlsplit

import pytest
from PIL import Image
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

from app import create_app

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


def test_downloaded_preview_matches_current_inputs(browser, app_url):
    with browser.new_page(locale="en-US", viewport={"width": 390, "height": 844}) as page:
        page.goto(app_url)
        expect(page.locator("#eye-style")).to_have_value("square")
        page.locator("#text").fill("First preview")
        page.locator("#submit-button").click()
        preview = page.locator("#preview")
        expect(preview).to_be_visible()

        page.locator("#text").fill("Current preview")
        expect(preview).to_be_hidden()
        expect(page.locator("#download-button")).to_be_disabled()
        expect(page.locator("#status")).to_contain_text("Generate a new preview")

        page.locator(".advanced-options > summary").click()
        page.locator("#output-format").select_option("svg")
        page.locator("#border-size").select_option("small")
        expect(page.locator("#readability-warnings")).to_contain_text("four modules")
        page.locator("#submit-button").click()
        expect(preview).to_be_visible()
        page.wait_for_function("document.querySelector('#preview-image').naturalWidth > 0")
        with page.expect_download() as downloaded:
            page.locator("#download-button").click()
        assert downloaded.value.suggested_filename == "qr-code.svg"

        page.locator("#filename").fill("Mon QR: visite.png")
        expect(preview).to_be_visible()
        with page.expect_download() as renamed:
            page.locator("#download-button").click()
        assert renamed.value.suggested_filename == "Mon-QR-visite.svg"

        page.evaluate("""() => {
          Object.defineProperty(navigator, 'clipboard', { value: {
            async write(items) {
              window.copiedImage = (await items[0].getType('image/png')).size;
            },
          } });
        }""")
        page.locator("#copy-button").click()
        page.wait_for_function("window.copiedImage > 0")


def test_in_flight_preview_is_discarded_on_edit(browser, app_url):
    with browser.new_page(locale="en-US") as page:
        page.goto(app_url)
        page.route("**/api/qr-code", lambda _route: None, times=1)
        page.locator("#text").fill("Pending preview")
        with page.expect_request("**/api/qr-code"):
            page.locator("#submit-button").click()
        expect(page.locator("#submit-button")).to_be_disabled()
        page.locator("#text").fill("New content")
        expect(page.locator("#submit-button")).to_be_enabled()
        page.locator("#submit-button").click()
        expect(page.locator("#preview")).to_be_visible()


def test_native_form_posts_without_adding_input_to_url(browser, app_url):
    with browser.new_page(java_script_enabled=False, accept_downloads=True) as page:
        page.goto(app_url)
        page.locator("#text").fill("private-example-value")
        page.locator("#filename-native").fill("Native export")
        with page.expect_request("**/api/qr-code") as submitted, page.expect_download() as downloaded:
            page.locator("#submit-button").click()
        request = submitted.value
        assert request.method == "POST"
        assert not urlsplit(request.url).query
        assert downloaded.value.suggested_filename == "Native-export.png"


@pytest.mark.parametrize("width", [320, 390, 901, 1440, 1920])
def test_workspace_uses_desktop_columns_and_mobile_stack(browser, app_url, width):
    with browser.new_page(locale="fr-FR", viewport={"width": width, "height": 800}) as page:
        page.goto(app_url)
        if width > 900:
            page.locator("#appearance-tab").click()
        else:
            page.locator(".advanced-options > summary").click()
        form, result = [page.locator(selector).bounding_box() for selector in ("#qr-form", ".result")]
        if width > 900:
            assert result["x"] >= form["x"] + form["width"]
            expect(page.locator(".preview-empty")).to_be_visible()
        else:
            assert result["y"] >= form["y"] + form["height"]
            expect(page.locator(".hero-card")).to_be_visible()
            expect(page.locator(".preview-empty")).to_be_hidden()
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
        page.locator("#appearance-tab").click()
        page.locator(".technical-options > summary").click()
        page.locator("#border-size").select_option("small")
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


def test_editor_tabs_reveal_invalid_fields_and_keep_values_when_resized(browser, app_url):
    with browser.new_page(viewport={"width": 1366, "height": 768}) as page:
        page.goto(app_url)
        content = page.locator("#content-tab")
        appearance = page.locator("#appearance-tab")
        content.press("ArrowRight")
        expect(appearance).to_be_focused()
        expect(appearance).to_have_attribute("aria-selected", "true")
        expect(page.locator("#text")).to_be_hidden()

        submit = page.locator("#submit-button")
        submit.click()
        expect(content).to_have_attribute("aria-selected", "true")
        expect(page.locator("#text")).to_be_focused()
        page.locator("#text").fill("Resize test")
        appearance.click()
        page.locator("#foreground-color-hex").fill("#003366")

        page.set_viewport_size({"width": 390, "height": 844})
        expect(appearance).to_be_hidden()
        expect(page.locator("#text")).to_have_value("Resize test")
        expect(page.locator("#foreground-color-hex")).to_have_value("#003366")
        expect(page.locator("#qr-form #submit-button")).to_be_visible()
        page.set_viewport_size({"width": 1366, "height": 768})
        expect(appearance).to_have_attribute("aria-selected", "true")
        expect(page.locator("#foreground-color-hex")).to_have_value("#003366")
        expect(page.locator(".result #submit-button")).to_be_visible()


def test_saved_styles_restore_options_and_optional_logo_after_reload(browser, app_url):
    with browser.new_page(locale="en-US", viewport={"width": 390, "height": 844}) as page:
        page.goto(app_url)
        page.locator("#qr-type").select_option("wifi")
        page.locator("#wifi-ssid").fill("Demo network")
        page.locator("#wifi-password").fill("example-password")
        page.locator(".advanced-options > summary").click()
        page.locator("#output-format").select_option("svg")
        page.locator("#foreground-color-hex").fill("#003366")
        page.locator("#error-correction").select_option("quartile")
        logo = io.BytesIO()
        Image.new("RGB", (40, 40), "red").save(logo, "PNG")
        page.locator("#logo").set_input_files({"name": "mark.png", "mimeType": "image/png", "buffer": logo.getvalue()})
        page.locator("#logo-size").fill("25")

        def save_style(name, with_logo=False):
            page.locator("#saved-style-new").click()
            page.locator("#saved-style-name").fill(name)
            if with_logo:
                page.locator("#saved-style-logo").check()
            page.locator("#saved-style-save").click()
            expect(page.locator("#saved-style-status")).to_have_text(f"Style “{name}” saved.")

        save_style("Plain blue")
        save_style("Branded", with_logo=True)
        page.reload()
        page.locator(".advanced-options > summary").click()
        page.locator("#text").fill("https://example.org/new-content")
        page.locator("#saved-style-select").select_option(label="Branded")
        page.locator("#saved-style-apply").click()
        expect(page.locator("#saved-style-status")).to_contain_text("applied")
        expect(page.locator("#qr-type")).to_have_value("text")
        expect(page.locator("#text")).to_have_value("https://example.org/new-content")
        expect(page.locator("#wifi-password")).to_have_value("")
        expect(page.locator("#output-format")).to_have_value("svg")
        expect(page.locator("#foreground-color")).to_have_value("#003366")
        expect(page.locator("#logo-size-output")).to_have_text("25%")
        expect(page.locator("#saved-logo-name")).to_have_text("mark.png")
        expect(page.locator("#error-correction")).to_have_value("high")

        with page.expect_response("**/api/qr-code") as generated:
            page.locator("#submit-button").click()
        assert generated.value.ok

        def preview_svg():
            expect(page.locator("#preview")).to_be_visible()
            return page.locator("#preview-image").evaluate("async (image) => (await fetch(image.src)).text()")

        assert "<image " in preview_svg()

        page.locator("#saved-style-select").select_option(label="Plain blue")
        expect(page.locator("#preview")).to_be_visible()
        page.locator("#saved-style-apply").click()
        expect(page.locator("#preview")).to_be_hidden()
        expect(page.locator("#saved-logo-name")).to_be_hidden()
        expect(page.locator("#error-correction")).to_have_value("quartile")
        assert page.evaluate("document.documentElement.scrollWidth") == 390
        with page.expect_response("**/api/qr-code") as plain:
            page.locator("#submit-button").click()
        assert plain.value.ok
        assert "<image " not in preview_svg()


def test_saved_styles_rename_validate_and_delete(browser, app_url):
    with browser.new_page(locale="en-US") as page:
        page.goto(app_url)
        page.locator("#appearance-tab").click()
        page.locator("#saved-style-new").click()
        page.locator("#saved-style-save").click()
        status = page.locator("#saved-style-status")
        expect(status).to_have_text("Enter a name for the style.")
        page.locator("#saved-style-name").fill("Example")
        page.locator("#saved-style-name").press("Enter")
        expect(status).to_contain_text("saved")

        page.locator("#saved-style-new").click()
        page.locator("#saved-style-name").fill("example")
        page.locator("#saved-style-save").click()
        expect(status).to_have_text("A style already has this name.")
        page.locator("#saved-style-cancel").click()

        page.locator("#saved-style-rename").click()
        page.locator("#saved-style-name").fill("Renamed")
        page.locator("#saved-style-save").click()
        expect(status).to_contain_text("Renamed")
        page.reload()
        page.locator("#appearance-tab").click()
        page.locator("#saved-style-select").select_option(label="Renamed")
        page.once("dialog", lambda dialog: dialog.accept())
        page.locator("#saved-style-delete").click()
        expect(status).to_contain_text("deleted")
        page.reload()
        page.locator("#appearance-tab").click()
        expect(page.locator("#saved-style-picker")).to_be_hidden()


def test_generation_still_works_when_style_storage_is_unavailable(browser, app_url):
    with browser.new_page(locale="en-US") as page:
        page.add_init_script("Object.defineProperty(window, 'indexedDB', { get() { throw new Error('Storage disabled'); } })")
        page.goto(app_url)
        page.locator("#appearance-tab").click()
        expect(page.locator("#saved-style-status")).to_contain_text("unavailable")
        page.locator("#content-tab").click()
        page.locator("#text").fill("Generate without browser storage")
        page.locator("#submit-button").click()
        expect(page.locator("#preview")).to_be_visible()
