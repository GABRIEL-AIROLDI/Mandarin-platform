"""Chrome e API local de teste. Só a falha indicada em cada caso é simulada."""

import os
from collections import Counter
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

from api.auth import cookie, digest, origin
from api.db import engine, run
from tests.test_platform import signup

pytestmark = pytest.mark.skipif(
    os.getenv("MANDARIM_TEST_DB") != "1" or origin != "http://localhost:8080",
    reason="Requer a API local com PostgreSQL descartável",
)

SESSION = "/api/auth/session"
PANEL = "/api/me/dashboard"
LOGIN = "/api/auth/login"


@pytest.fixture(scope="module")
def chrome():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROME_BINARY"))
        yield browser
        browser.close()


@pytest.fixture
def page(chrome):
    page = chrome.new_page(viewport={"width": 1120, "height": 844})
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda error: errors.append(error.name))
    yield page
    page.context.close()
    assert not errors, "Erro não tratado no navegador"


@pytest.fixture
def account():
    client, credentials = signup()
    assert client.post("/api/auth/logout").is_success
    return credentials


def counts(page):
    requests = Counter()

    def count(request):
        requests[request.method, urlsplit(request.url).path] += 1

    page.on("request", count)
    return requests


def login(page, account):
    page.get_by_label("E-mail").fill(account["email"])
    page.get_by_label("Senha", exact=True).fill(account["password"])
    page.get_by_role("button", name="Entrar").click()


def dashboard(page):
    expect(page.get_by_role("heading", name="Trilha de estudo")).to_be_visible()


@pytest.mark.parametrize(
    "failure",
    [
        "rede",
        "html",
        "json-malformado",
        "signed-in-texto",
        "signed-in-ausente",
        "csrf-ausente",
        "csrf-vazio",
        "csrf-tipo-invalido",
        "csrf-caractere-invalido",
    ],
)
def test_recuperar_sessao(page, account, failure):
    requests = counts(page)
    invalid_sessions = {
        "signed-in-texto": {"signed_in": "false", "csrf": "a" * 64},
        "signed-in-ausente": {"csrf": "a" * 64},
        "csrf-ausente": {"signed_in": True},
        "csrf-vazio": {"signed_in": False, "csrf": "  "},
        "csrf-caractere-invalido": {"signed_in": False, "csrf": "x\ny"},
        "csrf-tipo-invalido": {"signed_in": True, "csrf": {}},
    }

    def fail_session(route):
        if failure == "rede":
            route.abort()
        elif failure == "html":
            route.fulfill(content_type="text/html", body="<p>Indisponível</p>")
        elif failure == "json-malformado":
            route.fulfill(content_type="application/json", body="{")
        else:
            route.fulfill(json=invalid_sessions[failure])

    page.route("**" + SESSION, fail_session, times=1)
    page.goto(origin)
    retry = page.get_by_role("button", name="Tentar conectar novamente")
    expect(retry).to_be_enabled(timeout=2500)
    assert requests["GET", PANEL] == requests["POST", LOGIN] == 0
    retry.click()
    expect(page.get_by_role("button", name="Entrar")).to_be_enabled()
    login(page, account)
    dashboard(page)
    assert requests["GET", SESSION] == 2
    assert requests["POST", LOGIN] == requests["GET", PANEL] == 1
    page.reload()
    dashboard(page)
    assert requests["GET", PANEL] == 2 and requests["POST", LOGIN] == 1


