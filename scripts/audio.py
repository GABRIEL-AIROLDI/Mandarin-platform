"""python -m scripts.audio generate | approve ID. A aprovação exige escuta humana."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from api.media import ROOT, scripts

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["generate", "approve"])
    p.add_argument("ids", nargs="*")
    args = p.parse_args()
    texts = scripts()
    if args.action == "approve" and not args.ids:
        p.error("Informe os IDs escutados e revisados.")
    keys = args.ids or texts
    if any(k not in texts for k in keys):
        p.error("ID desconhecido")
    ROOT.mkdir(exist_ok=True)
    from os import environ

    model = "kokoro-int8-multi-lang-v1_0"
    if args.action == "generate":
        import sherpa_onnx as sherpa
        import soundfile as sf

        folder = Path(environ["KOKORO_DIR"]).resolve()
        kokoro = sherpa.OfflineTtsKokoroModelConfig(
            model=str(folder / "model.int8.onnx"),
            voices=str(folder / "voices.bin"),
            tokens=str(folder / "tokens.txt"),
            lexicon=str(folder / "lexicon-zh.txt"),
            data_dir=str(folder / "espeak-ng-data"),
            dict_dir=str(folder / "dict"),
            lang="zh",
        )
        config = sherpa.OfflineTtsConfig(
            model=sherpa.OfflineTtsModelConfig(kokoro=kokoro, num_threads=2)
        )
        pipeline = sherpa.OfflineTts(config)
    for k in keys:
        path = ROOT / (k + ".mp3")
        meta = ROOT / (k + ".json")
        if args.action == "generate":
            recipe = {
                "text": texts[k],
                "model": "hexgrad/Kokoro-82M",
                "revision": model,
                "voice": "zf_xiaobei",
                "speed": 1.0,
            }
            if (
                path.exists()
                and meta.exists()
                and json.loads(meta.read_text(encoding="utf8")) == recipe
            ):
                continue

            import tempfile

            with tempfile.TemporaryDirectory() as temp:
                wav = Path(temp) / "audio.wav"
                sample = pipeline.generate(texts[k], sid=45, speed=1.0)
                if not len(sample.samples):
                    raise ValueError("Síntese vazia")
                sf.write(wav, sample.samples, sample.sample_rate)
                subprocess.run(
                    ["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), str(path)],
                    check=True,
                )
            meta.write_text(json.dumps(recipe, ensure_ascii=False), encoding="utf8")
        else:
            row = json.loads(meta.read_text(encoding="utf8"))
            if row["text"] != texts[k]:
                raise ValueError("Regenere o texto atualizado")
            manifest = ROOT / "reviewed.json"
            entries = (
                json.loads(manifest.read_text(encoding="utf8"))
                if manifest.exists()
                else {}
            )
            entries[k] = {
                **row,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
            manifest.write_text(
                json.dumps(entries, indent=2, ensure_ascii=False), encoding="utf8"
            )
