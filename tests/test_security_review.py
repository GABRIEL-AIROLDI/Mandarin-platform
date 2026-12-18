"""Controles da API local. Execute somente no PostgreSQL descartável migrado."""

import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from api import media
from api.auth import cookie, digest
from api.db import engine, run
from api.import_words import load
from api.main import app
from tests.test_platform import signup

pytestmark = pytest.mark.skipif(
    os.getenv("MANDARIM_TEST_DB") != "1", reason="Requer banco exclusivo de teste"
)


def test_listas_de_duas_contas_e_preferencia():
    a, conta_a = signup()
    b, conta_b = signup()
    nome = """Lǜ, "安娜" e d'água!"""
    lista_a = a.post("/api/lists", json={"name": nome}).json()
    lista_b = b.post("/api/lists", json={"name": "Viagem"}).json()
    for cliente, lista in ((a, lista_a), (b, lista_b)):
        assert cliente.get("/api/lists").json() == [lista]

    with engine.connect() as db:
        palavra = run(db, "SELECT min(id) FROM words WHERE hanzi='爸爸'").scalar_one()
    if palavra is None:
        load()
        palavra = a.get("/api/words", params={"q": "爸爸"}).json()[0]["id"]

    path = "/api/lists/" + lista_a["id"]
    item = f"{path}/words/{palavra}"
    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(lambda _: a.put(item).status_code, range(2))) == [200, 200]
    assert a.put(item).status_code == 200
    assert b.get(path).status_code == 404
    assert b.put(path, json={"name": "Outro nome"}).status_code == 404
    assert b.put(item).status_code == 404
    assert b.delete(item).status_code == 404
    assert a.get(f"/api/lists/{uuid4()}").status_code == 404
    assert a.put(path + "/words/-1").status_code == 404
    for nome_invalido in (" ", "a" * 81, []):
        resp = a.put(path, json={"name": nome_invalido})
        assert resp.status_code == 422 and resp.json() == {
            "detail": "Confira os campos enviados."
        }

    assert a.put("/api/me/voice", json={"voice": "sichuan"}).status_code == 200
    assert a.put("/api/me/voice", json={"voice": "desconhecida"}).status_code == 422
    assert b.get("/api/me/voice").json() == {"voice": "padrao"}
    assert a.get(path).json()["name"] == nome
    assert [w["id"] for w in a.get(path).json()["words"]] == [palavra]
    with engine.connect() as db:
        for conta, lista, voz in (
            (conta_a, lista_a, "sichuan"),
            (conta_b, lista_b, "padrao"),
        ):
            row = run(
                db,
                """SELECT a.email, l.name, a.voice FROM word_lists l
                JOIN accounts a ON a.id=l.owner WHERE l.id=:id""",
                id=lista["id"],
            ).one()
            assert tuple(row) == (conta["email"], lista["name"], voz)
        assert run(
            db, "SELECT word_id FROM list_words WHERE list_id=:id", id=lista_a["id"]
        ).scalars().all() == [palavra]


