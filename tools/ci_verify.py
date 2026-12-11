#!/usr/bin/env python3
"""Repository checks for creative-factory-apps. Standard library only.

    python3 tools/ci_verify.py

Checks every file that is tracked or would be committed (git ls-files, honoring .gitignore):

1. No AI-tool or editor configuration (.cursor/, .claude/, AGENTS.md, ...) and no .env files.
2. No private-network addresses, developer home paths or common secret formats in text files.
3. Pages under apps/*/static/ load nothing from external URLs and do not use what the
   Creative Factory sandbox blocks: localStorage, sessionStorage, IndexedDB, cookies,
   window.open and iframes. See docs/runtime-contract.md.
4. Every requirement in an app's requirements.lock is pinned and carries --hash=sha256:.
   An app without requirements.lock gets a warning, not a failure.
5. Every Python file under apps/ compiles.

Prints one line per finding and a summary line; exits 1 when there is any issue.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_NAMES = {
    ".cursor", ".cursorrules", ".agents", ".agent", ".claude", ".codex", ".windsurf",
    ".windsurfrules", ".continue", ".specstory", ".playwright-mcp", ".vscode", ".idea",
    "AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "GEMINI.md", "copilot-instructions.md",
}

SKIP_WALK_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules", "models", "cache"}
BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".woff", ".woff2", ".ttf", ".otf",
    ".pdf", ".zip", ".gz", ".safetensors", ".bin", ".pt", ".onnx",
}

LEAK_PATTERNS = [
    ("private network address", re.compile(
        r"(?<![\d.])(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}(?!\.?\d)")),
    ("developer home path", re.compile(
        r"(?<![\w.-])/home/[A-Za-z0-9_.-]+/|/Users/[A-Za-z0-9_.-]+/|\b[A-Za-z]:[\\/]+[Uu]sers[\\/]")),
    ("secret: GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})")),
    ("secret: Hugging Face token", re.compile(r"\bhf_[A-Za-z0-9]{30,}")),
    ("secret: API key (sk-...)", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}")),
    ("secret: AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("secret: Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("secret: Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("secret: private key", re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----")),
]

PAGE_SUFFIXES = {".html", ".htm", ".css", ".js", ".mjs", ".svg"}
SANDBOX_BLOCKED = re.compile(
    r"\b(?:localStorage|sessionStorage|indexedDB|document\.cookie|cookieStore|window\.open)\b|<iframe\b", re.I)
# A URL in a position where the browser would load it: attributes, CSS url()/@import,
# ES imports, fetch/WebSocket/EventSource/Worker and new URL(...).
EXTERNAL_RESOURCE = re.compile(
    r"""(?:\b(?:src|href|srcset|poster|action|data)\s*=\s*["']?|\burl\(\s*["']?|@import\s+["']"""
    r"""|\bfrom\s+["']|\bimport\s*\(\s*["'`]|\b(?:fetch|WebSocket|EventSource|Worker|importScripts)\s*\(\s*["'`]"""
    r"""|\bnew\s+URL\s*\(\s*["'`])\s*((?:https?:|wss?:)?//[^\s"'`<>)]+)""",
    re.I,
)
ALLOWED_URL = re.compile(r"^(?:https?:)?//www\.w3\.org/", re.I)

LOCK_HASH = "--hash=sha256:"


class Report:
    def __init__(self):
        self.issues = []
        self.warnings = []
        self.annotate = os.environ.get("GITHUB_ACTIONS") == "true"

    def issue(self, rel, message, line=None):
        where = f"{rel}:{line}" if line else rel
        self.issues.append(f"{where}: {message}")
        if self.annotate:
            print(f"::error file={rel}{f',line={line}' if line else ''}::{message}")

    def warn(self, rel, message):
        self.warnings.append(f"warning: {rel}: {message}")
        if self.annotate:
            print(f"::warning file={rel}::{message}")


