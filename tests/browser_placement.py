"""Percurso com MP3 reais e aprovação técnica simulada exclusivamente em pasta temporária."""

import hashlib
import json
import os
import shutil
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


def main(width):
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
        proc = subprocess.Popen([sys.executable, "-c", runner, temp])
        try:
            with httpx.Client(trust_env=False) as http:
                for _ in range(60):
                    if proc.poll() is not None:
                        raise RuntimeError("A porta 8080 deve estar livre.")
                    try:
                        if http.get("http://localhost:8080/").is_success:
                            break
                    except httpx.ConnectError:
                        time.sleep(0.1)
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
                            block.get_by_role("button", name="Ouvir").click()
                        block.get_by_role("radio").nth(q["answer"]).check()
                    page.get_by_role("button", name="Concluir bloco").click()
                expect(
                    page.get_by_role("heading", name="HSK 4 provisório")
                ).to_be_visible()
                page.get_by_role("button", name="Aplicar recomendação").click()
                expect(page.get_by_text("Meu caderno / HSK 4")).to_be_visible()
                browser.close()
                print(
                    "Chromium: 12 MP3 reais, 24 respostas, três placares e aplicação de HSK 4 provisório OK (manifesto simulado)."
                )
        finally:
            proc.terminate()
            proc.wait(timeout=10)


if __name__ == "__main__":
    for width in (1120, 390):
        main(width)
