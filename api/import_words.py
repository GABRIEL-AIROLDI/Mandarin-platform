import json
from collections import Counter
from pathlib import Path

from sqlalchemy import MetaData, Table
from sqlalchemy.dialects.postgresql import insert

from api.db import engine


def load(folder=Path("data/upstream")):
    rows = {}
    conflicts = []
    gaps = []
    for level in range(1, 7):
        for entry in json.loads((folder / f"{level}.json").read_text(encoding="utf8")):
            for form in entry["f"]:
                word, reading = entry["s"], form["i"]["y"]
                if not word or not reading:
                    gaps.append(word)
                    continue
                key = (word, reading)
                if key in rows and rows[key]["level"] != level:
                    conflicts.append(key)
                    continue
                row = rows.setdefault(
                    key,
                    {
                        "hanzi": word,
                        "pinyin": reading,
                        "level": level,
                        "source": "Complete HSK Vocabulary / CC-CEDICT",
                        "version": "v1.4",
                        "license": "MIT (projeto); CC BY-SA (definições CC-CEDICT)",
                        "definitions": [],
                    },
                )
                row["definitions"] = list(dict.fromkeys(row["definitions"] + form["m"]))
                if not row["definitions"]:
                    gaps.append(word)
    with engine.begin() as conn:
        table = Table("words", MetaData(), autoload_with=conn)
        records = list(rows.values())
        for i in range(0, len(records), 300):
            cmd = insert(table).values(records[i : i + 300])
            conn.execute(
                cmd.on_conflict_do_update(
                    index_elements=["hanzi", "pinyin", "source", "version"],
                    set_={
                        "level": cmd.excluded.level,
                        "definitions": cmd.excluded.definitions,
                    },
                )
            )
    return {
        "levels": dict(Counter(r["level"] for r in rows.values())),
        "conflicts": conflicts,
        "gaps": gaps,
    }


if __name__ == "__main__":
    print(json.dumps(load(), ensure_ascii=False))
