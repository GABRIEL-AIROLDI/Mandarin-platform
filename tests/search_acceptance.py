"""Aceitação da busca no servidor local com os lotes HSK importados."""
import os

import httpx


def main():
    base = os.getenv("TEST_ORIGIN", "http://127.0.0.1:4174")
    with httpx.Client(base_url=base, trust_env=False) as client:
        def lookup(q, level=None):
            params = {"q": q}
            if level:
                params["level"] = level
            response = client.get("/api/words", params=params)
            response.raise_for_status()
            return response.json()

        for query in ("爸爸", "bà ba", "bàba", "baba", "ba4ba"):
            assert any(row["hanzi"] == "爸爸" for row in lookup(query, 1)), query
        green = lookup("lǜ")
        assert green and green == lookup("lü4") == lookup("lv4")
        assert {r["id"] for r in green}.isdisjoint(r["id"] for r in lookup("lu4"))
        for level in range(1, 7):
            rows = lookup("", level)
            assert rows and all(r["level"] == level for r in rows)
    print("Busca e seis filtros HSK aprovados")


if __name__ == "__main__":
    main()
