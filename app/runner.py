"""Language detection, compilation, isolated execution, and stress-test runner."""

from __future__ import annotations

import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from typing import Any, Iterator, Literal

from app.generator import (
    DataType,
    generate_rule_based_test,
    run_ai_generator_script,
)

Language = Literal["cpp", "python"]
LanguageInput = Literal["auto", "cpp", "python"]

_CPP_PATTERNS = [
    re.compile(r"^\s*#\s*include\b", re.MULTILINE),
    re.compile(r"\busing\s+namespace\s+std\b"),
    re.compile(r"\bstd::"),
    re.compile(r"\bint\s+main\s*\("),
    re.compile(r"\b(?:cin|cout|cerr)\s*(?:>>|<<)"),
    re.compile(r"\b(?:scanf|printf)\s*\("),
    re.compile(r"\bbits/stdc\+\+\.h\b"),
    re.compile(r"\b(?:vector|map|set|unordered_map|pair|long\s+long)\b"),
]

_PY_PATTERNS = [
    re.compile(r"^\s*def\s+\w+\s*\(", re.MULTILINE),
    re.compile(r"^\s*import\s+\w+", re.MULTILINE),
    re.compile(r"^\s*from\s+\w+\s+import\b", re.MULTILINE),
    re.compile(r"\bprint\s*\("),
    re.compile(r"\binput\s*\("),
    re.compile(r"^\s*elif\b", re.MULTILINE),
    re.compile(r"\bif\s+__name__\s*==\s*['\"]__main__['\"]"),
    re.compile(r"\bsys\.stdin\b"),
]


@dataclass
class ExecResult:
    status: Literal["OK", "TLE", "RTE"]
    stdout: str
    time_ms: float
    error: str = ""


def detect_language(code: str) -> Language:
    """Heuristically detect whether code is C++ or Python."""
    cpp_score = sum(len(pat.findall(code)) for pat in _CPP_PATTERNS)
    py_score = sum(len(pat.findall(code)) for pat in _PY_PATTERNS)

    if cpp_score > py_score:
        return "cpp"
    if py_score > cpp_score:
        return "python"

    # Tie-breaker: semicolons and braces strongly suggest C++
    if "{" in code and "}" in code and ";" in code:
        return "cpp"
    return "python"


def _resolve_language(code: str, choice: LanguageInput) -> Language:
    return detect_language(code) if choice == "auto" else choice


