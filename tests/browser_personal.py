"""Exercícios da interface com conta fictícia e áudio local de teste."""
from pathlib import Path

from playwright.sync_api import expect


def verify_personal(page):
    page.get_by_role("button", name="Minhas listas").click()
    page.get_by_label("Nome da nova lista").fill("Viagem")
    page.get_by_role("button", name="Criar lista").click()
    page.get_by_label("Buscar palavras para incluir").fill("爸爸")
    page.get_by_role("button", name="Incluir 爸爸", exact=True).first.click()
    expect(page.get_by_role("button", name="Remover 爸爸", exact=True)).to_have_count(1)
    page.get_by_label("Nome da lista", exact=True).fill("Minha viagem")
    page.get_by_role("button", name="Renomear").click()
    expect(page.get_by_role("heading", name="Minha viagem")).to_be_visible()
    page.get_by_role("button", name="Remover 爸爸", exact=True).click()
    expect(page.get_by_role("button", name="Remover 爸爸", exact=True)).to_have_count(0)
    page.get_by_role("button", name="Configurações").click()
    sample = Path("audio/nome-0.mp3").read_bytes()
    page.route("**/api/audio/nome-0*", lambda r: r.fulfill(content_type="audio/mpeg", body=sample))
    for voice in ("padrao", "alternativa", "sichuan"):
        if voice == "sichuan":
            page.get_by_label("Variedade").select_option("Mandarim de Sichuan")
        page.get_by_label("Voz", exact=True).select_option(voice)
        page.get_by_role("button", name="Ouvir").click()
        expect(page.locator("audio")).to_have_js_property("paused", False)
    page.get_by_role("button", name="Salvar preferência").click()
    expect(page.get_by_text("Preferência salva.")).to_be_visible()
    page.reload()
    page.get_by_role("button", name="Configurações").click()
    expect(page.get_by_label("Voz", exact=True)).to_have_value("sichuan")
    page.unroute("**/api/audio/nome-0*")
    page.route("**/api/audio/nome-0", lambda r: r.fulfill(content_type="audio/mpeg", body=sample))
    page.get_by_role("button", name="Ouvir").click()
    expect(page.get_by_text("Alternativa indisponível.", exact=False)).to_be_visible()
    page.get_by_role("button", name="Restaurar padrão").click()
    expect(page.get_by_label("Voz", exact=True)).to_have_value("padrao")
    page.unroute("**/api/audio/nome-0")
    page.get_by_role("button", name="Meu estudo").click()


def verify_recording(page):
    # Synthetic microphone in this browser context only.
    page.evaluate("""() => {
      window.captureCount = 0;
      navigator.mediaDevices.getUserMedia = async () => {
        window.captureCount++;
        if (window.captureCount === 1) throw new DOMException('denied','NotAllowedError');
        const audio = new AudioContext();
        const tone = audio.createOscillator();
        const output = audio.createMediaStreamDestination();
        tone.connect(output); tone.start(); await audio.resume();
        return output.stream;
      };
    }""")
    writes = []

    def observe(request):
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            writes.append(request.method)

    page.on("request", observe)
    try:
        page.get_by_role("button", name="Gravar minha voz").click()
        expect(page.get_by_text("Microfone indisponível.", exact=False)).to_be_visible()
        page.get_by_role("button", name="Gravar minha voz").click()
        page.get_by_role("button", name="Parar gravação").wait_for()
        page.wait_for_timeout(700)
        page.get_by_role("button", name="Parar gravação").click()
        player = page.get_by_label("Minha gravação")
        expect(player).to_be_visible()
        assert player.get_attribute("src").startswith("blob:")
        player.evaluate("audio => audio.play()")
        expect(player).to_have_js_property("ended", True)
        page.get_by_role("button", name="Descartar gravação").click()
        expect(player).to_have_count(0)
        assert not writes
    finally:
        page.remove_listener("request", observe)
