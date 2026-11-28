"""Test case generators (Rule-based and Gemini AI-powered) for CP Stress-Tester."""

from __future__ import annotations

import os
import random
import re
import subprocess
import sys
from pathlib import Path
from typing import Literal

import httpx
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH, override=False)

DataType = Literal["array", "matrix", "string", "tree", "graph"]

DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-2.5-flash"


def has_env_api_key() -> bool:
    """Return True if GEMINI_API_KEY is configured in environment or .env."""
    load_dotenv(dotenv_path=ENV_PATH, override=False)
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def resolve_gemini_api_key(api_key: str = "") -> str:
    """Resolve Gemini API key from explicit input first, then backend .env."""
    cleaned = api_key.strip()
    if cleaned:
        return cleaned
    load_dotenv(dotenv_path=ENV_PATH, override=False)
    return os.getenv("GEMINI_API_KEY", "").strip()


def validate_bounds(
    data_type: DataType,
    n_min: int,
    n_max: int,
    val_min: int,
    val_max: int,
) -> None:
    """Validate numeric bounds for rule-based generation."""
    if n_min > n_max:
        raise ValueError(f"N_min ({n_min}) không được lớn hơn N_max ({n_max}).")
    if val_min > val_max:
        raise ValueError(f"Val_min ({val_min}) không được lớn hơn Val_max ({val_max}).")
    if data_type in ("tree", "graph", "matrix") and n_min < 1:
        raise ValueError(f"Kiểu '{data_type}' yêu cầu N_min >= 1.")
    if data_type in ("array", "string") and n_min < 0:
        raise ValueError(f"Kiểu '{data_type}' yêu cầu N_min >= 0.")
    if n_max > 200_000:
        raise ValueError("N_max quá lớn cho stress-test local (tối đa 200,000).")


def generate_rule_based_test(
    data_type: DataType,
    n_min: int,
    n_max: int,
    val_min: int,
    val_max: int,
) -> str:
    """Generate a single formatted competitive programming test input."""
    validate_bounds(data_type, n_min, n_max, val_min, val_max)

    if data_type == "array":
        n = random.randint(n_min, n_max)
        arr = [str(random.randint(val_min, val_max)) for _ in range(n)]
        return f"{n}\n{' '.join(arr)}\n"

    if data_type == "matrix":
        rows = random.randint(n_min, n_max)
        cols = random.randint(n_min, n_max)
        lines = [f"{rows} {cols}"]
        for _ in range(rows):
            row = [str(random.randint(val_min, val_max)) for _ in range(cols)]
            lines.append(" ".join(row))
        return "\n".join(lines) + "\n"

    if data_type == "string":
        n = random.randint(n_min, n_max)
        alphabet = "abcdefghijklmnopqrstuvwxyz"
        s = "".join(random.choice(alphabet) for _ in range(n))
        return f"{n}\n{s}\n"

    if data_type == "tree":
        n = random.randint(n_min, n_max)
        nodes = list(range(1, n + 1))
        random.shuffle(nodes)
        edges: list[tuple[int, int]] = []
        for i in range(1, n):
            parent = nodes[random.randint(0, i - 1)]
            child = nodes[i]
            edges.append((parent, child) if random.random() < 0.5 else (child, parent))
        random.shuffle(edges)
        lines = [str(n)] + [f"{u} {v}" for u, v in edges]
        return "\n".join(lines) + "\n"

    if data_type == "graph":
        n = random.randint(n_min, n_max)
        max_edges = n * (n - 1) // 2
        min_edges = min(max_edges, max(0, n - 1))
        upper_edges = min(max_edges, max(min_edges, 2 * n))
        m = random.randint(min_edges, upper_edges) if upper_edges > 0 else 0

        edge_set: set[tuple[int, int]] = set()
        if n <= 150 and m > max_edges // 2:
            all_pairs = [(u, v) for u in range(1, n + 1) for v in range(u + 1, n + 1)]
            chosen = random.sample(all_pairs, m)
            edge_set.update(chosen)
        else:
            # Build a random spanning tree first when m >= n - 1 to keep graph connected
            if m >= n - 1 and n >= 2:
                nodes = list(range(1, n + 1))
                random.shuffle(nodes)
                for i in range(1, n):
                    u, v = nodes[i], nodes[random.randint(0, i - 1)]
                    edge_set.add((min(u, v), max(u, v)))
            while len(edge_set) < m:
                u = random.randint(1, n)
                v = random.randint(1, n)
                if u != v:
                    edge_set.add((min(u, v), max(u, v)))

        edges_out = [
            (u, v) if random.random() < 0.5 else (v, u) for u, v in edge_set
        ]
        random.shuffle(edges_out)
        lines = [f"{n} {m}"] + [f"{u} {v}" for u, v in edges_out]
        return "\n".join(lines) + "\n"

    raise ValueError(f"Kiểu dữ liệu không hợp lệ: {data_type}")


