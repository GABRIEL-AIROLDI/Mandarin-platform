"""Contrato dos áudios, da sessão e dos limites do nivelamento."""

import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import media
from api.auth import cookie, digest
from api.content import decide
from api.db import engine, run
from api.main import app
from tests.test_platform import client, credentials, signup

banco = pytest.mark.skipif(
    os.getenv("MANDARIM_TEST_DB") != "1", reason="Requer PostgreSQL descartável"
)


@pytest.fixture(params=["json", "raiz", "entrada", "utf8", "erro_manifesto", "erro_mp3"])
def manifesto_indisponivel(request, tmp_path, monkeypatch):
    trecho = Path("audio/nome-0.mp3").read_bytes()
    mp3 = tmp_path / "nome-0.mp3"
    mp3.write_bytes(trecho)
    manifesto = tmp_path / "reviewed.json"
    entrada = {
        "text": media.scripts()["nome-0"],
        "sha256": hashlib.sha256(trecho).hexdigest(),
    }
    conteudos = {
        "json": b"{",
        "raiz": b"[]",
        "entrada": b'{"nome-0": null}',
        "utf8": b"\xff",
    }
    valido = json.dumps({"nome-0": entrada}).encode()
    manifesto.write_bytes(conteudos.get(request.param, valido))
    monkeypatch.setattr(media, "ROOT", tmp_path)
    if request.param in ("erro_manifesto", "erro_mp3"):
        alvo = manifesto if request.param == "erro_manifesto" else mp3
        abrir_original = Path.open

        def abrir(caminho, *args, **kwargs):
            if caminho == alvo:
                raise OSError("Leitura de teste indisponível")
            return abrir_original(caminho, *args, **kwargs)

        monkeypatch.setattr(Path, "open", abrir)


def test_manifesto_na_funcao(manifesto_indisponivel):
    assert media.approved("nome-0") is None


def test_manifesto_na_rota(manifesto_indisponivel):
    with TestClient(app, raise_server_exceptions=False) as http:
        resposta = http.get("/api/audio/nome-0")
    assert resposta.status_code == 404
    assert resposta.json() == {"detail": "Áudio aguardando revisão."}
    assert resposta.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("nivel", [0, 4, 1.0, 2.5, True, "1", None])
def test_numero_do_bloco_invalido(nivel):
    with pytest.raises(ValueError):
        decide(nivel, 4, 4)


@pytest.mark.parametrize("competencia", ["escuta", "leitura"])
@pytest.mark.parametrize("nota", [-1, 5, 2.5, 4.0, True, "4", None])
def test_pontuacao_invalida(competencia, nota):
    escuta, leitura = (nota, 4) if competencia == "escuta" else (4, nota)
    with pytest.raises(ValueError):
        decide(3, escuta, leitura)


def test_extremos_validos_da_avaliacao():
    assert decide(1, 0, 0) == 0
    assert decide(2, 4, 4) is None
    assert decide(3, 4, 4) == 4


@banco
@pytest.mark.parametrize("fim", ["expiracao", "logout"])
def test_sessao_encerrada_indica_expiracao(fim):
    aluno, conta = signup()
    assert aluno.put("/api/me/voice", json={"voice": "sichuan"}).status_code == 200
    anterior = aluno.cookies.get(cookie)
    if fim == "logout":
        assert aluno.post("/api/auth/logout").status_code == 200
        aluno.cookies.set(cookie, anterior)
    else:
        with engine.begin() as db:
            run(db, "UPDATE sessions SET idle=0 WHERE digest=:d", d=digest(anterior))
    leitura = aluno.get("/api/me/dashboard")
    escrita = aluno.put("/api/me/voice", json={"voice": "padrao"})
    for resposta in (leitura, escrita):
        assert resposta.status_code == 401
        assert resposta.headers.get("X-Session-State") == "expired"
        assert resposta.headers["cache-control"] == "no-store"
        assert resposta.json() == {"detail": "Entre para continuar."}
    with engine.connect() as db:
        voz = run(
            db, "SELECT voice FROM accounts WHERE email=:e", e=conta["email"]
        ).scalar_one()
    assert voz == "sichuan"


@banco
def test_credenciais_e_csrf_invalidos_nao_indicam_expiracao():
    anonimo = client()
    invalida = anonimo.post("/api/auth/login", json=credentials())
    assert invalida.status_code == 401
    assert invalida.json() == {"detail": "E-mail ou senha inválidos."}
    assert "X-Session-State" not in invalida.headers
    aluno, _ = signup()
    negada = aluno.put(
        "/api/me/voice", json={"voice": "sichuan"}, headers={"X-CSRF-Token": "invalido"}
    )
    assert negada.status_code == 403 and "X-Session-State" not in negada.headers
    atual = aluno.get("/api/me/voice")
    assert atual.status_code == 200 and atual.json() == {"voice": "padrao"}
    assert "X-Session-State" not in atual.headers


@banco
def test_limites_da_api_preservam_a_trilha():
    aluno, _ = signup()
    for nivel in (0, 7, 2.5):
        assert aluno.get("/api/words", params={"level": nivel}).status_code == 422
    for nivel in (-1, 5, 2.5, "4", None):
        assert aluno.post("/api/me/path", json={"level": nivel}).status_code == 422
    assert aluno.get("/api/me/dashboard").json()["level"] == 0


@banco
def test_associacoes_persistem_apos_concorrencia_e_novo_login():
    contas = [signup(), signup()]
    palavras = contas[0][0].get("/api/words", params={"q": "爸爸", "level": 1}).json()
    palavra = next(p["id"] for p in palavras if p["hanzi"] == "爸爸")
    for aluno, conta in contas:
        resposta = aluno.post("/api/lists", json={"name": "Estudo"})
        assert resposta.status_code == 200
        lista = resposta.json()
        path = "/api/lists/" + lista["id"]
        item = f"{path}/words/{palavra}"
        for _ in range(2):
            assert aluno.put(item).status_code == 200
        assert [p["id"] for p in aluno.get(path).json()["words"]] == [palavra]
        assert aluno.delete(item).status_code == 200
        with ThreadPoolExecutor(2) as pool:
            codigos = [r.status_code for r in pool.map(aluno.put, [item, item])]
        assert codigos == [200, 200]
        assert aluno.post("/api/auth/logout").status_code == 200
        outro_login = client()
        assert outro_login.post("/api/auth/login", json=conta).status_code == 200
        assert outro_login.get("/api/lists").json() == [lista]
        assert [p["id"] for p in outro_login.get(path).json()["words"]] == [palavra]
        with engine.connect() as db:
            row = run(
                db,
                """SELECT a.email, w.word_id FROM word_lists l
                   JOIN accounts a ON a.id=l.owner JOIN list_words w ON w.list_id=l.id
                   WHERE l.id=:id""",
                id=lista["id"],
            ).one()
        assert tuple(row) == (conta["email"], palavra)
