"""Writes the OpenAPI document that the web app's types are generated from.

Run: `uv run python -m resolvr.api.export_openapi <file>`
"""

import json
import sys
from pathlib import Path

from pydantic import SecretStr

from resolvr.api.app import create_app
from resolvr.settings import Settings


def export_openapi(target: Path) -> None:
    # Describing the routes never connects, so the address is a placeholder.
    settings = Settings(database_url=SecretStr("postgresql+psycopg://unused"))
    document = create_app(settings).openapi()
    target.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    export_openapi(Path(sys.argv[1]))
