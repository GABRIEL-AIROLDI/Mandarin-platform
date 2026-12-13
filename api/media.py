import hashlib
import json
from pathlib import Path

from api.content import LESSONS, items

ROOT = Path("audio")


def scripts():
    result = {
        q["id"]: q["hanzi"] for n in (1, 2, 3) for q in items(n) if q["listening"]
    }
    for key, lesson in LESSONS.items():
        for i, line in enumerate(lesson["lines"]):
            audio_id = lesson["audio_ids"][i] if "audio_ids" in lesson else f"{key}-{i}"
            result[audio_id] = line[0]
    return result


def verified_file(key, manifest_name, *, voice=None):
    if key not in scripts():
        return None
    folder = ROOT if voice is None else ROOT / "voices" / voice
    path = folder / (key + ".mp3")
    manifest = folder / manifest_name
    if path.is_file() and manifest.is_file():
        row = json.loads(manifest.read_text(encoding="utf8")).get(key, {})
        if (
            row.get("text") == scripts()[key]
            and row.get("sha256") == hashlib.sha256(path.read_bytes()).hexdigest()
        ):
            return path
    return None


def approved(key):
    return verified_file(key, "reviewed.json")
