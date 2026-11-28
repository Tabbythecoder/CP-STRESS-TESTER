"""FastAPI entrypoint serving the CP Stress-Tester API and static frontend."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.generator import (
    DEFAULT_GEMINI_MODEL,
    DataType,
    generate_ai_test_script,
    has_env_api_key,
    validate_bounds,
)
from app.runner import LanguageInput, detect_language, iter_stress_test

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
load_dotenv(dotenv_path=BASE_DIR / ".env", override=False)

app = FastAPI(title="CP Stress-Tester", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class DetectLangRequest(BaseModel):
    code: str


class GenerateScriptRequest(BaseModel):
    api_key: str = ""
    problem_description: str
    n_min: int = 1
    n_max: int = 20
    val_min: int = -100
    val_max: int = 100
    model: str = DEFAULT_GEMINI_MODEL


class StressTestRequest(BaseModel):
    brute_code: str
    solution_code: str
    brute_lang: LanguageInput = "auto"
    solution_lang: LanguageInput = "auto"
    num_tests: int = Field(default=50, ge=1, le=2000)
    time_limit_ms: int = Field(default=1000, ge=50, le=30000)
    generator_mode: Literal["rule", "ai"] = "rule"
    data_type: DataType = "array"
    n_min: int = 1
    n_max: int = 20
    val_min: int = -100
    val_max: int = 100
    problem_description: str = ""
    api_key: str = ""
    ai_script: str | None = None


def _prepare_ai_script(req: StressTestRequest) -> str | None:
    """Resolve or generate the Python test script when AI mode is selected."""
    if req.generator_mode != "ai":
        return None
    if req.ai_script and req.ai_script.strip():
        return req.ai_script
    return generate_ai_test_script(
        api_key=req.api_key,
        problem_description=req.problem_description,
        n_min=req.n_min,
        n_max=req.n_max,
        val_min=req.val_min,
        val_max=req.val_max,
    )


def _validate_request(req: StressTestRequest) -> None:
    if req.generator_mode == "rule":
        validate_bounds(req.data_type, req.n_min, req.n_max, req.val_min, req.val_max)


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    """Serve the single-page frontend."""
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/health")
def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}


@app.get("/api/ai-status")
def ai_status() -> dict[str, str | bool]:
    """Return whether backend .env has GEMINI_API_KEY configured (never exposing the key)."""
    return {
        "ai_ready": has_env_api_key(),
        "model": DEFAULT_GEMINI_MODEL,
    }


@app.post("/api/detect-language")
def api_detect_language(req: DetectLangRequest) -> dict[str, str]:
    """Auto-detect C++ or Python from source code."""
    return {"language": detect_language(req.code)}


@app.post("/api/generate-script")
def api_generate_script(req: GenerateScriptRequest) -> dict[str, str]:
    """Generate a Python testcase generator script via Gemini API."""
    try:
        script = generate_ai_test_script(
            api_key=req.api_key,
            problem_description=req.problem_description,
            n_min=req.n_min,
            n_max=req.n_max,
            val_min=req.val_min,
            val_max=req.val_max,
            model=req.model or DEFAULT_GEMINI_MODEL,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"script": script}


@app.post("/api/stress-test")
def api_stress_test(req: StressTestRequest) -> dict:
    """Execute stress test synchronously and return aggregated JSON results."""
    try:
        _validate_request(req)
        ai_script = _prepare_ai_script(req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    results = []
    summary = None
    compile_error = None
    generator_error = None
    meta = None

    for event in iter_stress_test(
        brute_code=req.brute_code,
        solution_code=req.solution_code,
        brute_lang=req.brute_lang,
        solution_lang=req.solution_lang,
        num_tests=req.num_tests,
        time_limit_ms=req.time_limit_ms,
        generator_mode=req.generator_mode,
        data_type=req.data_type,
        n_min=req.n_min,
        n_max=req.n_max,
        val_min=req.val_min,
        val_max=req.val_max,
        ai_script=ai_script,
    ):
        ev_type = event["type"]
        if ev_type == "meta":
            meta = event
        elif ev_type == "compile_error":
            compile_error = event
        elif ev_type == "generator_error":
            generator_error = event
        elif ev_type == "test_result":
            results.append(event)
        elif ev_type == "summary":
            summary = event

    return {
        "meta": meta,
        "compile_error": compile_error,
        "generator_error": generator_error,
        "results": results,
        "summary": summary,
        "ai_script": ai_script,
    }


@app.post("/api/stress-test/stream")
def api_stress_test_stream(req: StressTestRequest) -> StreamingResponse:
    """Stream stress test progress as NDJSON lines for live UI updates."""
    try:
        _validate_request(req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    def event_stream():
        ai_script: str | None = None
        if req.generator_mode == "ai":
            try:
                ai_script = _prepare_ai_script(req)
                yield json.dumps({"type": "ai_script", "script": ai_script}) + "\n"
            except Exception as exc:
                yield json.dumps({"type": "generator_error", "error": str(exc)}) + "\n"
                return

        for event in iter_stress_test(
            brute_code=req.brute_code,
            solution_code=req.solution_code,
            brute_lang=req.brute_lang,
            solution_lang=req.solution_lang,
            num_tests=req.num_tests,
            time_limit_ms=req.time_limit_ms,
            generator_mode=req.generator_mode,
            data_type=req.data_type,
            n_min=req.n_min,
            n_max=req.n_max,
            val_min=req.val_min,
            val_max=req.val_max,
            ai_script=ai_script,
        ):
            yield json.dumps(event) + "\n"

    return StreamingResponse(event_stream(), media_type="application/x-ndjson")