def _extract_python_code(raw_text: str) -> str:
    """Strip markdown fences if Gemini wrapped the generated script."""
    fenced = re.search(r"```(?:python|py)?\s*\n(.*?)```", raw_text, re.DOTALL | re.IGNORECASE)
    if fenced:
        return fenced.group(1).strip() + "\n"
    return raw_text.strip() + "\n"


def generate_ai_test_script(
    api_key: str = "",
    problem_description: str = "",
    n_min: int = 1,
    n_max: int = 20,
    val_min: int = -100,
    val_max: int = 100,
    model: str = DEFAULT_GEMINI_MODEL,
) -> str:
    """Call Gemini REST API to generate a standalone Python 3 testcase generator script."""
    cleaned_key = resolve_gemini_api_key(api_key)
    if not cleaned_key:
        raise ValueError(
            "Chưa có Gemini API Key. Hãy thêm GEMINI_API_KEY vào tệp .env hoặc nhập trong Cài đặt."
        )

    desc = problem_description.strip()
    if not desc:
        raise ValueError("Vui lòng nhập Mô tả Input / Giới hạn đề bài cho chế độ AI Generator.")

    prompt = (
        "You are an expert Competitive Programming test generator.\n"
        "Write a standalone Python 3 script that prints EXACTLY ONE valid random test case to stdout when executed.\n"
        "Requirements:\n"
        "1. Use only Python standard library modules (`random`, `sys`, `math`, `string`, etc.).\n"
        "2. Do NOT read from stdin (`input()`), do NOT write files, and do NOT print explanations.\n"
        "3. Follow the exact input format and constraints described below.\n"
        "4. Return ONLY raw Python code (no markdown commentary outside code).\n\n"
        f"Suggested numeric bounds (use if relevant to the problem): "
        f"N in [{n_min}, {n_max}], values in [{val_min}, {val_max}].\n\n"
        f"Problem Input Description & Constraints:\n{desc}\n"
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": cleaned_key,
    }
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4},
    }

    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, headers=headers, json=payload)
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Lỗi kết nối tới Gemini API: {exc}") from exc

    if resp.status_code != 200:
        try:
            detail = resp.json().get("error", {}).get("message", resp.text)
        except Exception:
            detail = resp.text
        raise RuntimeError(f"Gemini API trả về lỗi ({resp.status_code}): {detail}")

    data = resp.json()
    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini API không trả về nội dung nào.")

    parts = candidates[0].get("content", {}).get("parts") or []
    text = "".join(part.get("text", "") for part in parts)
    script = _extract_python_code(text)

    try:
        compile(script, "<ai_generator>", "exec")
    except SyntaxError as exc:
        raise RuntimeError(f"Script Python do AI sinh ra bị lỗi cú pháp: {exc}") from exc

    return script


def run_ai_generator_script(script_path: str, cwd: str, timeout_sec: float = 3.0) -> str:
    """Execute the AI-generated Python generator script once to obtain a test input."""
    try:
        proc = subprocess.run(
            [sys.executable, script_path],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            env={**os.environ, "PYTHONUNBUFFERED": "1"},
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Script sinh test AI vượt quá thời gian ({timeout_sec}s).") from exc

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or f"Exit code {proc.returncode}").strip()
        raise RuntimeError(f"Script sinh test AI gặp lỗi khi chạy:\n{err}")

    if not proc.stdout.strip():
        raise RuntimeError("Script sinh test AI không in ra dữ liệu nào.")

    return proc.stdout if proc.stdout.endswith("\n") else proc.stdout + "\n"
