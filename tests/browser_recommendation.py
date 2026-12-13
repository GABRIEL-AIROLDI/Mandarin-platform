"""Teste do atalho de recomendação com uma tentativa fictícia concluída."""
import os

from playwright.sync_api import expect, sync_playwright


def main():
    attempt = {"id": "teste", "result": 4, "level": 3, "blocks": {"3": {"escuta": 3, "leitura": 4}}}
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROME_BINARY"))
        page = browser.new_page()
        page.route("**/api/auth/session", lambda r: r.fulfill(json={"signed_in": True}))
        page.route("**/api/me/dashboard", lambda r: r.fulfill(json={
            "level": 0, "done": [], "lessons": [{"id": "tons", "level": 0, "title": "Tons"}], "history": [attempt]
        }))
        page.route("**/api/placement/attempts/teste", lambda r: r.fulfill(json=attempt))
        page.goto("http://127.0.0.1:4174")
        page.get_by_role("button", name="Tentativa 1").click()
        page.get_by_role("button", name="Vocabulário HSK 4", exact=True).click(timeout=3500)
        expect(page.get_by_role("combobox")).to_have_value("4")
        browser.close()


if __name__ == "__main__":
    main()
