"""Percurso com MP3 reais e aprovação técnica simulada exclusivamente em pasta temporária."""

import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright

from api.content import items
from api.media import scripts
from tests.browser_recommendation import verify_recommendation


def main(width, voice="padrao"):
    if os.getenv("MANDARIM_TEST_DB") != "1":
        raise RuntimeError("Use um banco descartável.")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        manifest = {}
        for key, text in scripts().items():
            path = root / (key + ".mp3")
            shutil.copyfile(Path("audio") / path.name, path)
            manifest[key] = {
                "text": text,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        (root / "reviewed.json").write_text(json.dumps(manifest))
        runner = "import sys,uvicorn;from pathlib import Path;import api.media;api.media.ROOT=Path(sys.argv[1]);uvicorn.run('api.main:app',host='127.0.0.1',port=8080,access_log=False)"
        with socket.socket() as probe:
            probe.settimeout(0.3)
            if probe.connect_ex(("127.0.0.1", 8080)) == 0:
                raise RuntimeError("A porta 8080 deve estar livre.")
        proc = subprocess.Popen([sys.executable, "-c", runner, temp])
        try:
            deadline = time.monotonic() + 60
            with httpx.Client(trust_env=False, timeout=2) as http:
                while time.monotonic() < deadline:
                    if proc.poll() is not None:
                        raise RuntimeError("A API de nivelamento encerrou durante a inicialização.")
                    try:
                        if http.get("http://127.0.0.1:8080/").is_success:
                            break
                    except httpx.TransportError:
                        pass
                    time.sleep(0.2)
                else:
                    raise RuntimeError("A API de nivelamento não respondeu em 60 segundos.")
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
                page = browser.new_page(viewport={"width": width, "height": 844})
                page.goto("http://localhost:8080")
                page.get_by_role("button", name="Criar minha conta").click()
                email = uuid.uuid4().hex + "@example.org"
                password = "Aula de mandarim " + uuid.uuid4().hex
                page.get_by_label("E-mail").fill(email)
                page.get_by_label("Senha", exact=True).fill(password)
                page.get_by_role("button", name="Criar conta").click()
                page.get_by_role("button", name="Um encontro na escola").click()
                expect(page.locator(".line strong")).to_have_text(["我们下午三点见。", "请在学校门口等我。"])
                expect(page.locator(".line > span")).to_have_text(
                    ["Wǒmen xiàwǔ sān diǎn jiàn.", "Qǐng zài xuéxiào ménkǒu děng wǒ."]
                )
                expect(page.locator(".sound")).to_have_count(2)
                for sound in page.locator(".sound").all():
                    sound.get_by_role("button", name="Ouvir").click()
                    expect(sound.locator("audio")).to_have_js_property("ended", True)
                page.get_by_role("button", name="Às três da manhã", exact=False).click()
                expect(page.get_by_text("Tente novamente.", exact=False).first).to_be_visible()
                page.get_by_role("button", name="Às três da tarde", exact=False).click()
                expect(page.get_by_text("Lição concluída.", exact=False)).to_be_visible()
                page.get_by_role("button", name="Sair").click()
                page.get_by_label("E-mail").fill(email)
                page.get_by_label("Senha", exact=True).fill(password)
                page.get_by_role("button", name="Entrar").click()
                expect(page.get_by_role("button", name="Um encontro na escola")).to_contain_text("Concluída")
                page.get_by_role("button", name="Configurações").click()
                if voice == "sichuan":
                    page.get_by_label("Variedade").select_option("Mandarim de Sichuan")
                page.get_by_label("Voz", exact=True).select_option(voice)
                page.get_by_role("button", name="Salvar preferência").click()
                expect(page.get_by_text("Preferência salva.")).to_be_visible()
                page.reload()
                expect(page.get_by_text("Meu caderno / Fundamentos")).to_be_visible()
                page.get_by_role("button", name="Configurações").click()
                expect(page.get_by_label("Voz", exact=True)).to_have_value(voice)
                page.get_by_role("button", name="Meu estudo").click()
                page.get_by_role("button", name="Começar teste").click()
                for level in range(1, 4):
                    expect(page.get_by_text(f"Nivelamento / Bloco {level}")).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    expect(page.get_by_role("button", name="Salvar e voltar")).to_be_enabled()
                    page.keyboard.press("Tab")
                    expect(page.locator(":focus-visible")).to_have_count(1)
                    for i, q in enumerate(items(level)):
                        block = page.locator("fieldset").nth(i)
                        if q["listening"]:
                            expected_url = f"/api/audio/{q['id']}"
                            expect(block.locator("audio")).to_have_attribute("src", expected_url)
                            with page.expect_request("**/api/audio/**") as played:
                                block.get_by_role("button", name="Ouvir").click()
                            assert played.value.url == f"http://localhost:8080{expected_url}?voice=padrao"
                            expect(block.locator("audio")).to_have_js_property("ended", True, timeout=15000)
                        block.get_by_role("radio").nth(q["answer"]).check()
                    page.get_by_role("button", name="Concluir bloco").click()
                verify_recommendation(page)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                for block in (1, 2, 3):
                    expect(page.get_by_text(f"HSK {block} · Escuta 4/4 · Leitura 4/4")).to_be_visible()
                page.get_by_role("button", name="Ver vocabulário HSK 4", exact=True).click()
                expect(page.get_by_label("Nível")).to_have_value("4")
                expect(page.locator(".word").filter(has_text="HSK 4 ·")).to_have_count(30)
                page.reload()
                expect(page.get_by_text("Meu caderno / Fundamentos")).to_be_visible()
                history = page.get_by_role("button", name="Tentativa 1")
                expect(history).to_contain_text("HSK 4 recomendado")
                history.click()
                verify_recommendation(page)
                page.get_by_role("button", name="Abrir aula disponível").click()
                expect(page.get_by_role("heading", name="Como você se chama?")).to_be_visible()
                page.get_by_role("button", name="Minha trilha").click()
                expect(page.get_by_text("Meu caderno / Fundamentos")).to_be_visible()
                page.get_by_role("button", name="Tentativa 1").click()
                page.get_by_role("button", name="Aplicar recomendação").click()
                expect(page.get_by_text("Meu caderno / HSK 4")).to_be_visible()
                page.reload()
                expect(page.get_by_text("Meu caderno / HSK 4")).to_be_visible()
                page.get_by_role("button", name="Sair").click()
                expect(page.get_by_role("button", name="Entrar")).to_be_enabled()
                page.context.close()
                # Sem cookies ou armazenamento da sessão que salvou o resultado.
                page = browser.new_page(viewport={"width": width, "height": 844})
                page.goto("http://localhost:8080")
                page.get_by_label("E-mail").fill(email)
                page.get_by_label("Senha", exact=True).fill(password)
                page.get_by_role("button", name="Entrar").click()
                expect(page.get_by_text("Meu caderno / HSK 4")).to_be_visible()
                expect(page.get_by_role("button", name="Um encontro na escola")).to_contain_text("Concluída")
                page.get_by_role("button", name="Configurações").click()
                expect(page.get_by_label("Voz", exact=True)).to_have_value(voice)
                page.get_by_role("button", name="Meu estudo").click()
                history = page.get_by_role("button", name="Tentativa 1")
                expect(history).to_contain_text("HSK 4 recomendado")
                history.click()
                verify_recommendation(page)
                for block in (1, 2, 3):
                    expect(page.get_by_text(f"HSK {block} · Escuta 4/4 · Leitura 4/4")).to_be_visible()
                browser.close()
                print(
                    f"Chrome {width} px, preferência {voice}: 12 MP3 fixos, 24 respostas, três placares e aplicação de HSK 4 recomendado OK (manifesto simulado)."
                )
        finally:
            proc.terminate()
            proc.wait(timeout=10)


if __name__ == "__main__":
    for width in (1120, 390):
        for voice in ("padrao", "sichuan"):
            main(width, voice)