def repo_files():
    """Paths relative to ROOT that are tracked or would be committed."""
    try:
        out = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=ROOT, capture_output=True, check=True,
        ).stdout
        names = {n for n in out.decode("utf-8", "surrogateescape").split("\0") if n}
    except (OSError, subprocess.CalledProcessError):
        names = set()
        for dirpath, dirnames, filenames in os.walk(ROOT):
            dirnames[:] = [d for d in dirnames if d not in SKIP_WALK_DIRS]
            for f in filenames:
                names.add(Path(dirpath, f).relative_to(ROOT).as_posix())
    return sorted(n for n in names if (ROOT / n).is_file())


def forbidden_part(parts):
    for i, part in enumerate(parts):
        if part in FORBIDDEN_NAMES or part.startswith(".aider"):
            return "/".join(parts[: i + 1])
        if part == ".env" or (part.startswith(".env.") and part != ".env.example"):
            return "/".join(parts[: i + 1])
    return None


def read_text(path):
    if path.suffix.lower() in BINARY_SUFFIXES:
        return None
    data = path.read_bytes()
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


def check_leaks(rel, lines, report):
    for lineno, line in enumerate(lines, 1):
        for label, rx in LEAK_PATTERNS:
            if rx.search(line):
                report.issue(rel, f"{label} matched", lineno)


def check_page(rel, lines, report):
    for lineno, line in enumerate(lines, 1):
        if SANDBOX_BLOCKED.search(line):
            report.issue(rel, "uses an API or element the Creative Factory sandbox blocks", lineno)
        for url in EXTERNAL_RESOURCE.findall(line):
            if not ALLOWED_URL.match(url):
                report.issue(rel, f"loads an external resource ({url})", lineno)


def check_lock(rel, text, report):
    """Every requirement line (continuations joined) must be pinned and carry a sha256 hash."""
    logical, start, buf = [], 0, ""
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = re.sub(r"(^|\s)#.*$", "", raw).rstrip()
        if not buf:
            start = lineno
        if line.endswith("\\"):
            buf += line[:-1] + " "
            continue
        buf += line
        logical.append((start, buf.strip()))
        buf = ""
    if buf:
        logical.append((start, buf.strip()))
    for lineno, req in logical:
        if not req or req.startswith("-"):
            continue
        if "==" not in req and " @ " not in req:
            report.issue(rel, "requirement is not pinned with ==", lineno)
        if LOCK_HASH not in req:
            report.issue(rel, f"requirement has no {LOCK_HASH}", lineno)


def check_python(rel, path, report):
    try:
        compile(path.read_bytes(), rel, "exec", dont_inherit=True)
    except (SyntaxError, ValueError) as e:
        report.issue(rel, f"does not compile: {e.__class__.__name__}: {e}", getattr(e, "lineno", None))


def main():
    report = Report()
    files = repo_files()
    flagged_dirs = set()
    app_dirs = set()

    for rel in files:
        parts = rel.split("/")
        path = ROOT / rel

        bad = forbidden_part(parts)
        if bad:
            if bad not in flagged_dirs:
                flagged_dirs.add(bad)
                report.issue(bad, "AI-tool, editor or .env file must not be committed")
            continue

        if len(parts) >= 3 and parts[0] == "apps" and not parts[1].startswith((".", "_")):
            app_dirs.add(parts[1])

        text = read_text(path)
        if text is None:
            continue
        lines = text.splitlines()
        check_leaks(rel, lines, report)

        if parts[0] == "apps" and "static" in parts[2:-1] and path.suffix.lower() in PAGE_SUFFIXES:
            check_page(rel, lines, report)
        if parts[0] == "apps" and parts[-1] == "requirements.lock":
            check_lock(rel, text, report)
        if parts[0] == "apps" and path.suffix == ".py":
            check_python(rel, path, report)

    file_set = set(files)
    for app in sorted(app_dirs):
        if f"apps/{app}/requirements.lock" not in file_set:
            report.warn(f"apps/{app}", "no requirements.lock, so dependencies are not pinned by hash")

    for line in report.issues + report.warnings:
        print(line)
    print(f"ci_verify: {len(report.issues)} issue(s), {len(report.warnings)} warning(s) in {len(files)} files")
    return 1 if report.issues else 0


if __name__ == "__main__":
    sys.exit(main())
