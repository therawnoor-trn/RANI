"""Release preflight checks shared by CI and deployment tooling."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def _frontend_directory() -> Path:
    # Support the current repository layout and the older apps/web layout
    # used by the isolated preflight tests.
    for candidate in (ROOT / "web", ROOT / "apps" / "web"):
        if candidate.is_dir():
            return candidate
    return ROOT / "web"


def check_frontend_lockfile() -> dict[str, Any]:
    web = _frontend_directory()
    manifest_path = web / "package.json"
    lock_path = web / "package-lock.json"

    if not manifest_path.is_file():
        return {"ok": False, "detail": "Frontend package.json is missing"}

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"ok": False, "detail": "Frontend package.json is not valid JSON"}
    if not isinstance(manifest, dict):
        return {"ok": False, "detail": "Frontend package.json must be an object"}
    if not lock_path.is_file():
        return {"ok": False, "detail": "Frontend package-lock.json is missing"}

    try:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"ok": False, "detail": "Frontend package-lock.json is not valid JSON"}
    if not isinstance(lock, dict):
        return {"ok": False, "detail": "Frontend package-lock.json must be an object"}

    if lock.get("name") != manifest.get("name"):
        return {"ok": False, "detail": "Frontend lockfile name does not match package.json"}

    packages = lock.get("packages")
    if not isinstance(packages, dict):
        return {"ok": False, "detail": "Frontend lockfile packages field must be an object"}
    root_package = packages.get("")
    if not isinstance(root_package, dict):
        return {"ok": False, "detail": "Frontend lockfile root packages metadata is missing"}
    if root_package.get("name") not in (None, manifest.get("name")):
        return {"ok": False, "detail": "Frontend lockfile name does not match package.json"}
    for section in ("dependencies", "devDependencies", "optionalDependencies"):
        if manifest.get(section, {}) != root_package.get(section, {}):
            return {"ok": False, "detail": f"Frontend lockfile {section} do not match package.json"}

    if not isinstance(lock.get("lockfileVersion"), int) or lock["lockfileVersion"] < 2:
        return {"ok": False, "detail": "Frontend lockfile version is missing or unsupported"}
    return {"ok": True, "detail": "Frontend package manifest and lockfile are consistent"}


if __name__ == "__main__":
    import json as _json
    result = check_frontend_lockfile()
    print(_json.dumps(result))
    raise SystemExit(0 if result["ok"] else 1)
