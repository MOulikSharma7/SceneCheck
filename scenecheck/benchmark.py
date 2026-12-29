"""Generate an auditable report, with no stored audio."""

import json
import platform
import sys
from importlib.metadata import version
from pathlib import Path

from .evaluate import Scene
from .inference import Engine
from .models import ROOT


def cases():
    return json.loads((ROOT / "data/scenes.json").read_text(encoding="utf8"))


def summarize(rows):
    def rate(a, b):
        return round(sum(r[a] for r in rows) / sum(r[b] for r in rows), 4)

    return {
        "takes": len(rows),
        "wer": rate("word_edits", "words"),
        "cer": rate("char_edits", "chars"),
        "tts_rtf": round(rate("synthesis_ms", "seconds") / 1000, 3),
        "asr_rtf": round(rate("asr_ms", "seconds") / 1000, 3),
        "empty": sum(not r["transcript"] for r in rows),
    }


def run():
    engine = Engine()
    rows = []
    for item in cases():
        scene = Scene.model_validate(item["scene"])
        for key, r in zip("AB", engine.compare(scene, False), strict=True):
            print(item["id"], key, r["transcript"], r["wer"], flush=True)
            rows.append(dict(id=item["id"], take=key, language=scene.language, **r))
    summary = {
        lang: summarize([r for r in rows if r["language"] == lang]) for lang in ("hi", "mr", "en")
    }
    report = {
        "platform": platform.system(),
        "python": platform.python_version(),
        "versions": {
            k: version(k) for k in ("piper-tts", "faster-whisper", "onnxruntime", "ctranslate2")
        },
        "device": "cpu",
        "summary": summary,
        "rows": rows,
    }
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / ".runs/latest.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(summary)


if __name__ == "__main__":
    run()
