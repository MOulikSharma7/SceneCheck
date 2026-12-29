# SceneCheck

[![Checks](https://github.com/MOulikSharma7/SceneCheck/actions/workflows/test.yml/badge.svg)](https://github.com/MOulikSharma7/SceneCheck/actions/workflows/test.yml)

A local dialogue editor for Hindi, Marathi and English. Compare two lines through actual speech synthesis, listen to both performances, inspect the transcription and record a decision.

**An old friend breaks a promise. Meera offers him tea.** Does she say **तुम चाय लोगे?** or **आप चाय लेंगे?** The second line switches to a more formal address. In this scene, that distance might be exactly what the writer intended.

SceneCheck flags the switch for a human editor. In a separate check, it can flag a character who knows the wedding venue an episode too soon.

[Read all 18 results](reports/baseline.json) · [Inspect the scripts](data/scenes.json) · [See the scoring code](scenecheck/evaluate.py)

## Run it locally

You need [uv](https://docs.astral.sh/uv/), Python 3.11–3.13 and a 64-bit environment supported by the native packages. The reference run used Windows x64 and Python 3.13. Allow about 690 MB for the models plus the Python environment. No API key, cloud inference or GPU is required.

```sh
git clone https://github.com/MOulikSharma7/SceneCheck.git
cd SceneCheck
uv sync --locked --python 3.13
uv run python -m scenecheck.models
uv run uvicorn scenecheck.api:app --host 127.0.0.1 --port 8754
```

Open [the lab](http://127.0.0.1:8754/) or [the interactive API](http://127.0.0.1:8754/docs). The installer fetches specific revisions from Hugging Face and verifies each file against [models.lock.json](models.lock.json). Rerunning it reuses verified files. After setup, inference runs offline.

1. Choose **The invitation** in Hindi. Edit either line and press **Generate & evaluate both takes**. The first call loads the models.
2. Listen to both clips. Inspect the transcript alongside the reference, then select **Keep A**, **Keep B** or **Retake**. Export the decision as JSON.
3. Choose **The wedding venue** and expand **Story facts & episode settings**. Change the episode from 4 to 5 and rerun. The early reveal disappears. When editing scripts, update their fact tags too.
4. Open **Compare the 18 transcripts** to inspect the saved benchmark independently of your edits.

## What runs on each request

```mermaid
flowchart LR
  A[Two scripted takes] --> B[Piper ONNX]
  B --> C[In-memory WAV]
  C --> D[Whisper Small INT8]
  D --> E[WER and CER]
  A --> E
  A --> F[Address and timeline rules]
  E --> G[Editor review]
  F --> G
  C --> G
  G --> H[JSON decision]
```

The [FastAPI endpoint](scenecheck/api.py) accepts two lines of up to 220 characters. One process caches the models and serializes inference to limit CPU contention. The server returns audio, waveform peaks, diagnostics and timings. Playback stays in the browser. Exported reviews exclude audio. This is a local prototype with no authentication. Keep the server bound to loopback.

**Timeline checks** use editor-provided fact IDs and the earliest episode in which the speaker learns each fact. An unlisted fact is marked unknown. The program does not extract facts automatically. **Address checks** use a small Hindi and Marathi pronoun list. English skips this check. The editor decides whether a change serves the scene.

## Does a script hint improve transcription?

Three original scenes × two takes × three languages. Each Hindi and Marathi clip was decoded twice with the same Whisper Small model and language code. The second pass added a language-specific Devanagari prompt without the reference line. English ran once as a control. The default pass gets no hint.

| Language | Takes | Default WER | With hint | Default CER | With hint | Synthesis RTF |
|---|---:|---:|---:|---:|---:|---:|
| Hindi | 6 | 42.9% | 45.7% | 14.6% | 17.1% | 0.083 |
| Marathi | 6 | 86.7% | 80.0% | 32.4% | 28.3% | 0.075 |
| English | 6 | 2.3% | — | 1.7% | — | 0.075 |

The hint helped Marathi on this run and hurt Hindi. Marathi transcripts still need substantial review. Six short utterances per language are too few to rank models or make claims about production accuracy. The voices, writing systems and scripts also differ across languages.

**How to interpret the numbers**

- Word error rate (WER) divides total word edits by reference words. Character error rate (CER) uses Unicode code points without spaces. Both use Levenshtein distance and can exceed 100% with insertions.
- Normalization uses NFC, case folding and punctuation removal while retaining Indic vowel signs. Numbers stay literal. Whisper's “6” for “six” accounts for the English word error.
- Real-time factor (RTF) divides synthesis time by generated audio duration. Lower is faster. Timings exclude model loading. ASR timings in the report cover the default pass only.
- These are round-trip measures. A discrepancy can originate in synthesis, transcription or text normalization. Listen before drawing conclusions about voice quality. There is no automatic score for emotion or narrative quality.

### Reproduce the experiment

```sh
uv run python -m scenecheck.benchmark
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

The benchmark writes `.runs/latest.json`. Supply a file path as the last argument to save elsewhere. Piper can vary across runs, so compare the two decodes of each shared recording within a run. The checked-in report records the package versions, individual edits, transcripts and timings. Model binaries and generated recordings are excluded.

Set `SCENECHECK_INTEGRATION=1` before running pytest to include three live model tests. For example, in PowerShell run `$env:SCENECHECK_INTEGRATION="1"` followed by `uv run pytest -q`. GitHub Actions runs the lightweight suite, validates the saved report and checks JavaScript syntax without downloading weights.

## Models and attribution

The project uses [Piper](https://github.com/OHF-Voice/piper1-gpl) and [faster-whisper](https://github.com/SYSTRAN/faster-whisper) with [Whisper Small](https://huggingface.co/Systran/faster-whisper-small). Review each voice card and its source dataset terms before reuse, especially for commercial projects. The Hindi card lists a noncommercial dataset license.

- [Hindi · Priyamvada](https://huggingface.co/rhasspy/piper-voices/blob/b35e8d70c72a6e090b48d2886a80bce91d8a9593/hi/hi_IN/priyamvada/medium/MODEL_CARD)
- [Marathi · Google, speaker 0](https://huggingface.co/rhasspy/piper-voices/blob/b35e8d70c72a6e090b48d2886a80bce91d8a9593/mr/mr_IN/google/medium/MODEL_CARD)
- [English · Lessac](https://huggingface.co/rhasspy/piper-voices/blob/b35e8d70c72a6e090b48d2886a80bce91d8a9593/en/en_US/lessac/medium/MODEL_CARD)

This project was developed with AI coding assistance. The examples are fictional. No native-speaker panel or listener study has been conducted.
