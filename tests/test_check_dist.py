"""scripts/check_dist.py: which sdist and wheel members count as unexpected."""

from __future__ import annotations

import importlib.util
import io
import tarfile
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parent.parent
STEM = "anker_eufy_security-0.1.0"


def _script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_dist", ROOT / "scripts" / "check_dist.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_sdist_holds_only_the_build_inputs() -> None:
    script = _script()
    allowed = [
        f"{STEM}",
        f"{STEM}/",
        f"{STEM}/PKG-INFO",
        f"{STEM}/pyproject.toml",
        f"{STEM}/pyproject.toml.orig",
        f"{STEM}/LICENSE",
        f"{STEM}/src/anker_eufy_security/__init__.py",
    ]
    rejected = [
        f"{STEM}/tests/conftest.py",
        f"{STEM}/docs/README.md",
        f"{STEM}/.work/notes.md",
        f"{STEM}/src/anker_eufy_security/__pycache__/x.cpython-313.pyc",
        f"{STEM}/src/anker_eufy_security/x.py.orig",
        "other-0.1.0/pyproject.toml",
    ]
    assert script.unexpected_sdist_members(allowed + rejected, STEM) == rejected


def test_the_wheel_holds_only_the_package_and_its_metadata() -> None:
    script = _script()
    dist_info = f"{STEM}.dist-info"
    allowed = ["anker_eufy_security/py.typed", f"{dist_info}/METADATA"]
    rejected = ["tests/conftest.py", "anker_eufy_security/__pycache__/x.pyc", "scripts/x.py"]
    assert script.unexpected_wheel_members(allowed + rejected, dist_info) == rejected


def _sdist(path: Path, fmt: int) -> Path:
    """A gzipped tar at ``path`` in ``fmt`` with one file whose name needs a long header."""
    with tarfile.open(path, "w:gz", format=fmt) as archive:
        data = b"x"
        info = tarfile.TarInfo(f"{STEM}/src/" + "a" * 120 + ".py")
        info.size = len(data)
        archive.addfile(info, io.BytesIO(data))
    return path


def test_an_sdist_with_gnu_tar_headers_is_refused(tmp_path: Path) -> None:
    """PyPI asks for pax: GNU-style headers are named, pax ones pass."""
    script = _script()
    gnu = _sdist(tmp_path / "gnu.tar.gz", tarfile.GNU_FORMAT)
    pax = _sdist(tmp_path / "pax.tar.gz", tarfile.PAX_FORMAT)
    assert script.gnu_tar_members(gnu) != []
    assert script.gnu_tar_members(pax) == []


@pytest.mark.parametrize(
    ("uv_version", "inside"),
    [("0.14.0", True), ("0.14.9", True), ("0.13.15", False), ("0.15.0", False)],
)
def test_uv_must_be_inside_the_uv_build_range(uv_version: str, inside: bool) -> None:
    """Outside the range, uv builds with an older uv_build it downloads, not its own."""
    script = _script()
    assert script.uv_build_accepts(["uv_build>=0.14.0,<0.15"], uv_version) is inside


def test_the_project_requires_the_uv_build_of_the_current_series() -> None:
    script = _script()
    requires = script.build_requires()
    assert len(requires) == 1
    assert requires[0].startswith("uv_build")
