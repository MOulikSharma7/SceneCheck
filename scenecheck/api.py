"""Loopback-only review server. No history, uploads, or remote services."""

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .benchmark import cases
from .evaluate import Scene
from .inference import Engine
from .models import ROOT

app = FastAPI(title="SceneCheck", version="0.1.0")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
engine = Engine()
app.mount("/static", StaticFiles(directory=ROOT / "web"), name="static")


@app.get("/")
def home():
    return FileResponse(ROOT / "web/index.html")


@app.get("/api/scenes")
def scenes():
    return cases()


@app.get("/api/report")
def report():
    return FileResponse(ROOT / "reports/baseline.json")


@app.post("/api/compare")
def compare(scene: Scene):
    try:
        return {"language": scene.language, "results": engine.compare(scene)}
    except RuntimeError as e:
        if "scenecheck.models" in str(e):
            raise HTTPException(503, detail=str(e)) from e
        raise HTTPException(500, detail="Inference failed. Check the model files and input.") from e
