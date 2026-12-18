"""Exercícios da interface com conta fictícia, áudio local e microfone de teste."""
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect


def sign_in_again(page, email, password):
    page.get_by_role("button", name="Sair").click()
    page.get_by_label("E-mail").fill(email)
    page.get_by_label("Senha", exact=True).fill(password)
    page.get_by_role("button", name="Entrar").click()
    expect(page.get_by_role("heading", name="Trilha de estudo")).to_be_visible()


def verify_personal(page, email, password):
    name = 'Minha "viagem" · lǜ <b>绿</b>'
    page.get_by_role("button", name="Minhas listas").click()
    page.get_by_label("Nome da nova lista").fill("Viagem")
    page.get_by_role("button", name="Criar lista").click()
    page.get_by_label("Buscar palavras para incluir").fill("爸爸")
    page.get_by_role("button", name="Incluir 爸爸", exact=True).first.click()
    remove = page.get_by_role("button", name="Remover 爸爸", exact=True)
    expect(remove).to_have_count(1)
    page.get_by_label("Nome da lista", exact=True).fill(name)
    page.get_by_role("button", name="Renomear").click()
    expect(page.get_by_role("heading", name=name, exact=True)).to_be_visible()
    sign_in_again(page, email, password)
    page.get_by_role("button", name="Minhas listas").click()
    page.get_by_role("button", name=name, exact=True).click()
    expect(remove).to_have_count(1)
    remove.click()
    expect(remove).to_have_count(0)
    page.reload()
    page.get_by_role("button", name="Minhas listas").click()
    page.get_by_role("button", name=name, exact=True).click()
    expect(page.get_by_role("heading", name=name, exact=True)).to_be_visible()
    expect(remove).to_have_count(0)

    # Uma mesma gravação local substitui os três timbres. As URLs identificam as vozes.
    sample = Path("audio/nome-0.mp3").read_bytes()
    pattern = "**/api/audio/nome-0*"
    page.route(pattern, lambda r: r.fulfill(content_type="audio/mpeg", body=sample))
    for width in (1120, 390):
        page.set_viewport_size({"width": width, "height": 844})
        verify_voices(page, email, password)
    page.unroute(pattern)
    page.route("**/api/audio/nome-0", lambda r: r.fulfill(content_type="audio/mpeg", body=sample))
    page.get_by_role("button", name="Ouvir").click()
    expect(page.get_by_text("Alternativa indisponível.", exact=False)).to_be_visible()
    expect(page.locator("audio")).to_have_js_property("ended", True, timeout=10000)
    page.reload()
    page.get_by_role("button", name="Configurações").click()
    expect(page.get_by_label("Voz", exact=True)).to_have_value("sichuan")
    page.get_by_role("button", name="Restaurar padrão").click()
    expect(page.get_by_label("Voz", exact=True)).to_have_value("padrao")
    page.reload()
    page.get_by_role("button", name="Configurações").click()
    expect(page.get_by_label("Voz", exact=True)).to_have_value("padrao")
    page.unroute("**/api/audio/nome-0")
    page.get_by_role("button", name="Meu estudo").click()
    page.set_viewport_size({"width": 1120, "height": 800})
    print("Listas reabertas, amostras simuladas em 1120/390 px, falha de gravação, retorno e restauração OK.")


def verify_voices(page, email, password):
    settings = page.get_by_role("button", name="Configurações")
    region = page.get_by_label("Variedade")
    voice = page.get_by_label("Voz", exact=True)
    save = page.get_by_role("button", name="Salvar preferência")
    settings.click()
    voice_url = "http://localhost:8080/api/me/voice"
    confirmed = page.request.get(voice_url).json()["voice"]
    expect(voice).to_have_value(confirmed)
    writes = []

    def observe_voice(request):
        if request.url == voice_url and request.method == "PUT":
            writes.append(request.method)

    page.on("request", observe_voice)
    region.select_option("Mandarim padrão")
    previous = None
    for choice in ("padrao", "alternativa", "sichuan"):
        if choice == "sichuan":
            region.select_option("Mandarim de Sichuan")
        voice.select_option(choice)
        if previous:
            page.wait_for_function("audio => audio.paused && !audio.ended", arg=previous, timeout=2000)
            previous.dispose()
        expect(page.get_by_text("你叫什么名字？", exact=True)).to_be_visible()
        with page.expect_request("**/api/audio/nome-0*") as request:
            page.get_by_role("button", name="Ouvir").click()
        url = urlsplit(request.value.url)
        assert url.path == "/api/audio/nome-0" and parse_qs(url.query)["voice"] == [choice]
        player = page.locator("audio")
        expect(player).to_have_js_property("paused", False)
        previous = player.element_handle()
        page.wait_for_function("audio => audio.currentTime > 0", arg=previous, timeout=5000)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.request.get(voice_url).json()["voice"] == confirmed
    expect(player).to_have_js_property("ended", True, timeout=10000)
    previous.dispose()
    page.remove_listener("request", observe_voice)
    assert not writes
    assert page.request.get(voice_url).json()["voice"] == confirmed
    if page.viewport_size["width"] == 1120:
        page.route("**/api/me/voice", lambda route: route.abort(), times=1)
        save.click()
        expect(page.get_by_role("status").filter(has_text="conectar")).to_be_visible()
        expect(page.get_by_text("Preferência salva.")).to_have_count(0)
        page.reload()
        settings.click()
        expect(voice).to_have_value("padrao")
        region.select_option("Mandarim de Sichuan")
    save.click()
    expect(page.get_by_text("Preferência salva.")).to_be_visible()
    sign_in_again(page, email, password)
    settings.click()
    expect(voice).to_have_value("sichuan")


def mock_microphone(page):
    page.add_init_script("""(() => {
      window.captureCount = 0;
      navigator.mediaDevices.getUserMedia = async () => {
        window.captureCount++;
        if (window.captureCount === 1) throw new DOMException('denied','NotAllowedError');
        const audio = new AudioContext();
        const tone = audio.createOscillator();
        const output = audio.createMediaStreamDestination();
        tone.connect(output); tone.start(); await audio.resume();
        window.capturedStream = output.stream;
        return output.stream;
      };
    })()""")


def verify_recording(page):
    requests = []

    def observe(request):
        if request.url.startswith(("http:", "https:")):
            requests.append(request.method)

    expect(page.locator(".square svg path").first).to_be_attached()
    assert page.evaluate("window.captureCount") == 0
    page.on("request", observe)
    try:
        page.get_by_role("button", name="Gravar minha voz").click()
        expect(page.get_by_text("Microfone indisponível.", exact=False)).to_be_visible()
        expect(page.get_by_role("button", name="má", exact=True)).to_be_enabled()
        page.get_by_role("button", name="Gravar minha voz").click()
        page.get_by_role("button", name="Parar gravação").wait_for()
        page.wait_for_timeout(700)
        page.get_by_role("button", name="Parar gravação").click()
        player = page.get_by_label("Minha gravação")
        expect(player).to_be_visible()
        assert page.evaluate("window.captureCount === 2 && !window.capturedStream.active")
        assert player.get_attribute("src").startswith("blob:")
        player.evaluate("audio => audio.play()")
        expect(player).to_have_js_property("ended", True)
        page.get_by_role("button", name="Descartar gravação").click()
        expect(player).to_have_count(0)
        assert not requests
    finally:
        page.remove_listener("request", observe)
