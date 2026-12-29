"""Local model execution. PCM audio exists in memory only."""

import base64
import io
import time
import wave
from threading import Lock

import numpy as np

from .evaluate import Scene, continuity, metrics
from .models import MANIFEST, MODELS, verify

VOICES = {m["file"].split("/")[0]: m["path"] for m in MANIFEST if m["path"].endswith(".onnx")}
PROMPTS = {
    "hi": "यह बातचीत हिन्दी भाषा में है। कृपया देवनागरी लिपि में लिखें।",
    "mr": "हा संवाद मराठी भाषेत आहे. कृपया देवनागरी लिपीत लिहा.",
}


class Engine:
    def __init__(self):
        self.lock = Lock()
        self.asr = None
        self.voices = {}

    def load(self, lang):
        if self.asr is None:
            verify()
            from faster_whisper import WhisperModel

            self.asr = WhisperModel(
                str(MODELS / "small"),
                device="cpu",
                compute_type="int8",
                cpu_threads=4,
                local_files_only=True,
            )
        if lang not in self.voices:
            from piper_tts import PiperVoice

            self.voices[lang] = PiperVoice.load(MODELS / VOICES[lang])

    def compare(self, scene: Scene, include_audio=True):
        with self.lock:
            self.load(scene.language)
            return [self.run(scene, t, include_audio) for t in scene.takes]

    def run(self, scene, take, include_audio):
        from piper_tts import SynthesisConfig

        buf = io.BytesIO()
        start = time.perf_counter()
        with wave.open(buf, "wb") as wav:
            self.voices[scene.language].synthesize_wav(
                take.line,
                wav,
                syn_config=SynthesisConfig(speaker_id=0, noise_scale=0.35, noise_w_scale=0.3),
            )
        mid = time.perf_counter()
        with wave.open(io.BytesIO(buf.getvalue()), "rb") as wav:
            seconds = wav.getnframes() / wav.getframerate()
            pcm = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(float) / 32768
        if seconds <= 0 or not np.any(pcm):
            raise RuntimeError("Empty synthesis")

        def decode(hint):
            buf.seek(0)
            chunks, _ = self.asr.transcribe(
                buf,
                language=scene.language,
                beam_size=3,
                temperature=0.0,
                initial_prompt=hint,
                condition_on_previous_text=False,
                without_timestamps=True,
                vad_filter=False,
            )
            return " ".join(x.text.strip() for x in chunks).strip()

        heard = decode(None)
        end = time.perf_counter()
        result = dict(
            reference=take.line,
            transcript=heard,
            voice=VOICES[scene.language],
            seconds=round(seconds, 3),
            synthesis_ms=round(1000 * (mid - start)),
            asr_ms=round(1000 * (end - mid)),
            synthesis_rtf=round((mid - start) / seconds, 3),
            continuity=continuity(scene, take),
            **metrics(take.line, heard),
        )
        if not include_audio and scene.language in PROMPTS:
            prompted = decode(PROMPTS[scene.language])
            result["prompted"] = dict(transcript=prompted, **metrics(take.line, prompted))
        if include_audio:
            result["audio"] = base64.b64encode(buf.getvalue()).decode()
            result["peaks"] = [
                round(float(np.max(np.abs(p))), 3) for p in np.array_split(pcm, 80) if len(p)
            ]
        return result
