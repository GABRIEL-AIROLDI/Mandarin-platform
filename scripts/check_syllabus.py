"""Compara hanzi e nível primário no PDF oficial fixado, sem inferir traduções."""

import hashlib
import json
import re
import sys
from pathlib import Path

import fitz


def main(pdf):
    if (
        hashlib.sha256(pdf.read_bytes()).hexdigest()
        != "d8b6646599bc9a0c9616a4cb06d4b37461f8792f70a3171016d00fcd8eda09ad"
    ):
        raise ValueError("Edição diferente do programa.")
    official = set()
    with fitz.open(pdf) as document:
        for page in list(document)[79:]:
            words = page.get_text("words")
            if not any(w[4] == "词语" for w in words):
                continue
            for x, y, _, _, word, *_ in words:
                if 220 <= x < 242 and re.search(r"[一-龥]", word):
                    levels = [
                        w[4]
                        for w in words
                        if 130 < w[0] < 175
                        and abs(w[1] - y) < 1.5
                        and re.fullmatch(r"[1-6](?:（[^）]*）)?", w[4])
                    ]
                    if len(levels) == 1:
                        official.add((int(levels[0][0]), re.sub(r"\d+$", "", word)))
    confirmed = {}
    for n in range(1, 7):
        entries = json.loads(Path(f"data/upstream/{n}.json").read_text(encoding="utf8"))
        confirmed[str(n)] = sorted({e["s"] for e in entries if (n, e["s"]) in official})
    Path("data/conferidos.json").write_text(
        json.dumps(confirmed, ensure_ascii=False), encoding="utf8"
    )
    print({n: len(rows) for n, rows in confirmed.items()})


if __name__ == "__main__":
    main(Path(sys.argv[1]))
