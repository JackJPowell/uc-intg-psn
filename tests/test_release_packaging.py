"""Release version contracts and verified corresponding-source packaging."""

import hashlib
import importlib.util
import io
import json
import tarfile
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("package_sources", ROOT / "tools" / "package_sources.py")
packaging = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(packaging)


def test_shared_builder_preserves_psn_pyinstaller_contract():
    workflow = yaml.safe_load((ROOT / ".github/workflows/build.yml").read_text())
    job = workflow["jobs"]["build"]
    assert job["uses"] == "JackJPowell/uc-intg-build/.github/workflows/build.yml@v1.0.1"
    assert job["permissions"] == {"contents": "write", "actions": "read", "packages": "write"}
    settings = job["with"]
    # The repository suffix drives both image naming and entrypoint discovery.
    assert set(settings) == {"pyinstaller-args"}
    arguments = json.loads(settings["pyinstaller-args"])
    assert arguments == [
        "--strip",
        "--collect-all",
        "zeroconf",
        "--collect-all",
        "playdirector",
        "--hidden-import",
        "pyremoteplay.takion_pb2",
        "--collect-binaries",
        "Cryptodome",
        "--exclude-module",
        "pyremoteplay.gui",
        "--exclude-module",
        "pyremoteplay.gamepad",
    ]
    assert workflow["on"]["push"]["tags"] == ["v*"]
    assert "workflow_dispatch" in workflow["on"]


@pytest.mark.parametrize("valid_hash", [True, False])
def test_download_checks_installed_version_and_source_hash(tmp_path, monkeypatch, valid_hash):
    content = b"source archive"
    digest = hashlib.sha256(content).hexdigest() if valid_hash else "0" * 64
    (tmp_path / "uv.lock").write_text(
        '[[package]]\nname = "playdirector"\nversion = "0.4.2"\n'
        '[package.sdist]\nurl = "https://example.invalid/playdirector-0.4.2.tar.gz"\n'
        f'hash = "sha256:{digest}"\n'
    )
    monkeypatch.setattr(packaging, "__file__", str(tmp_path / "tools" / "package_sources.py"))
    monkeypatch.setattr(packaging, "version", lambda _: "0.4.2")
    monkeypatch.setattr(packaging, "urlopen", lambda *args, **kwargs: io.BytesIO(content))
    destination = tmp_path / "artifacts"
    if valid_hash:
        assert packaging.download_library_source(destination).read_bytes() == content
    else:
        with pytest.raises(ValueError, match="locked hash"):
            packaging.download_library_source(destination)
        assert not list(destination.rglob("*.tar.gz"))


def test_source_archive_includes_build_inputs_and_excludes_configuration(tmp_path):
    source = tmp_path / "playdirector-0.4.2.tar.gz"
    with tarfile.open(source, "w:gz") as archive:
        license_file = tarfile.TarInfo("playdirector-0.4.2/LICENSE")
        content = b"test GPL license"
        license_file.size = len(content)
        archive.addfile(license_file, io.BytesIO(content))
    destination = tmp_path / "artifacts"
    packaging.package_sources(destination, source)
    assert (destination / "licenses" / "LICENSE.playdirector").read_bytes() == content
    with tarfile.open(destination / "sources" / "uc-intg-psn-source.tar.gz") as archive:
        names = set(archive.getnames())
    assert {
        "uc-intg-psn/.python-version",
        "uc-intg-psn/.uc-build.toml",
        "uc-intg-psn/tools/prepare_build.py",
        "uc-intg-psn/pyproject.toml",
        "uc-intg-psn/uv.lock",
        "uc-intg-psn/Dockerfile",
        "uc-intg-psn/.github/workflows/build.yml",
    } <= names
    assert not any(
        name.startswith(("uc-intg-psn/.venv/", "uc-intg-psn/.aws/", "uc-intg-psn/config/")) for name in names
    )
