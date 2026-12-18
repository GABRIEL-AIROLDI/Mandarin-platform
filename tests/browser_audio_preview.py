"""Confere o primeiro play de cada arquivo da prévia local em Chromium."""
import os

from playwright.sync_api import sync_playwright

from api.media import scripts
from tests.browser_network import preview_origin


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROME_BINARY") or None)
        page = browser.new_page()
        page.goto(preview_origin())
        for key in scripts():
            page.set_content('<button>Ouvir</button><audio preload="none"></audio>')
            page.evaluate("""key => {
                const audio = document.querySelector('audio');
                audio.src = '/api/audio/' + key;
                audio.onended = () => document.body.dataset.ended = 'yes';
                document.querySelector('button').onclick = () => audio.play();
            }""", key)
            page.get_by_role("button", name="Ouvir").click()
            page.wait_for_selector("body[data-ended=yes]", timeout=15000)
            print(key, "OK", flush=True)
        browser.close()


if __name__ == "__main__":
    main()