@pytest.mark.parametrize(
    "failure",
    ["503", "html", "estrutura", "expiracao", "expiracao-texto", "401-sem-indicador", "recarga"],
)
def test_recuperar_painel(page, account, failure):
    requests = counts(page)
    diagnostics = []

    def observe(message):
        if message.type in ("warning", "error") and not message.text.startswith("Failed to load"):
            diagnostics.append(message.text)

    def fail_dashboard(route):
        if failure == "html":
            route.fulfill(content_type="text/html", body="<h1>Indisponível</h1>")
        elif failure == "401-sem-indicador":
            route.fulfill(status=401, json={"detail": "Entre para continuar."})
        elif failure == "estrutura":
            route.fulfill(json={})
        else:
            route.fulfill(status=503, json={"detail": "MARCADOR_PRIVADO"})

    page.on("console", observe)
    page.goto(origin)
    if failure == "recarga":
        login(page, account)
        dashboard(page)
    page.route("**" + PANEL, fail_dashboard, times=1)
    if failure == "recarga":
        page.reload()
    else:
        login(page, account)
    retry = page.get_by_role("button", name="Tentar carregar o painel")
    expect(retry).to_be_enabled(timeout=2500)
    expect(page.get_by_label("Senha", exact=True)).not_to_be_visible()
    expect(page.get_by_text("MARCADOR_PRIVADO", exact=False)).to_have_count(0)
    if not any("me/dashboard" in msg or "painel" in msg.lower() for msg in diagnostics):
        pytest.fail("Operação do painel ausente do diagnóstico", pytrace=False)
    tokens = [entry["value"] for entry in page.context.cookies() if entry["name"] == cookie]
    sensitive = [*tokens, "MARCADOR_PRIVADO", account["email"], account["password"]]
    if any(value in msg for value in sensitive for msg in diagnostics):
        pytest.fail("Diagnóstico contém conteúdo privado", pytrace=False)
    expired = failure in ("expiracao", "expiracao-texto")
    if expired:
        with engine.begin() as db:
            run(db, "UPDATE sessions SET idle=0 WHERE digest=:d", d=digest(tokens[0]))
    if failure == "expiracao-texto":
        page.route(
            "**" + PANEL,
            lambda route: route.fulfill(
                status=401,
                headers={"X-Session-State": "expired"},
                json={"detail": "Acesso encerrado. Abra uma nova sessão."},
            ),
            times=1,
        )
    previous = requests["GET", PANEL]
    assert previous == (2 if failure == "recarga" else 1)
    with page.expect_response(origin + PANEL) as response:
        retry.click()
    if expired:
        assert response.value.status == 401
        assert response.value.header_value("X-Session-State") == "expired"
        expect(page.get_by_role("button", name="Entrar")).to_be_enabled()
        expect(page.get_by_role("alert")).to_contain_text("sessão expirou")
    else:
        dashboard(page)
        assert response.value.status == 200
        assert response.value.json()["email"] == account["email"]
    assert requests["GET", PANEL] == previous + 1
    assert requests["POST", LOGIN] == 1


@pytest.mark.parametrize("operation", ["painel", "voz", "401-antigo"])
def test_troca_de_conta_com_resposta_atrasada(page, account, operation):
    other, second = signup()
    assert other.post("/api/auth/logout").is_success
    page.goto(origin)
    login(page, account)
    dashboard(page)
    path = "/api/me/voice" if operation == "voz" else PANEL
    if operation == "voz":
        page.get_by_role("button", name="Configurações").click()
        page.get_by_label("Variedade").select_option("Mandarim de Sichuan")
        trigger = page.get_by_role("button", name="Salvar preferência")
    else:
        page.get_by_role("button", name="Abrir aula").click()
        trigger = page.get_by_role("button", name="má", exact=True)

    # Uma resposta obsoleta pode ser descartada sem ler o corpo. Observe a entrega
    # à chamada fetch original, sem consumir os dados ou mudar a promessa devolvida.
    page.evaluate("""path => {
        const send = window.fetch;
        window.fetch = function (...args) {
            const result = send.apply(this, args);
            if (new URL(args[0], location.href).pathname === path) {
                window.fetch = send;
                window.lateStatus = result.then(response => response.status);
            }
            return result;
        };
    }""", path)
    pending = []

    def hold(route):
        pending.append((route, route.fetch()))
        page.evaluate("window.pendingResponse = true")

    page.route(origin + path, hold, times=1)
    trigger.click()
    page.wait_for_function("window.pendingResponse === true")
    route, saved = pending.pop()
    assert saved.status == 200
    page.get_by_role("button", name="Sair").click()
    login(page, second)
    dashboard(page)

    expected = 401 if operation == "401-antigo" else 200
    with page.expect_response(lambda response: response.request == route.request) as late:
        if expected == 401:
            route.fulfill(status=401, headers={"X-Session-State": "expired"},
                          json={"detail": "Entre para continuar."})
        else:
            route.fulfill(response=saved)
    assert late.value.status == expected
    assert page.evaluate("window.lateStatus") == expected
    page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")

    def check_account():
        dashboard(page)
        expect(page.get_by_text("0 de 5 concluídas")).to_be_visible(timeout=2000)
        page.get_by_role("button", name="Configurações").click()
        expect(page.get_by_label("Voz", exact=True)).to_have_value("padrao", timeout=2000)
        current = page.request.get(origin + PANEL)
        assert current.status == 200
        panel = current.json()
        assert panel["email"] == second["email"]
        assert panel["voice"] == "padrao" and panel["done"] == []

    check_account()
    page.reload()
    check_account()


