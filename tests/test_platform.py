"""Run against a freshly migrated disposable PostgreSQL database."""

import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

from api.auth import cookie, digest, origin
from api.content import decide, items
from api.db import engine, run
from api.import_words import load
from api.main import app
from api.tutor import reply

pytestmark = pytest.mark.skipif(
    os.getenv("MANDARIM_TEST_DB") != "1", reason="Requer banco exclusivo de teste"
)


def client():
    c = TestClient(app, base_url=origin)
    c.headers.update(
        {"Origin": origin, "X-CSRF-Token": c.get("/api/auth/session").json()["csrf"]}
    )
    return c


def credentials():
    return {
        "email": f"a{uuid.uuid4().hex}@example.org",
        "password": "frase de estudo " + uuid.uuid4().hex,
    }


def signup():
    c = client()
    body = credentials()
    res = c.post("/api/auth/register", json=body)
    assert res.status_code == 200, res.text
    c.headers["X-CSRF-Token"] = res.json()["csrf"]
    return c, body


def test_contas():
    c, body = signup()
    other, _ = signup()
    assert c.get("/api/me/dashboard").json()["email"] == body["email"]
    attempt = c.post("/api/placement/attempts").json()["id"]
    assert other.get("/api/placement/attempts/" + attempt).status_code == 404
    assert (
        other.post(
            "/api/placement/attempts/" + attempt + "/blocks/1/draft",
            json={"answers": {}},
        ).status_code
        == 404
    )
    assert (
        c.put(
            "/api/me/progress/nome", json={"option": 2}, headers={"X-CSRF-Token": ""}
        ).status_code
        == 403
    )
    assert (
        c.put(
            "/api/me/progress/nome",
            json={"option": 2},
            headers={"Origin": "https://invalid.example"},
        ).status_code
        == 403
    )
    assert c.put("/api/me/progress/nome", json={"option": 2}).json()["correct"]
    assert other.get("/api/me/dashboard").json()["done"] == []
    old = c.cookies.get(cookie)
    assert c.post("/api/auth/logout").is_success
    c.cookies.set(cookie, old)
    assert c.get("/api/me/dashboard").status_code == 401
    c = client()
    pre = c.cookies.get(cookie)
    assert c.post(
        "/api/auth/login", json={**body, "email": body["email"].upper()}
    ).is_success
    assert c.get("/api/me/dashboard").json()["done"] == ["nome"]
    with engine.begin() as db:
        assert not run(
            db, "SELECT 1 FROM sessions WHERE digest=:d", d=digest(pre)
        ).first()
        run(
            db,
            "UPDATE sessions SET idle=0 WHERE digest=:d",
            d=digest(c.cookies.get(cookie)),
        )
    assert c.get("/api/me/dashboard").status_code == 401


def test_concorrencia_e_senha():
    users = [client(), client()]
    body = credentials()
    with ThreadPoolExecutor(2) as pool:
        codes = list(
            pool.map(
                lambda c: c.post("/api/auth/register", json=body).status_code, users
            )
        )
    assert sorted(codes) == [200, 409]
    c = client()
    bad = {**body, "password": "senha de teste incorreta"}
    r1 = c.post("/api/auth/login", json=bad)
    r2 = c.post("/api/auth/login", json={**bad, "email": "inexistente@example.org"})
    assert r1.status_code == r2.status_code == 401 and r1.json() == r2.json()
    assert (
        c.post(
            "/api/auth/register", json={**credentials(), "password": "123456789012345"}
        ).status_code
        == 422
    )
    for _ in range(10):
        limited = c.post("/api/auth/login", json=bad)
    assert limited.status_code == 429


def test_regras():
    for level in (1, 2, 3):
        for a in range(5):
            for b in range(5):
                expected = (
                    (0 if level == 1 and a + b <= 2 else level)
                    if min(a, b) < 3
                    else (4 if level == 3 else None)
                )
                assert decide(level, a, b) == expected


def test_tentativa():
    c, _ = signup()
    start = c.post("/api/placement/attempts").json()
    assert all("answer" not in q for q in start["questions"])
    assert all(q["text"] is None for q in start["questions"][:4])
    base = "/api/placement/attempts/" + start["id"] + "/blocks/"

    def submit(n):
        return c.post(
            base + str(n) + "/submit",
            json={"answers": {q["id"]: q["answer"] for q in items(n)}},
        )

    assert c.post(base + "1/submit", json={"answers": {}}).status_code == 422
    assert submit(2).status_code == 409
    with patch("api.main.approved", return_value=None):
        assert submit(1).status_code == 409
    one = {start["questions"][4]["id"]: 1}
    assert c.post(base + "1/draft", json={"answers": one}).json()["draft"] == one
    assert c.get("/api/placement/attempts/" + start["id"]).json()["draft"] == one
    with patch("api.main.approved", return_value=True):
        assert submit(1).json()["level"] == 2
        assert submit(1).json()["level"] == 2
        assert submit(2).json()["level"] == 3
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: submit(3).json(), range(2)))
        assert results[0] == results[1] and results[0]["result"] == 4
    assert c.post("/api/placement/attempts").json()["id"] != start["id"]
    assert c.get("/api/me/dashboard").json()["level"] == 0
    c.put("/api/me/progress/tons", json={"option": 1})
    assert c.post("/api/me/path", json={"attempt": start["id"], "level": 4}).is_success
    panel = c.get("/api/me/dashboard").json()
    assert (
        panel["level"] == 4 and panel["done"] == ["tons"] and len(panel["history"]) == 2
    )


