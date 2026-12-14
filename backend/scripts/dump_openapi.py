"""Write the API's OpenAPI schema to a file (used to generate the frontend types).

Usage: python scripts/dump_openapi.py <output.json>
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from app.core.config import Settings
from app.main import create_app


def main() -> None:
    out = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        # Isolated settings: nothing is read from or written to the real data directory.
        settings = Settings(data_dir=Path(tmp), environment="development", _env_file=None)  # type: ignore[call-arg]
        schema = create_app(settings).openapi()
    out.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
