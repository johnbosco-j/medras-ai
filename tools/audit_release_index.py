#!/usr/bin/env python3
"""Audit the exact Git index without printing credential contents."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

LARGE_LIMIT = 15 * 1024 * 1024
PRIVATE_PARTS = frozenset({"source_projects", "node_modules", ".venv", ".next", ".vercel", "medras_data",
                           "private_records", "uploads", "audio_uploads", "recordings", ".release-work",
                           "build", "dist", "__pycache__", ".pytest_cache"})
PRIVATE_SUFFIXES = frozenset({".gguf", ".safetensors", ".pt", ".pth", ".sqlite", ".sqlite3", ".db", ".key", ".pem"})
PATTERNS = {
    "private key": rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----",
    "GitHub token": rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b",
    "provider token": rb"\b(?:sk-[A-Za-z0-9_-]{30,}|AIza[A-Za-z0-9_-]{30,}|xox[baprs]-[A-Za-z0-9-]{20,})\b",
    "provider assignment": rb"""(?im)^\s*(?:SARVAM_API_KEY|VERCEL_TOKEN|GOOGLE_CLIENT_SECRET)\s*[=:]\s*["']?[a-z0-9_-]{24,}""",
}


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args])


def main() -> int:
    failures = []
    paths = [value for value in git("ls-files", "--cached", "-z").decode().split("\0") if value]
    if not paths:
        print("Index is empty")
        return 1
    for name in paths:
        p = Path(name)
        if (any(part in PRIVATE_PARTS or part.startswith((".session_secret", "_test_runtime")) for part in p.parts)
                or p.suffix.lower() in PRIVATE_SUFFIXES
                or p.name.startswith(".env") and p.name != ".env.example"):
            failures.append((name, "local, private or restricted path"))
            continue
        content = git("show", ":" + name)
        if len(content) > LARGE_LIMIT:
            failures.append((name, "exceeds the release artifact size limit"))
        for label, pattern in PATTERNS.items():
            if re.search(pattern, content):
                failures.append((name, label))
    for path, problem in failures:
        print(f"REVIEW {path}: {problem}")
    print(f"Index audit: {len(paths)} staged/tracked paths; {len(failures)} findings")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