@pytest.mark.parametrize("operation", ["sair", "expirar"])
def test_limpar_conta_quando_renovacao_falha(page, account, operation):
    page.goto(origin)
    login(page, account)
    dashboard(page)
    page.route("**" + SESSION, lambda route: route.abort(), times=1)
    if operation == "sair":
        page.get_by_role("button", name="Sair").click()
    else:
        token = next(c["value"] for c in page.context.cookies() if c["name"] == cookie)
        with engine.begin() as db:
            run(db, "UPDATE sessions SET idle=0 WHERE digest=:d", d=digest(token))
        page.get_by_role("button", name="Abrir aula").click()
    retry = page.get_by_role("button", name="Tentar conectar novamente")
    expect(retry).to_be_enabled(timeout=2500)
    expect(page.get_by_role("heading", name="Trilha de estudo")).to_have_count(0)
    expect(page.get_by_role("button", name="Sair")).to_have_count(0)
    retry.click()
    expect(page.get_by_role("button", name="Entrar")).to_be_enabled()
    login(page, account)
    dashboard(page)


def mock_dashboard(page, attempt):
    panel = {
        "email": "historico@example.org", "voice": "padrao", "level": 0,
        "done": [], "history": [attempt],
        "lessons": [{"id": "tons", "title": "Tons", "goal": "Treinar", "level": 0}],
    }
    page.route("**" + SESSION, lambda r: r.fulfill(json={"signed_in": True, "csrf": "a" * 64}))
    page.route("**" + PANEL, lambda r: r.fulfill(json=panel))
    return panel


@pytest.mark.parametrize(
    "field,value,accepted",
    [
        (field, value, accepted)
        for field in ("escuta", "leitura")
        for value, accepted in (
            (0, True), (4, True), (-1, False), (5, False), (2.5, False),
            ("4", False), (None, False), (True, False),
        )
    ] + [
        ("trilha", 0, True), ("trilha", 4, True), ("trilha", -1, False), ("trilha", 5, False),
        ("aula", 0, True), ("aula", 2, True), ("aula", -1, False), ("aula", 3, False),
        ("level", 1, True), ("level", 3, True), ("level", 0, False), ("level", 4, False),
        ("result", None, True), ("result", 0, True), ("result", 4, True),
        ("result", -1, False), ("result", 5, False),
        ("chave", "1", True), ("chave", "3", True), ("chave", "0", False),
        ("chave", "4", False), ("chave", "01", False),
    ],
)
def test_limites_do_painel(page, field, value, accepted):
    score = {"escuta": 3, "leitura": 4}
    attempt = {"id": "teste", "level": 3, "result": 4, "blocks": {"3": score}}
    panel = mock_dashboard(page, attempt)
    lesson = panel["lessons"][0]
    if field == "trilha":
        panel["level"] = value
    elif field == "aula":
        lesson["level"] = value
    elif field == "chave":
        attempt["blocks"] = {value: score}
    elif field in ("escuta", "leitura"):
        score[field] = value
    else:
        attempt[field] = value
    page.goto(origin)
    retry = page.get_by_role("button", name="Tentar carregar o painel")
    panel_heading = page.get_by_role("heading", name="Trilha de estudo")
    expect(retry.or_(panel_heading)).to_be_visible()
    assert panel_heading.is_visible() == accepted
    if not accepted:
        expect(retry).to_be_enabled()
        panel["level"] = lesson["level"] = 0
        panel["history"] = []
        retry.click()
        dashboard(page)


@pytest.mark.parametrize("field,value", [("level", 4), ("result", 5), ("escuta", -1), ("leitura", 5)])
def test_reabertura_rejeita_tentativa_fora_dos_limites(page, field, value):
    score = {"escuta": 4, "leitura": 4}
    attempt = {
        "id": "teste", "level": 3, "result": 4, "draft": {}, "questions": [],
        "blocks": {"1": score, "2": score, "3": score},
    }
    mock_dashboard(page, attempt)
    invalid = dict(attempt)
    if field in ("escuta", "leitura"):
        invalid["blocks"] = {**attempt["blocks"], "3": {**score, field: value}}
    else:
        invalid[field] = value
    route = "**/api/placement/attempts/teste"
    page.route(route, lambda r: r.fulfill(json=attempt))
    page.route(route, lambda r: r.fulfill(json=invalid), times=1)
    page.goto(origin)
    history = page.get_by_role("button", name="Tentativa 1")
    history.click()
    expect(page.get_by_role("alert")).to_be_visible()
    dashboard(page)
    history.click()
    expect(page.get_by_role("heading", name="HSK 4 recomendado")).to_be_visible()
