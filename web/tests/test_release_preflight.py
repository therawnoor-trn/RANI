import importlib.util
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts" / "release_preflight.py"
spec = importlib.util.spec_from_file_location("release_preflight", MODULE_PATH)
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)


def test_missing_lockfile_is_reported_as_blocker(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "ROOT", tmp_path)
    web = tmp_path / "apps" / "web"
    web.mkdir(parents=True)
    (web / "package.json").write_text('{"name":"omni-web"}', encoding="utf-8")
    result = module.check_frontend_lockfile()
    assert result["ok"] is False
    assert "missing" in result["detail"]


def test_lockfile_must_match_manifest(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "ROOT", tmp_path)
    web = tmp_path / "apps" / "web"
    web.mkdir(parents=True)
    (web / "package.json").write_text('{"name":"omni-web"}', encoding="utf-8")
    (web / "package-lock.json").write_text(
        '{"name":"other","lockfileVersion":3}', encoding="utf-8")
    result = module.check_frontend_lockfile()
    assert result["ok"] is False
    assert "does not match" in result["detail"]


def test_valid_lockfile_passes_manifest_consistency_check(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "ROOT", tmp_path)
    web = tmp_path / "apps" / "web"
    web.mkdir(parents=True)
    (web / "package.json").write_text('{"name":"omni-web"}', encoding="utf-8")
    (web / "package-lock.json").write_text(
        '{"name":"omni-web","lockfileVersion":3,"packages":{"":{}}}', encoding="utf-8")
    result = module.check_frontend_lockfile()
    assert result["ok"] is True


def test_lockfile_root_dependency_specs_must_match_manifest(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "ROOT", tmp_path)
    web = tmp_path / "apps" / "web"
    web.mkdir(parents=True)
    (web / "package.json").write_text(
        '{"name":"omni-web","dependencies":{"next":"^15.0.0"}}', encoding="utf-8")
    (web / "package-lock.json").write_text(
        '{"name":"omni-web","lockfileVersion":3,"packages":{"":{"dependencies":{"next":"^14.0.0"}}}}',
        encoding="utf-8")
    result = module.check_frontend_lockfile()
    assert result["ok"] is False
    assert "dependencies do not match" in result["detail"]


def test_lockfile_requires_root_package_metadata(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "ROOT", tmp_path)
    web = tmp_path / "apps" / "web"
    web.mkdir(parents=True)
    (web / "package.json").write_text('{"name":"omni-web"}', encoding="utf-8")
    (web / "package-lock.json").write_text(
        '{"name":"omni-web","lockfileVersion":3,"packages":{}}', encoding="utf-8")
    result = module.check_frontend_lockfile()
    assert result["ok"] is False
    assert "root packages" in result["detail"]


def test_valid_lockfile_checks_all_root_dependency_sections(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "ROOT", tmp_path)
    web = tmp_path / "apps" / "web"
    web.mkdir(parents=True)
    manifest = '{"name":"omni-web","dependencies":{"next":"^15.0.0"},"devDependencies":{"typescript":"^5.6.0"}}'
    lock = '{"name":"omni-web","lockfileVersion":3,"packages":{"":{"dependencies":{"next":"^15.0.0"},"devDependencies":{"typescript":"^5.6.0"}}}}'
    (web / "package.json").write_text(manifest, encoding="utf-8")
    (web / "package-lock.json").write_text(lock, encoding="utf-8")
    result = module.check_frontend_lockfile()
    assert result["ok"] is True


def test_manifest_must_be_json_object(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "ROOT", tmp_path)
    web = tmp_path / "apps" / "web"
    web.mkdir(parents=True)
    (web / "package.json").write_text('[]', encoding="utf-8")
    result = module.check_frontend_lockfile()
    assert result["ok"] is False
    assert "must be an object" in result["detail"]


def test_lockfile_packages_field_must_be_object(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "ROOT", tmp_path)
    web = tmp_path / "apps" / "web"
    web.mkdir(parents=True)
    (web / "package.json").write_text('{"name":"omni-web"}', encoding="utf-8")
    (web / "package-lock.json").write_text(
        '{"name":"omni-web","lockfileVersion":3,"packages":[]}', encoding="utf-8")
    result = module.check_frontend_lockfile()
    assert result["ok"] is False
    assert "packages field must be an object" in result["detail"]
