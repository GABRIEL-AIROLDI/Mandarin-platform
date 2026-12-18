"""Consultas sobre as grafias tonais da distribuição e paginação dos seis níveis."""
import os

import pytest
from fastapi.testclient import TestClient

from api.import_words import load
from api.main import app

pytestmark = pytest.mark.skipif(
    os.getenv("MANDARIM_TEST_DB") != "1", reason="Requer banco exclusivo de teste"
)


@pytest.fixture(scope="module")
def catalog():
    load()
    with TestClient(app) as client:
        yield client


def lookup(client, **params):
    response = client.get("/api/words", params=params)
    assert response.status_code == 200
    rows = response.json()
    assert rows
    if "level" in params:
        assert all(row["level"] == params["level"] for row in rows)
    return rows


@pytest.mark.parametrize(
    "query",
    ["爸爸", "bà ba", "bàba", "baba", "ba4ba"],
    ids=["hanzi", "tonal-com-espaco", "tonal-junto", "sem-tons", "numerico"],
)
def test_busca_baba_no_hsk1(catalog, query):
    rows = lookup(catalog, q=query, level=1)
    assert any(row["hanzi"] == "爸爸" and row["pinyin"] == "bà ba" for row in rows)


def test_trema_e_tom(catalog):
    # O lote HSK 6 contém as leituras 率 (lǜ) e 露 (lù).
    umlaut = lookup(catalog, q="lǜ", level=6)
    assert umlaut == lookup(catalog, q="lü4", level=6) == lookup(catalog, q="lv4", level=6)
    assert any(row["pinyin"] == "lǜ" and row["hanzi"] == "率" for row in umlaut)
    other = lookup(catalog, q="lu4", level=6)
    assert any(row["pinyin"] == "lù" and row["hanzi"] == "露" for row in other)
    assert {row["id"] for row in umlaut}.isdisjoint(row["id"] for row in other)


@pytest.mark.parametrize("level", range(1, 7))
def test_paginacao(catalog, level):
    first = lookup(catalog, level=level, offset=0)
    second = lookup(catalog, level=level, offset=30)
    assert len(first) == len(second) == 30
    assert len({row["id"] for row in first + second}) == 60
