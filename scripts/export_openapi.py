"""导出 OpenAPI 文档。

产出 docs/openapi/ai-adoption-openapi.json（完整 OpenAPI 3.1 文档，由应用直接导出）。
面向评审的接口片段见 docs/openapi/ai-adoption-openapi-fragment.md。

用法：
    python scripts/export_openapi.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "docs" / "openapi"
sys.path.insert(0, str(REPO_ROOT))

from app.main import app  # noqa: E402


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    spec = app.openapi()
    (OUT_DIR / "ai-adoption-openapi.json").write_text(
        json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    paths = sorted(spec["paths"].items())
    print("written docs/openapi/ai-adoption-openapi.json")
    print("paths=" + str(len(paths)))
    for path, item in paths:
        for method in item:
            print("  " + method.upper() + " " + path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
