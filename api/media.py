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
    text = scripts().get(key)
    if text is None:
        return None
    folder = ROOT if voice is None else ROOT / "voices" / voice
    path = folder / (key + ".mp3")
    manifest = folder / manifest_name
    try:
        if not path.is_file() or not manifest.is_file():
            return None
        entries = json.loads(manifest.read_text(encoding="utf8"))
        if not isinstance(entries, dict):
            return None
        row = entries.get(key)
        if not isinstance(row, dict) or row.get("text") != text:
            return None
        checksum = hashlib.sha256(path.read_bytes()).hexdigest()
        return path if row.get("sha256") == checksum else None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def approved(key):
    return verified_file(key, "reviewed.json")