def test_import_busca(tmp_path):
    import json

    for n in range(1, 7):
        (tmp_path / f"{n}.json").write_text(
            json.dumps(
                [{"s": "安'娜", "f": [{"i": {"y": "ān'nà"}, "m": ["teste"]}]}]
                if n == 1
                else []
            )
        )
    assert load(tmp_path) == load(tmp_path)
    c = TestClient(app)
    a = c.get("/api/words", params={"q": "安'娜"}).json()
    assert len(a) == 1 and a[0]["pinyin"] == "ān'nà"
    assert c.get("/api/words", params={"order": "desconhecida"}).status_code == 422
    assert load() == load()


def test_tutor(monkeypatch):
    monkeypatch.setenv("TUTOR_ENABLED", "true")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert reply("你好")["mode"] == "prática guiada"
    monkeypatch.setenv("GROQ_API_KEY", "teste")
    monkeypatch.setenv("GROQ_MODEL", "simulado")
    for status, content in [
        (429, {}),
        (200, {"choices": [{"message": {"content": "inválido"}}]}),
        (200, {"choices": [{"message": {"content": '{"example":9}'}}]}),
    ]:
        resp = httpx.Response(
            status, json=content, request=httpx.Request("POST", "https://example.org")
        )
        with patch("api.tutor.httpx.post", return_value=resp):
            assert reply("我叫安娜。")["mode"] == "prática guiada"
    c, _ = signup()
    assert c.post("/api/lessons/nome/tutor", json={"text": "我"}).status_code == 403

def test_integridade_do_rascunho(caplog):
    caplog.set_level("INFO")
    a, credentials_a = signup()
    b, _ = signup()
    attempt = a.post("/api/placement/attempts").json()
    path = "/api/placement/attempts/" + attempt["id"]
    save = path + "/blocks/1/draft"
    first, second = [q["id"] for q in attempt["questions"][:2]]
    original = {first: 1}
    assert a.post(save, json={"answers": original}).status_code == 200

    def unchanged():
        assert a.get(path).json()["draft"] == original

    assert b.get(path).status_code == 404
    assert b.post(save, json={"answers": {first: 2}}).status_code == 404
    unchanged()
    for token in ("", "invalido"):
        assert a.post(save, json={"answers": {first: 2}}, headers={"X-CSRF-Token": token}).status_code == 403
        unchanged()
    for body in ({}, {"answers": []}, {"answers": {first: 4, second: 1}}):
        response = a.post(save, json=body)
        assert response.status_code == 422
        assert set(response.json()) == {"detail"}
        unchanged()
    with ThreadPoolExecutor(2) as pool:
        updates = [{first: 2}, {second: 3}]
        assert list(pool.map(lambda part: a.post(save, json={"answers": part}).status_code, updates)) == [200, 200]
    final = {first: 2, second: 3}
    assert a.post(save, json={"answers": final}).json()["draft"] == final
    previous = a.cookies.get(cookie)
    assert a.post("/api/auth/logout").status_code == 200
    a.cookies.set(cookie, previous)
    denied = a.post(save, json={"answers": original})
    assert denied.status_code == 401
    fresh = client()
    assert fresh.post("/api/auth/login", json=credentials_a).status_code == 200
    assert fresh.get(path).json()["draft"] == final
    with engine.begin() as db:
        run(db, "UPDATE sessions SET idle=0 WHERE digest=:d", d=digest(fresh.cookies.get(cookie)))
    assert fresh.get(path).status_code == 401
    assert fresh.post(save, json={"answers": original}).status_code == 401
    restored = client()
    assert restored.post("/api/auth/login", json=credentials_a).status_code == 200
    assert restored.get(path).json()["draft"] == final
    for secret in (credentials_a["password"], previous, os.environ.get("PGPASSWORD")):
        if secret and (secret in caplog.text or secret in denied.text):
            pytest.fail("Dado sensível no registro ou na resposta", pytrace=False)


def test_listas_e_preferencia():
    a, login = signup()
    b, _ = signup()
    res = a.post("/api/lists", json={"name": "Viagem"})
    assert res.status_code == 200
    path = "/api/lists/" + res.json()["id"]
    word = a.get("/api/words", params={"q": "爸爸"}).json()[0]["id"]
    item = f"{path}/words/{word}"
    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(lambda _: a.put(item).status_code, range(2))) == [200, 200]
    assert [w["id"] for w in a.get(path).json()["words"]] == [word]
    assert b.get(path).status_code == b.delete(item).status_code == 404
    assert b.get("/api/lists").json() == []
    assert a.put(path, json={"name": "Minha viagem"}).is_success
    assert a.put("/api/me/voice", json={"voice": "sichuan"}).is_success
    assert a.post("/api/auth/logout").is_success
    a = client()
    r = a.post("/api/auth/login", json=login)
    a.headers["X-CSRF-Token"] = r.json()["csrf"]
    assert a.get(path).json()["name"] == "Minha viagem"
    assert a.get("/api/me/voice").json()["voice"] == "sichuan"
    assert a.delete(item).is_success and not a.get(path).json()["words"]
    assert a.put("/api/me/voice", json={"voice": "padrao"}).is_success
