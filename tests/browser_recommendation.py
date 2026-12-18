"""Feedback e atalhos de recomendação com sessões e placares simulados."""
import os

from playwright.sync_api import expect, sync_playwright

from tests.browser_network import preview_origin


def respond_with(data):
    return lambda route: route.fulfill(json=data)


def verify_recommendation(page):
    expect(page.get_by_role("heading", name="HSK 4 recomendado", exact=True)).to_be_visible()
    main = page.get_by_role("main")
    expect(main).to_contain_text("Você concluiu os blocos HSK 1 a 3")
    expect(main).to_contain_text("recomendamos começar o estudo do HSK 4")
    expect(main).to_contain_text("vocabulário e revisão")
    expect(main).to_contain_text("aulas de HSK 4 estão em preparação")
    expect(page.get_by_role("button", name="Aplicar recomendação")).to_be_enabled()
    expect(page.get_by_role("button", name="Ver vocabulário HSK 4", exact=True)).to_be_enabled()
    expect(page.get_by_role("button", name="Abrir aula disponível")).to_be_enabled()


def main():
    cases = (
        (2, 2, "Revisar escuta e leitura"),
        (2, 3, "Revisar escuta"),
        (3, 2, "Revisar leitura"),
        (3, 3, None),
    )
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROME_BINARY"))
        page = browser.new_page()
        page.route("**/api/auth/session", respond_with({"signed_in": True, "csrf": "a" * 64}))
        for listening, reading, review in cases:
            passing = {"escuta": 3, "leitura": 4}
            scores = {"escuta": listening, "leitura": reading}
            attempt = {
                "id": "teste", "questions": [], "draft": {},
                "result": 3 if review else 4,
                "level": 3,
                "blocks": {"1": passing, "2": passing, "3": scores},
            }
            panel = {
                "email": "ficticio@example.org", "voice": "padrao", "level": 0,
                "done": [], "history": [attempt],
                "lessons": [{"id": "tons", "level": 0, "title": "Tons", "goal": "Treinar"}],
            }
            page.route("**/api/me/dashboard", respond_with(panel))
            page.route("**/api/placement/attempts/teste", respond_with(attempt))
            page.goto(preview_origin())
            page.get_by_role("button", name="Tentativa 1").click()
            if review:
                label = f"HSK 3 · Escuta {listening}/4 · Leitura {reading}/4 · {review}"
                expect(page.get_by_text(label, exact=True)).to_be_visible()
            else:
                verify_recommendation(page)
                page.get_by_role("button", name="Ver vocabulário HSK 4", exact=True).click(timeout=3500)
                expect(page.get_by_role("combobox")).to_have_value("4")
            page.unroute("**/api/me/dashboard")
            page.unroute("**/api/placement/attempts/teste")
        browser.close()
        print("Chrome: empate, escuta menor, leitura menor e limite 3/4 nas duas competências OK (simulação).")


if __name__ == "__main__":
    main()
