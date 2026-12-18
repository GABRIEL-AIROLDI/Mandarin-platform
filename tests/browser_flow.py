"""Executar com a aplicação local e um banco descartável."""

import os
import uuid

from playwright.sync_api import expect, sync_playwright

from tests.browser_dictionary import verify_dictionary
from tests.browser_network import hold_next
from tests.browser_personal import mock_microphone, verify_personal, verify_recording


def main():
    if os.getenv("MANDARIM_TEST_DB") != "1":
        raise RuntimeError("Use um banco descartável.")
    email = f"browser-{uuid.uuid4().hex}@example.org"
    password = "Meu caderno local " + uuid.uuid4().hex
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.getenv("CHROME_BINARY") or None,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--no-zygote",
                "--single-process",
            ],
        )
        page = browser.new_page(viewport={"width": 1120, "height": 800})
        mock_microphone(page)
        errors = []
        page.on("pageerror", lambda exc: errors.append(exc.name))
        page.goto("http://localhost:8080")
        page.get_by_role("button", name="Criar minha conta").click()
        page.get_by_label("E-mail").fill(email)
        page.get_by_label("Senha", exact=True).fill(password)
        page.get_by_role("button", name="Criar conta").click()
        verify_dictionary(page)
        page.set_viewport_size({"width": 1120, "height": 800})
        verify_personal(page, email, password)
        page.get_by_role("button", name="Abrir aula").click()
        verify_recording(page)
        page.get_by_role("button", name="mā", exact=True).click()
        expect(page.get_by_text("Tente novamente.", exact=False).first).to_be_visible()
        page.get_by_role("button", name="má", exact=True).click()
        expect(page.get_by_text("Lição concluída.", exact=False)).to_be_visible()
        page.get_by_role("button", name="Ver animação").click()
        expect(page.locator(".square svg path").first).to_be_attached()
        page.get_by_role("button", name="Minha trilha").click()
        page.locator("section").filter(has=page.get_by_role("heading", name="HSK 1", exact=True)).get_by_role("button", name="Seguir esta trilha").click()
        page.get_by_role("button", name="Abrir aula").click()
        page.get_by_label("Sua tentativa").fill("我叫安娜。")
        page.get_by_role("button", name="Pedir uma dica").click()
        expect(page.get_by_text("prática guiada", exact=True)).to_be_visible()
        page.get_by_role("button", name="Minha trilha").click()
        page.get_by_role("button", name="Começar teste").click()
        page.get_by_role("button", name="Ouvir").first.click()
        expect(page.get_by_text("Áudio indisponível.", exact=False)).to_be_visible()
        save_route = "**/blocks/1/draft"
        page.route(save_route, lambda route: route.abort(), times=1)
        page.get_by_role("radio", name="Seu nome").check()
        expect(page.get_by_role("radio", name="Seu nome")).to_be_checked()
        expect(page.get_by_role("status").filter(has_text="pendentes")).to_be_visible()
        release = hold_next(page, save_route)
        page.get_by_role("button", name="Tentar salvar novamente").click()
        page.wait_for_function("window.pendingResponse === true")
        expect(page.get_by_role("status").filter(has_text="Salvando respostas")).to_be_visible()
        expect(page.get_by_role("status").filter(has_text="Respostas salvas.")).to_have_count(0)
        release()
        expect(page.get_by_role("status").filter(has_text="Respostas salvas.")).to_be_visible()
        page.reload()
        page.get_by_role("button", name="Retomar").click()
        expect(page.get_by_role("radio", name="Seu nome")).to_be_checked()
        page.get_by_role("button", name="Salvar e voltar").click()
        page.get_by_role("button", name="Sair").click()
        page.get_by_label("E-mail").fill(email)
        page.get_by_label("Senha", exact=True).fill(password)
        page.get_by_label("Senha", exact=True).fill("credencial fictícia inválida")
        page.get_by_role("button", name="Entrar").click()
        expect(page.get_by_role("alert")).to_have_text("E-mail ou senha inválidos.")
        page.get_by_label("Senha", exact=True).fill(password)
        page.get_by_role("button", name="Entrar").click()
        expect(page.get_by_text("1 de 5 concluídas")).to_be_visible()
        page.get_by_role("button", name="Retomar").click()
        expect(page.get_by_role("radio", name="Seu nome")).to_be_checked()
        page.get_by_role("button", name="Vocabulário").click()
        page.get_by_label("Hanzi ou pinyin").fill("爸爸")
        expect(page.locator(".word h3").first).to_contain_text("爸爸")
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        from api.auth import cookie, digest
        from api.db import engine, run

        token = next(entry["value"] for entry in page.context.cookies() if entry["name"] == cookie)
        with engine.begin() as db:
            run(db, "UPDATE sessions SET idle=0 WHERE digest=:d", d=digest(token))
        page.get_by_role("button", name="Meu estudo").click()
        page.get_by_role("button", name="Retomar").click()
        expect(page.get_by_role("alert")).to_have_text("Sua sessão expirou. Entre para retomar.")
        assert not errors, errors
        browser.close()
        print(
            "Chromium: cadastro, estudo, traçado, tutor, áudio pendente, retomada, busca e largura móvel OK"
        )


if __name__ == "__main__":
    main()
