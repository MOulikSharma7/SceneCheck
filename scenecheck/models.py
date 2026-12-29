"""Install only the pinned model files. No remote Python code is executed."""

import hashlib
import json
import os
import shutil
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / ".models"
MANIFEST = json.loads((ROOT / "models.lock.json").read_text(encoding="utf8"))


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(item):
    p = MODELS / item["path"]
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.is_file() and digest(p) == item["sha256"]:
        return
    url = f"https://huggingface.co/{item['repo']}/resolve/{item['rev']}/{item['file']}"
    for attempt in range(3):
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as f:
                tmp = Path(f.name)
                with urlopen(url, timeout=600) as src:
                    shutil.copyfileobj(src, f)
            if digest(tmp) != item["sha256"]:
                raise ValueError(f"Checksum mismatch for {p.name}")
            os.replace(tmp, p)
            print("Ready", p.name, flush=True)
            return
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2**attempt)
        finally:
            if tmp:
                tmp.unlink(missing_ok=True)


def install():
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch, MANIFEST))


def verify():
    for entry in MANIFEST:
        path = MODELS / entry["path"]
        if not path.is_file() or digest(path) != entry["sha256"]:
            raise RuntimeError(
                f"Missing or altered {entry['path']}. Run python -m scenecheck.models"
            )


if __name__ == "__main__":
    install()
