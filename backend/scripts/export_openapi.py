"""Prints the OpenAPI schema as stable JSON: `python -m scripts.export_openapi > openapi.json`."""

import json
import sys

from app.core.config import Settings
from app.main import create_app


def main() -> None:
    app = create_app(Settings(app_mode="local", log_json=False))
    json.dump(app.openapi(), sys.stdout, indent=2, sort_keys=True, ensure_ascii=False)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