@pytest.mark.parametrize("fim", ["logout", "expiracao"])
def test_rascunho_no_banco_e_revogacao(fim, caplog):
    caplog.set_level("INFO")
    a, conta = signup()
    b, _ = signup()
    tentativa = a.post("/api/placement/attempts").json()
    path = "/api/placement/attempts/" + tentativa["id"]
    save = path + "/blocks/1/draft"
    primeira, segunda = [q["id"] for q in tentativa["questions"][:2]]

    def conferir(esperado):
        with engine.connect() as db:
            row = run(
                db,
                """SELECT a.email, t.draft FROM attempts t JOIN accounts a ON a.id=t.owner
                WHERE t.id=:id""",
                id=tentativa["id"],
            ).one()
            assert row.email == conta["email"] and row.draft == esperado

    original = {primeira: 0}
    alterado = {"answers": {primeira: 1}}
    assert a.post(save, json={"answers": original}).status_code == 200
    assert b.get(path).status_code == 404
    assert b.post(save, json=alterado).status_code == 404
    conferir(original)
    csrf = a.headers.pop("X-CSRF-Token")
    assert a.post(save, json=alterado).status_code == 403
    conferir(original)
    a.headers["X-CSRF-Token"] = "invalido"
    assert a.post(save, json=alterado).status_code == 403
    conferir(original)
    a.headers["X-CSRF-Token"] = csrf

    def gravar(parte):
        return a.post(save, json={"answers": parte}).status_code

    partes = [{primeira: 2}, {segunda: 3}]
    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(gravar, partes)) == [200, 200]
    final = {primeira: 2, segunda: 3}
    conferir(final)
    assert gravar(partes[1]) == 200
    conferir(final)

    anterior = a.cookies.get(cookie)
    if fim == "logout":
        assert a.post("/api/auth/logout").status_code == 200
        a.cookies.set(cookie, anterior)
    else:
        with engine.begin() as db:
            run(db, "UPDATE sessions SET idle=0 WHERE digest=:d", d=digest(anterior))
    assert a.get(path).status_code == 401
    negada = a.post(save, json=alterado)
    assert negada.status_code == 401 and negada.headers["cache-control"] == "no-store"
    conferir(final)
    for segredo in (
        anterior,
        csrf,
        conta["password"],
        engine.url.password,
        os.getenv("PGPASSWORD"),
    ):
        if segredo and (segredo in negada.text or segredo in caplog.text):
            caplog.clear()
            pytest.fail("Dado sensível na resposta ou no log amostrado", pytrace=False)


@pytest.mark.parametrize("campo", ["resposta", "opcao", "nivel"])
def test_booleano_nao_altera_estudo(campo):
    aluno, conta = signup()
    tentativa = aluno.post("/api/placement/attempts").json()
    if campo == "resposta":
        resp = aluno.post(
            f"/api/placement/attempts/{tentativa['id']}/blocks/1/draft",
            json={"answers": {tentativa["questions"][0]["id"]: True}},
        )
    elif campo == "opcao":
        resp = aluno.put("/api/me/progress/tons", json={"option": True})
    else:
        resp = aluno.post("/api/me/path", json={"level": True})
    with engine.connect() as db:
        row = run(
            db,
            """SELECT a.level, t.draft, (SELECT count(*) FROM progress WHERE owner=a.id) AS aulas
            FROM accounts a JOIN attempts t ON t.owner=a.id WHERE a.email=:email""",
            email=conta["email"],
        ).one()
    assert (resp.status_code, row.level, row.draft, row.aulas) == (422, 0, {}, 0)
    assert resp.json() == {"detail": "Confira os campos enviados."}


def test_amostra_por_id_roteiro_e_hash(tmp_path, monkeypatch):
    """Manifestos simulados e um único MP3 de teste. Não certifica pronúncia."""
    cliente = TestClient(app)
    amostra = Path("audio/nome-0.mp3").read_bytes()
    roteiro = media.scripts()["nome-0"]
    sha = hashlib.sha256(amostra).hexdigest()
    monkeypatch.setattr(media, "ROOT", tmp_path)
    for voz in ("padrao", "alternativa", "sichuan"):
        pasta = tmp_path if voz == "padrao" else tmp_path / "voices" / voz
        pasta.mkdir(parents=True, exist_ok=True)
        mp3 = pasta / "nome-0.mp3"
        mp3.write_bytes(amostra)
        url = "/api/audio/nome-0?voice=" + voz
        assert cliente.get(url).status_code == 404
        for texto, codigo in (("Outro roteiro", 404), (roteiro, 200)):
            manifesto = {"nome-0": {"text": texto, "sha256": sha}}
            (pasta / "reviewed.json").write_text(json.dumps(manifesto), encoding="utf8")
            resposta = cliente.get(url)
            assert resposta.status_code == codigo
        assert hashlib.sha256(resposta.content).hexdigest() == sha
        mp3.write_bytes(amostra + b"alterado")
        assert cliente.get(url).status_code == 404
    assert cliente.get("/api/audio/inexistente").status_code == 404
    assert cliente.get("/api/audio/nome-0?voice=inexistente").status_code == 422
