"""Assemble release archive: dist binary plus user-facing docs."""

from __future__ import annotations

import argparse
import os
import pathlib
import platform
import re
import shutil
import sys
import tempfile

from check_frozen_release import check_archive
from release_notices import NOTICE_DIR

ROOT = pathlib.Path(__file__).resolve().parents[1]

RELEASE_PATHS = (
    "README.md",
    "config.md",
    "model.md",
    "images",
    "examples",
)


def _project_version(root: pathlib.Path) -> str:
    text = (root / "pyproject.toml").read_text(encoding="utf-8")
    in_project = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped == "[project]":
            in_project = True
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            in_project = False
        if in_project:
            match = re.match(r'version\s*=\s*["\']([^"\']+)["\']', stripped)
            if match:
                return match.group(1)
    raise RuntimeError("pyproject.toml 中未找到 [project].version")


def _platform_tag() -> str:
    return {"Linux": "linux", "Darwin": "macos", "Windows": "windows"}.get(
        platform.system(), platform.system().lower()
    )


def _copy_release_item(src: pathlib.Path, dest: pathlib.Path) -> None:
    if src.is_dir():
        ignore = (
            shutil.ignore_patterns("generated", "__pycache__", "*.pyc")
            if src.name == "examples"
            else None
        )
        shutil.copytree(src, dest, ignore=ignore)
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)


def assemble(dist: pathlib.Path) -> pathlib.Path:
    tag = f"jinja-build-{_project_version(ROOT)}-{_platform_tag()}"
    windows = platform.system() == "Windows"
    binary = dist / ("jinja-build.exe" if windows else "jinja-build")
    fmt = "zip" if windows else "gztar"
    with tempfile.TemporaryDirectory(prefix=".release-staging-", dir=dist) as directory:
        staging = pathlib.Path(directory)
        bundle = staging / tag
        bundle.mkdir()
        shutil.copy2(binary, bundle / binary.name)
        shutil.copytree(ROOT / "build" / NOTICE_DIR, bundle / NOTICE_DIR)
        for rel in RELEASE_PATHS:
            _copy_release_item(ROOT / rel, bundle / rel)
        candidate = pathlib.Path(shutil.make_archive(str(staging / tag), fmt, staging, tag))
        check_archive(candidate, binary, require_linux_sources=os.getenv("JINJA_BUILD_STAGE_LINUX_NOTICES") == "1")
        return candidate.replace(dist / candidate.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=pathlib.Path, default=ROOT / "dist")
    args = parser.parse_args()
    try:
        print(f"完成: {assemble(args.dist.resolve())}")
    except (OSError, ValueError) as exc:
        print(f"Release assembly failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
