"""Export the FastAPI OpenAPI document for review and W6 type generation.

From ``backend/``:

    python scripts/export_openapi.py
    python scripts/export_openapi.py --out ../docs/w5/openapi.json

The app is created without running its lifespan, so no database is touched.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.main import create_app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        default=str(BACKEND_DIR.parent / "docs" / "w5" / "openapi.json"),
        help="output path",
    )
    args = parser.parse_args(argv)
    application = create_app()
    spec = application.openapi()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"exported OpenAPI {spec.get('openapi')} with {len(spec.get('paths', {}))} paths to {out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
