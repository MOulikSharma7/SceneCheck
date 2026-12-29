import base64
import json
import os

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from scenecheck.api import app, engine
from scenecheck.benchmark import cases, summarize
from scenecheck.evaluate import Scene, continuity, metrics, words
from scenecheck.models import ROOT

client = TestClient(app)


def sample(index=0):
    return Scene.model_validate(cases()[index]["scene"])


def test_preserve_indic_vowels():
    assert words("तुम, चाय लोगे?") == ["तुम", "चाय", "लोगे"]
    assert words("तु\u200dम") == ["तुम"]
    assert words("  IT’S fine! ") == ["its", "fine"]


@pytest.mark.parametrize("i,shifts", [(0, [False, True]), (3, [False, True]), (6, [None, None])])
def test_forms(i, shifts):
    scene = sample(i)
    assert [continuity(scene, t)["shift"] for t in scene.takes] == shifts


def test_no_substrings():
    s = sample()
    t = s.takes[0].model_copy(update={"line": "आपस में बात हुई?"})
    assert continuity(s, t)["shift"] is None


@pytest.mark.parametrize("i", [1, 4, 7])
def test_timeline(i):
    s = sample(i)
    assert not continuity(s, s.takes[0])["future"]
    assert continuity(s, s.takes[1])["future"] == ["venue"]
    assert not continuity(s.model_copy(update={"episode": 5}), s.takes[1])["future"]
    t = sample(i + 1)
    assert continuity(t, t.takes[1])["unknown"] == ["timetable"]


def test_error_rates():
    assert metrics("go", "go go go")["wer"] == 2
    assert metrics("बात", "")["cer"] == 1
    assert metrics("Hear, me!", "hear me")["wer"] == 0
    with pytest.raises(ValueError):
        metrics("", "one")


def test_input_contract():
    for patch in [
        {"takes": []},
        {"episode": 0},
        {"language": "de"},
        {"usual": "you"},
        {"known": {"a": -1}},
    ]:
        with pytest.raises(ValidationError):
            Scene.model_validate(sample().model_dump() | patch)
    for line in ["   ", "!!", "a" * 221]:
        assert (
            client.post(
                "/api/compare", json=sample().model_dump() | {"takes": [{"line": line}] * 2}
            ).status_code
            == 422
        )


def test_read_only_routes():
    assert "SceneCheck" in client.get("/").text
    assert len(client.get("/api/scenes").json()) == 9
    assert client.get("/api/report").status_code == 200
    assert client.get("/.models/small/config.json").status_code == 404


def test_compare(monkeypatch):
    monkeypatch.setattr(
        engine, "compare", lambda scene: [{"reference": t.line} for t in scene.takes]
    )
    assert (
        client.post("/api/compare", json=sample().model_dump()).json()["results"][1]["reference"]
        == "आप चाय लेंगे?"
    )


def test_missing_models(monkeypatch):
    def fail(scene):
        raise RuntimeError("Run python -m scenecheck.models")

    monkeypatch.setattr(engine, "compare", fail)
    assert client.post("/api/compare", json=sample().model_dump()).status_code == 503


def test_report_consistency():
    report = json.loads((ROOT / "reports/baseline.json").read_text(encoding="utf8"))
    expected = {
        (s["id"], label): t["line"]
        for s in cases()
        for label, t in zip("AB", s["scene"]["takes"], strict=True)
    }
    assert len(report["rows"]) == len(expected) == 18
    for r in report["rows"]:
        assert r["reference"] == expected.pop((r["id"], r["take"]))
        for reading in [r, r.get("prompted", r)]:
            m = metrics(r["reference"], reading["transcript"])
            assert all(reading[k] == v for k, v in m.items())
        assert r["seconds"] > 0 and "audio" not in r
    for lang, entry in report["summary"].items():
        assert summarize([r for r in report["rows"] if r["language"] == lang]) == entry


@pytest.mark.skipif(
    os.getenv("SCENECHECK_INTEGRATION") != "1", reason="requires local model weights"
)
@pytest.mark.parametrize("i", [0, 3, 6])
def test_live(i):
    result = client.post("/api/compare", json=sample(i).model_dump())
    assert result.status_code == 200
    for take in result.json()["results"]:
        assert base64.b64decode(take["audio"])[:4] == b"RIFF"
        assert take["seconds"] > 0 and len(take["peaks"]) == 80
        assert take["wer"] >= 0 and take["cer"] >= 0
