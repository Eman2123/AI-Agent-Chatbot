import subprocess
import tempfile
import os
import re


BANNED_IMPORTS = [
    "os.system", "subprocess", "shutil.rmtree",
    "__import__", "eval(", "exec(",
    "open('/etc", "open('/sys", "open('/proc",
]

TIMEOUT = 10  # seconds


def execute_code(code: str, language: str = "python") -> dict:
    """
    Code safely execute karein.
    
    Returns:
        dict: { success, output, error, language }
    """

    if not code or not code.strip():
        return {"success": False, "output": "", "error": "No code provided", "language": language}

    # ── Security check ──
    for banned in BANNED_IMPORTS:
        if banned in code:
            return {
                "success" : False,
                "output"  : "",
                "error"   : f"⚠️ Security: '{banned}' is not allowed for safety reasons.",
                "language": language
            }

    if language.lower() == "python":
        return _run_python(code)
    elif language.lower() in ["javascript", "js", "node"]:
        return _run_javascript(code)
    else:
        return {"success": False, "output": "", "error": f"Language '{language}' execution not supported yet.", "language": language}


def _run_python(code: str) -> dict:
    """Python code execute karein."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write(code)
        tmp_path = f.name

    try:
        result = subprocess.run(
            ["python3", tmp_path],
            capture_output = True,
            text           = True,
            timeout        = TIMEOUT,
        )
        return {
            "success" : result.returncode == 0,
            "output"  : result.stdout[:2000] if result.stdout else "",
            "error"   : result.stderr[:500]  if result.stderr else "",
            "language": "python"
        }
    except subprocess.TimeoutExpired:
        return {"success": False, "output": "", "error": f"⏱️ Timeout: Code ran more than {TIMEOUT}s", "language": "python"}
    except Exception as e:
        return {"success": False, "output": "", "error": str(e), "language": "python"}
    finally:
        os.unlink(tmp_path)


def _run_javascript(code: str) -> dict:
    """Node.js code execute karein (if available)."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".js", delete=False) as f:
        f.write(code)
        tmp_path = f.name

    try:
        result = subprocess.run(
            ["node", tmp_path],
            capture_output = True,
            text           = True,
            timeout        = TIMEOUT,
        )
        return {
            "success" : result.returncode == 0,
            "output"  : result.stdout[:2000] if result.stdout else "",
            "error"   : result.stderr[:500]  if result.stderr else "",
            "language": "javascript"
        }
    except FileNotFoundError:
        return {"success": False, "output": "", "error": "Node.js not installed.", "language": "javascript"}
    except subprocess.TimeoutExpired:
        return {"success": False, "output": "", "error": f"⏱️ Timeout", "language": "javascript"}
    finally:
        os.unlink(tmp_path)


def extract_language(code_block: str) -> tuple:
    """Detect language from markdown code block."""
    match = re.match(r"```(\w+)\n(.*?)```", code_block, re.DOTALL)
    if match:
        return match.group(1), match.group(2)
    return "python", code_block
