"""Fails when a source file or a Python function is too long (guidelines §2).

ESLint checks the length of TypeScript functions.
"""

import ast
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE_SUFFIXES = {".py", ".ts", ".tsx", ".mjs", ".css", ".sql", ".sh"}
GENERATED = {"web/src/lib/api/schema.d.ts"}
FUNCTION_LIMIT = 40
DEFAULT_LIMIT = 200

# The first matching folder decides. No limit may go above 250.
FILE_LIMITS = [
    ("backend/tests/", 250),
    ("web/tests/", 250),
    ("backend/src/resolvr/demo/", 250),
    ("backend/src/resolvr/domain/", 150),
    ("backend/src/resolvr/application/", 150),
    ("backend/src/resolvr/agent/tools/", 150),
    ("backend/src/resolvr/api/", 150),
    ("web/src/components/", 150),
    ("web/src/features/", 150),
]


def file_limit(path: str) -> int:
    return next((limit for folder, limit in FILE_LIMITS if path.startswith(folder)), DEFAULT_LIMIT)


def source_files() -> list[str]:
    """Tracked files and new ones that git does not ignore."""
    command = ["git", "ls-files", "--cached", "--others", "--exclude-standard"]
    listing = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True)
    return [
        path
        for path in sorted(set(listing.stdout.splitlines()))
        if Path(path).suffix in SOURCE_SUFFIXES
        and path not in GENERATED
        and (ROOT / path).is_file()
    ]


def long_functions(path: str, source: str) -> list[str]:
    functions = (
        node
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    )
    return [
        f"{path}:{node.lineno}: {node.name} has {length} lines (max {FUNCTION_LIMIT})"
        for node in functions
        if (length := (node.end_lineno or node.lineno) - node.lineno + 1) > FUNCTION_LIMIT
    ]


def violations(path: str) -> list[str]:
    source = (ROOT / path).read_text()
    length, limit = len(source.splitlines()), file_limit(path)
    found = [f"{path}: {length} lines (max {limit})"] if length > limit else []
    return found + (long_functions(path, source) if path.endswith(".py") else [])


def main() -> int:
    found = [violation for path in source_files() for violation in violations(path)]
    for violation in found:
        print(f"✗ {violation}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
