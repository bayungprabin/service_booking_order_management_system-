import json
import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY_ROOT / "backend"))

from app.main import app

OUTPUT_PATH = REPOSITORY_ROOT / "docs" / "openapi.json"


def main() -> None:
    schema_json = json.dumps(app.openapi(), indent=2) + "\n"
    OUTPUT_PATH.write_text(schema_json, encoding="utf-8")


if __name__ == "__main__":
    main()
