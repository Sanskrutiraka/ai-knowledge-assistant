#!/usr/bin/env python3
"""
Environment and Dependency Verification Script.

Cross-platform script that verifies:
1. Tool versions: Python, pip, Node, npm, Git, Docker (optional), EAS CLI.
2. Environment variables: Checks all variables listed in .env.example are set in .env or os.environ
   (WITHOUT printing any secret values).
3. Database connectivity: Probes PostgreSQL / Supabase with a lightweight query.
4. Gemini API connectivity: Performs a minimal 1-token model call with GEMINI_API_KEY.
5. Actionable, friendly install hints if anything is missing.

Exits non-zero if any required check fails.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Tuple

# Try loading .env from root directory if python-dotenv is present or parse manually
ROOT_DIR = Path(__file__).resolve().parent.parent
DOTENV_PATH = ROOT_DIR / ".env"
DOTENV_EXAMPLE_PATH = ROOT_DIR / ".env.example"


def parse_env_file(path: Path) -> dict[str, str]:
    """Parse key=value pairs from an env file without external dependencies."""
    env_vars: dict[str, str] = {}
    if not path.is_file():
        return env_vars
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip("'\"")
                env_vars[k] = v
    return env_vars


def run_cmd(args: List[str]) -> Tuple[int, str]:
    """Run a CLI command and return exit code and stripped stdout/stderr."""
    try:
        proc = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=10,
            check=False,
        )
        return proc.returncode, proc.stdout.strip()
    except (FileNotFoundError, subprocess.SubprocessError) as err:
        return 1, str(err)


class CheckReporter:
    def __init__(self) -> None:
        self.failed_required = 0
        self.warnings = 0

    def ok(self, label: str, detail: str = "") -> None:
        msg = f"[OK] {label}"
        if detail:
            msg += f" -> {detail}"
        print(msg)

    def warn(self, label: str, detail: str = "", hint: str = "") -> None:
        self.warnings += 1
        print(f"[OPTIONAL / WARN] {label}: {detail}")
        if hint:
            print(f"       -> Hint: {hint}")

    def fail(self, label: str, detail: str = "", hint: str = "") -> None:
        self.failed_required += 1
        print(f"[FAIL] {label}: {detail}")
        if hint:
            print(f"       -> Fix: {hint}")


def check_tool_versions(reporter: CheckReporter) -> None:
    print("\n--- 1. Checking Tooling & Runtime Versions ---")

    # Python version
    py_ver = sys.version.split()[0]
    major, minor = sys.version_info.major, sys.version_info.minor
    if major >= 3 and minor >= 11:
        reporter.ok("Python", f"{py_ver} (>= 3.11)")
    else:
        reporter.fail(
            "Python",
            f"{py_ver} (must be >= 3.11)",
            "Install Python 3.11+ from https://www.python.org/downloads/",
        )

    # pip
    code, out = run_cmd([sys.executable, "-m", "pip", "--version"])
    if code == 0:
        ver_str = out.split()[1] if len(out.split()) > 1 else out
        reporter.ok("pip", ver_str)
    else:
        reporter.fail("pip", "pip not available", "Run: python -m ensurepip --upgrade")

    # Node.js
    if shutil.which("node"):
        code, out = run_cmd(["node", "--version"])
        if code == 0:
            reporter.ok("Node.js", out)
        else:
            reporter.fail("Node.js", "Error running node --version", "Reinstall Node.js")
    else:
        reporter.fail("Node.js", "Not installed", "Install Node.js 18+ from https://nodejs.org/")

    # npm
    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
    if shutil.which("npm") or shutil.which(npm_cmd):
        code, out = run_cmd([npm_cmd, "--version"])
        if code == 0:
            reporter.ok("npm", out)
        else:
            reporter.fail("npm", "Error running npm", "Reinstall npm with Node.js")
    else:
        reporter.fail("npm", "Not installed", "Install Node.js / npm from https://nodejs.org/")

    # Git
    if shutil.which("git"):
        code, out = run_cmd(["git", "--version"])
        if code == 0:
            reporter.ok("Git", out)
        else:
            reporter.fail("Git", "Error running git", "Check Git installation")
    else:
        reporter.fail("Git", "Not installed", "Install Git from https://git-scm.com/downloads")

    # EAS CLI
    eas_cmd = "eas.cmd" if os.name == "nt" else "eas"
    if shutil.which("eas") or shutil.which(eas_cmd):
        code, out = run_cmd([eas_cmd, "--version"])
        if code == 0:
            reporter.ok("EAS CLI", out)
        else:
            reporter.warn("EAS CLI", "Error checking eas version", "Run: npm install -g eas-cli")
    else:
        reporter.warn(
            "EAS CLI",
            "Not found in PATH (needed for mobile APK cloud build)",
            "Install globally: npm install -g eas-cli",
        )

    # Docker (Optional per requirements)
    if shutil.which("docker"):
        code, out = run_cmd(["docker", "--version"])
        first_line = out.splitlines()[-1] if out else ""
        if code == 0:
            # Check daemon
            d_code, _ = run_cmd(["docker", "info"])
            if d_code == 0:
                reporter.ok("Docker", f"{first_line} (daemon running)")
            else:
                reporter.warn(
                    "Docker",
                    f"{first_line} (daemon not running)",
                    "Start Docker Desktop if you wish to run/build local containers.",
                )
        else:
            reporter.warn("Docker", "Command error", "Check Docker Desktop install.")
    else:
        reporter.warn(
            "Docker",
            "Not found (optional for local dev; required only for local container builds)",
            "Install Docker Desktop from https://www.docker.com/products/docker-desktop/",
        )


def check_environment_variables(reporter: CheckReporter) -> dict[str, str]:
    print("\n--- 2. Checking Environment Variables ---")

    local_env = parse_env_file(DOTENV_PATH)
    example_env = parse_env_file(DOTENV_EXAMPLE_PATH)

    combined_env = {**os.environ, **local_env}

    if not DOTENV_PATH.is_file():
        reporter.warn(
            ".env file",
            "No .env file found at project root. Relying solely on system environment.",
            "Copy .env.example to .env and fill in required values.",
        )
    else:
        reporter.ok(".env file", "Found .env at project root")

    missing_keys = []
    for key in example_env:
        val = combined_env.get(key)
        if not val or val.strip() == "":
            missing_keys.append(key)
        else:
            reporter.ok(f"Var: {key}", "Set (value masked)")

    if missing_keys:
        reporter.fail(
            "Missing Environment Variables",
            f"The following variables in .env.example are unset: {', '.join(missing_keys)}",
            "Add the missing keys to your .env file or export them in your shell.",
        )

    return combined_env


def check_database_connection(reporter: CheckReporter, env: dict[str, str]) -> None:
    print("\n--- 3. Checking Database Reachability ---")
    db_url = env.get("DATABASE_URL")
    if not db_url:
        reporter.fail("Database", "DATABASE_URL is not set", "Set DATABASE_URL in .env")
        return

    try:
        import asyncio
        import asyncpg

        async def _test_conn() -> None:
            conn = await asyncpg.connect(db_url, timeout=5.0)
            try:
                row = await conn.fetchrow("SELECT 1 AS alive;")
                if row and row["alive"] == 1:
                    pass
                else:
                    raise ValueError("Unexpected query result")
            finally:
                await conn.close()

        asyncio.run(_test_conn())
        reporter.ok("Database (Postgres/Supabase)", "Connection succeeded; SELECT 1 returned alive")
    except ImportError:
        reporter.fail(
            "Database Driver",
            "asyncpg is not installed in current Python environment",
            "Run: pip install -r backend/requirements.txt",
        )
    except Exception as exc:
        reporter.fail(
            "Database Connection",
            f"Failed to connect: {exc}",
            "Verify your Supabase connection string, network access, and password.",
        )


def check_gemini_api(reporter: CheckReporter, env: dict[str, str]) -> None:
    print("\n--- 4. Checking Gemini API Connectivity ---")
    gemini_key = env.get("GEMINI_API_KEY")
    if not gemini_key:
        reporter.fail("Gemini API", "GEMINI_API_KEY is not set", "Set GEMINI_API_KEY in .env")
        return

    model_name = env.get("LLM_MODEL", "gemini-3.5-flash-lite")

    try:
        from google import genai

        client = genai.Client(api_key=gemini_key)
        resp = client.models.generate_content(
            model=model_name,
            contents="Respond with only the word 'pong'.",
        )
        ans = resp.text.strip() if resp.text else ""
        reporter.ok(
            f"Gemini API ({model_name})",
            f"Call succeeded; received response (first 20 chars: {ans[:20]!r})",
        )
    except ImportError:
        reporter.fail(
            "Google GenAI SDK",
            "google-genai is not installed in current Python environment",
            "Run: pip install -r backend/requirements.txt",
        )
    except Exception as exc:
        reporter.fail(
            "Gemini API Call",
            f"API call failed: {exc}",
            "Check that GEMINI_API_KEY is valid and has access to the requested model.",
        )


def main() -> int:
    print("==================================================")
    print(" AI Knowledge Assistant — Environment Health Check")
    print("==================================================")

    reporter = CheckReporter()
    check_tool_versions(reporter)
    env = check_environment_variables(reporter)
    check_database_connection(reporter, env)
    check_gemini_api(reporter, env)

    print("\n==================================================")
    print(" SUMMARY")
    print("==================================================")
    print(f"Required failures: {reporter.failed_required}")
    print(f"Warnings / optional: {reporter.warnings}")

    if reporter.failed_required > 0:
        print("\nResult: Verification FAILED. Please resolve the errors above.")
        return 1

    print("\nResult: All required checks PASSED! Environment is ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
