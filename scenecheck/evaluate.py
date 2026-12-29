"""Script continuity rules and Unicode-aware speech fidelity metrics."""

import unicodedata as ud
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Language = Literal["en", "hi", "mr"]
FORMS = {
    "hi": {"आप": "formal", "तुम": "familiar", "तू": "intimate"},
    "mr": {"तुम्ही": "formal", "तू": "familiar"},
}


class Take(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    line: str = Field(min_length=1, max_length=220)
    facts: list[str] = Field(default_factory=list, max_length=16)


class Scene(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    language: Language
    episode: int = Field(ge=1, le=9999)
    usual: str = Field(default="", max_length=12)
    known: dict[str, int] = Field(default_factory=dict, max_length=32)
    takes: list[Take] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def check(self):
        if self.usual and self.usual not in FORMS.get(self.language, {}):
            raise ValueError("Unsupported form of address for this language")
        for k, v in self.known.items():
            if v < 1 or not k.strip():
                raise ValueError("Use named facts and positive episodes")
        for t in self.takes:
            if not words(t.line) or not any(c.isalnum() for c in t.line):
                raise ValueError("Dialogue must contain letters or digits")
            if any(not k.strip() or len(k) > 80 for k in t.facts):
                raise ValueError("Invalid fact ID")
        return self


def words(text):
    """Preserve combining marks, especially vowel signs in Indic scripts."""
    text = ud.normalize("NFC", text.casefold())
    clean = "".join(
        c if ud.category(c)[0] in "LMN" else " " for c in text if c not in "\u200c\u200d’'"
    )
    return clean.split()


def continuity(scene, take):
    future = [k for k in take.facts if scene.known.get(k, 0) > scene.episode]
    unknown = [k for k in take.facts if k not in scene.known]
    forms = [w for w in words(take.line) if w in FORMS.get(scene.language, {})]
    shift = any(w != scene.usual for w in forms) if forms and scene.usual else None
    return {"future": future, "unknown": unknown, "forms": forms, "shift": shift}


def distance(ref, hyp):
    prev = list(range(len(hyp) + 1))
    for i, x in enumerate(ref, 1):
        row = [i]
        for j, y in enumerate(hyp, 1):
            row.append(min(prev[j] + 1, row[-1] + 1, prev[j - 1] + (x != y)))
        prev = row
    return prev[-1]


def metrics(text, heard):
    ref, hyp = words(text), words(heard)
    a, b = "".join(ref), "".join(hyp)
    if not a:
        raise ValueError("Empty normalized reference")
    we, ce = distance(ref, hyp), distance(a, b)
    return {
        "word_edits": we,
        "words": len(ref),
        "wer": round(we / len(ref), 4),
        "char_edits": ce,
        "chars": len(a),
        "cer": round(ce / len(a), 4),
    }
