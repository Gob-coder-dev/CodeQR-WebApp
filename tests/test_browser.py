import os
from threading import Thread
from urllib.parse import urlsplit

import pytest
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

        page.locator("summary").click()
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
        page.locator("summary").click()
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