def _compile_source(
    code: str,
    lang: Language,
    filename_stem: str,
    tmpdir: str,
) -> tuple[list[str] | None, str | None]:
    """Write source to tmpdir and compile/syntax-check it."""
    if lang == "cpp":
        src_path = os.path.join(tmpdir, f"{filename_stem}.cpp")
        bin_path = os.path.join(tmpdir, filename_stem)
        with open(src_path, "w", encoding="utf-8") as f:
            f.write(code)
        proc = subprocess.run(
            ["g++", "-O2", "-std=c++20", src_path, "-o", bin_path],
            cwd=tmpdir,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            err_msg = (proc.stderr or proc.stdout or "Compilation failed").strip()
            return None, err_msg
        return [bin_path], None

    src_path = os.path.join(tmpdir, f"{filename_stem}.py")
    with open(src_path, "w", encoding="utf-8") as f:
        f.write(code)
    proc = subprocess.run(
        [sys.executable, "-m", "py_compile", src_path],
        cwd=tmpdir,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        err_msg = (proc.stderr or proc.stdout or "Python syntax error").strip()
        return None, err_msg
    return [sys.executable, src_path], None


def _format_runtime_error(returncode: int, stderr: str) -> str:
    """Format a readable runtime error message from exit code/signal and stderr."""
    detail_parts: list[str] = []
    if returncode < 0:
        sig_num = -returncode
        try:
            sig_name = signal.Signals(sig_num).name
        except ValueError:
            sig_name = f"SIG{sig_num}"
        hints = {
            "SIGSEGV": "Segmentation fault (truy cập bộ nhớ không hợp lệ / tràn mảng)",
            "SIGFPE": "Floating point exception (chia cho 0 / tràn số)",
            "SIGABRT": "Aborted (assertion failed / lỗi bộ nhớ)",
            "SIGKILL": "Killed (vượt giới hạn tài nguyên hệ thống)",
        }
        hint = hints.get(sig_name, sig_name)
        detail_parts.append(f"Tín hiệu {sig_name}: {hint}")
    else:
        detail_parts.append(f"Exit code {returncode}")

    cleaned_stderr = stderr.strip()
    if cleaned_stderr:
        lines = cleaned_stderr.splitlines()
        snippet = "\n".join(lines[-8:])
        detail_parts.append(snippet)

    return " — ".join(detail_parts)


def _kill_process_group(proc: subprocess.Popen[str]) -> None:
    """Terminate the entire process group of a timed-out subprocess."""
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except ProcessLookupError:
        pass
    except Exception:
        proc.kill()


def _execute_program(
    cmd: list[str],
    stdin_data: str,
    timeout_ms: int,
    cwd: str,
) -> ExecResult:
    """Run a compiled binary or Python script in isolation and measure runtime."""
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=cwd,
        start_new_session=True,
    )
    start = time.perf_counter()
    try:
        stdout, stderr = proc.communicate(
            input=stdin_data,
            timeout=max(0.05, timeout_ms / 1000.0),
        )
    except subprocess.TimeoutExpired:
        _kill_process_group(proc)
        try:
            proc.communicate(timeout=1.0)
        except Exception:
            pass
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return ExecResult(
            status="TLE",
            stdout="",
            time_ms=max(float(timeout_ms), elapsed_ms),
            error=f"Vượt quá giới hạn thời gian ({timeout_ms} ms)",
        )

    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
    if proc.returncode != 0:
        return ExecResult(
            status="RTE",
            stdout=stdout or "",
            time_ms=elapsed_ms,
            error=_format_runtime_error(proc.returncode, stderr or ""),
        )

    return ExecResult(status="OK", stdout=stdout or "", time_ms=elapsed_ms)


def normalize_output(text: str) -> list[str]:
    """Normalize output by stripping trailing whitespace on every line and trailing blank lines."""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return lines


def _first_mismatch_detail(expected_lines: list[str], actual_lines: list[str]) -> str:
    """Return a concise description of the first differing line."""
    max_len = max(len(expected_lines), len(actual_lines))
    for idx in range(max_len):
        exp = expected_lines[idx] if idx < len(expected_lines) else "<EOF>"
        act = actual_lines[idx] if idx < len(actual_lines) else "<EOF>"
        if exp != act:
            if len(exp) > 48:
                exp = exp[:45] + "..."
            if len(act) > 48:
                act = act[:45] + "..."
            return f"Sai khác tại dòng {idx + 1}: Expected '{exp}', Actual '{act}'"
    return "Output không khớp"


def iter_stress_test(
    brute_code: str,
    solution_code: str,
    brute_lang: LanguageInput = "auto",
    solution_lang: LanguageInput = "auto",
    num_tests: int = 50,
    time_limit_ms: int = 1000,
    generator_mode: Literal["rule", "ai"] = "rule",
    data_type: DataType = "array",
    n_min: int = 1,
    n_max: int = 20,
    val_min: int = -100,
    val_max: int = 100,
    ai_script: str | None = None,
) -> Iterator[dict[str, Any]]:
    """Run full compile + stress-test pipeline, yielding structured progress events."""
    if not brute_code.strip():
        yield {
            "type": "compile_error",
            "failed_file": "Brute Force",
            "language": brute_lang,
            "error": "Code Brute Force đang để trống.",
        }
        return
    if not solution_code.strip():
        yield {
            "type": "compile_error",
            "failed_file": "Solution",
            "language": solution_lang,
            "error": "Code Solution đang để trống.",
        }
        return

    resolved_brute_lang = _resolve_language(brute_code, brute_lang)
    resolved_sol_lang = _resolve_language(solution_code, solution_lang)

    yield {
        "type": "meta",
        "brute_lang": resolved_brute_lang,
        "solution_lang": resolved_sol_lang,
        "total": num_tests,
    }

    with tempfile.TemporaryDirectory(prefix="cp_stress_") as tmpdir:
        brute_cmd, brute_err = _compile_source(
            brute_code, resolved_brute_lang, "brute_force", tmpdir
        )
        if brute_err or brute_cmd is None:
            yield {
                "type": "compile_error",
                "failed_file": "Brute Force",
                "language": resolved_brute_lang,
                "error": brute_err or "Unknown compile error",
            }
            return

        sol_cmd, sol_err = _compile_source(
            solution_code, resolved_sol_lang, "solution", tmpdir
        )
        if sol_err or sol_cmd is None:
            yield {
                "type": "compile_error",
                "failed_file": "Solution",
                "language": resolved_sol_lang,
                "error": sol_err or "Unknown compile error",
            }
            return

        ai_script_path: str | None = None
        if generator_mode == "ai":
            if not ai_script or not ai_script.strip():
                yield {
                    "type": "generator_error",
                    "error": "Chưa có script sinh test từ AI.",
                }
                return
            ai_script_path = os.path.join(tmpdir, "ai_generator.py")
            with open(ai_script_path, "w", encoding="utf-8") as f:
                f.write(ai_script)

        # Give brute force a slightly larger safety cap so slow O(N^2) doesn't false-TLE
        brute_timeout_ms = max(time_limit_ms * 3, 5000)

        passed = 0
        failed = 0
        max_time_ms = 0.0

        for test_idx in range(1, num_tests + 1):
            try:
                if generator_mode == "ai" and ai_script_path:
                    test_input = run_ai_generator_script(ai_script_path, cwd=tmpdir)
                else:
                    test_input = generate_rule_based_test(
                        data_type=data_type,
                        n_min=n_min,
                        n_max=n_max,
                        val_min=val_min,
                        val_max=val_max,
                    )
            except Exception as exc:
                yield {"type": "generator_error", "error": str(exc)}
                return

            bf_res = _execute_program(
                brute_cmd, test_input, timeout_ms=brute_timeout_ms, cwd=tmpdir
            )
            sol_res = _execute_program(
                sol_cmd, test_input, timeout_ms=time_limit_ms, cwd=tmpdir
            )

            max_time_ms = max(max_time_ms, sol_res.time_ms)

            expected_out = bf_res.stdout
            actual_out = sol_res.stdout

            if sol_res.status == "TLE":
                status = "TLE"
                error_detail = sol_res.error
            elif sol_res.status == "RTE":
                status = "RTE"
                error_detail = sol_res.error
            elif bf_res.status != "OK":
                status = bf_res.status
                error_detail = f"[Brute Force {bf_res.status}] {bf_res.error}"
            else:
                exp_norm = normalize_output(expected_out)
                act_norm = normalize_output(actual_out)
                if exp_norm == act_norm:
                    status = "AC"
                    error_detail = ""
                else:
                    status = "WA"
                    error_detail = _first_mismatch_detail(exp_norm, act_norm)

            if status == "AC":
                passed += 1
            else:
                failed += 1

            event: dict[str, Any] = {
                "type": "test_result",
                "test_id": test_idx,
                "status": status,
                "time_ms": sol_res.time_ms,
                "error_detail": error_detail,
            }
            if status != "AC":
                event["input"] = test_input
                event["expected"] = expected_out
                event["actual"] = (
                    actual_out if sol_res.status == "OK" else f"[{status}] {sol_res.error}"
                )

            yield event

        yield {
            "type": "summary",
            "total": num_tests,
            "passed": passed,
            "failed": failed,
            "max_time_ms": round(max_time_ms, 2),
            "brute_lang": resolved_brute_lang,
            "solution_lang": resolved_sol_lang,
        }
