"""Stage notices for the Python runtime and distributions frozen by PyInstaller."""

from __future__ import annotations

from base64 import b64decode
from hashlib import new as new_digest
from importlib import metadata
import json
from pathlib import Path
from packaging.utils import canonicalize_name
import platform
import shutil
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlparse
from urllib.request import urlopen

from check_frozen_release import NOTICE_DIR

FIRST_PARTY = {"jinja-build", "python-library-configlib"}
UPSTREAM_LICENSE_FILES = {
    ("bzip2", "1.0.8"): (
        "https://gitlab.com/bzip2/bzip2/-/raw/bzip2-1.0.8/LICENSE",
        "c6dbbf828498be844a89eaa3b84adbab3199e342eb5cb2ed2f0d4ba7ec0f38a3",
    ),
}


def _licensed_file(path: Path) -> bool:
    return path.name.upper().startswith(("LICENSE", "LICENCE", "COPYING", "NOTICE"))


def _upstream_file(repo: str, tag: str, filename: str) -> bytes:
    url = f"https://api.github.com/repos/{repo}/contents/{filename}?ref={tag}"
    with urlopen(url, timeout=15) as source:
        result = json.load(source)
    if result["name"] != filename or result["encoding"] != "base64":
        raise ValueError(f"Unexpected license response from {url}")
    content = b64decode("".join(result["content"].split()), validate=True)
    if not content or len(content) != result["size"]:
        raise ValueError(f"Incomplete license response from {url}")
    return content


def _python_license() -> bytes:
    base = Path(sys.base_prefix)
    version = f"python{sys.version_info.major}.{sys.version_info.minor}"
    for relative in ("LICENSE.txt", f"lib/{version}/LICENSE.txt", "share/doc/python/LICENSE"):
        candidate = base / relative
        if candidate.is_file():
            return candidate.read_bytes()
    return _upstream_file("python/cpython", f"v{platform.python_version()}", "LICENSE")


def _copy_conda_licenses(info: Path, target: Path) -> bool:
    licenses = info / "licenses"
    if licenses.is_dir() and any(path.is_file() for path in licenses.rglob("*")):
        shutil.copytree(licenses, target, dirs_exist_ok=True)
        return True
    recipe = info / "recipe"
    files = [path for path in recipe.rglob("*") if path.is_file() and _licensed_file(path)]
    if not files:
        return False
    target.mkdir(parents=True, exist_ok=True)
    for path in files:
        output = target / path.relative_to(recipe)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, output)
    return True


def _restore_conda_licenses(base: Path, record: dict, target: Path) -> None:
    url = record.get("url") or ""
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "repo.anaconda.com" or not parsed.path.startswith("/pkgs/"):
        raise ValueError(f"Unverified package origin for {target.name}")
    algorithm = "sha256" if record.get("sha256") else "md5"
    if not record.get(algorithm):
        raise ValueError(f"Missing package digest for {target.name}")
    with TemporaryDirectory(prefix="conda-notice-", dir=target.parent) as folder:
        directory = Path(folder)
        archive = directory / Path(parsed.path).name
        digest = new_digest(algorithm, usedforsecurity=False)
        with urlopen(url, timeout=30) as source, archive.open("wb") as local:
            while chunk := source.read(1024 * 1024):
                digest.update(chunk)
                local.write(chunk)
        if digest.hexdigest() != record[algorithm]:
            raise ValueError(f"Package digest mismatch for {target.name}")
        unpacked = directory / "unpacked"
        subprocess.run(
            [str(base / "bin/cph"), "extract", "--dest", str(unpacked), "--info", str(archive)],
            check=True, timeout=60,
        )
        if _copy_conda_licenses(unpacked / "info", target):
            return
    upstream = UPSTREAM_LICENSE_FILES.get((record["name"], record["version"]))
    if upstream is None:
        raise ValueError(f"Missing license files in exact package for {target.name}")
    source_url, sha256 = upstream
    with urlopen(source_url, timeout=20) as source:
        content = source.read(64 * 1024)
    if new_digest("sha256", content).hexdigest() != sha256:
        raise ValueError(f"Upstream license checksum mismatch for {target.name}")
    target.mkdir(parents=True, exist_ok=True)
    (target / "LICENSE").write_bytes(content)
    (target / "LICENSE_SOURCE").write_text(source_url + "\n", encoding="utf-8")


def _stage_conda_notices(stage: Path, binaries: list) -> None:
    base = Path(sys.base_prefix).resolve()
    conda_metadata = base / "conda-meta"
    if not conda_metadata.is_dir():
        return
    paths = {
        Path(source).resolve().relative_to(base).as_posix()
        for _, source, *_ in binaries if Path(source).resolve().is_relative_to(base)
    }
    for item in sorted(conda_metadata.glob("*.json")):
        record = json.loads(item.read_text("utf-8"))
        files = paths.intersection(record.get("files", ()))
        if not files or record["name"] in {"python", "openssl"}:
            continue
        cache = base / "pkgs" / item.stem / "info"
        target = stage / f"conda-{item.stem}"
        if not _copy_conda_licenses(cache, target):
            _restore_conda_licenses(base, record, target)
        identity = {key: record.get(key) for key in ("name", "version", "build", "url", "sha256", "license")}
        identity["binaries"] = sorted(files)
        (target / "SOURCE.json").write_text(json.dumps(identity, indent=2) + "\n", encoding="utf-8")


def stage_notices(
    stage: Path, module_names: list[str], binaries: list, explicit_distributions: tuple[str, ...]
) -> None:
    owners = metadata.packages_distributions()
    distributions = {"pyinstaller", *explicit_distributions}
    distributions.update(
        dist for name in module_names for dist in owners.get(name.split(".", 1)[0], ())
    )
    stage.mkdir(parents=True, exist_ok=True)
    runtime = stage / f"CPython-{platform.python_version()}"
    runtime.mkdir(exist_ok=True)
    (runtime / "LICENSE.txt").write_bytes(_python_license())
    _stage_conda_notices(stage, binaries)
    for name in sorted({canonicalize_name(name) for name in distributions} - FIRST_PARTY):
        dist = metadata.distribution(name)
        target = stage / f"{name}-{dist.version}"
        notices = [path for path in dist.files or () if _licensed_file(path)]
        if not notices:
            raise ValueError(f"Missing notice files for frozen distribution {name} {dist.version}")
        for path in notices:
            if ".." in path.parts or path.is_absolute():
                raise ValueError(f"Invalid notice path in {name}: {path}")
            output = target / path
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path.locate(), output)
    if any(Path(name).name.casefold().startswith(("libssl", "libcrypto")) for name, *_ in binaries):
        version = ssl.OPENSSL_VERSION.split()[1]
        old = version.startswith("1.")
        tag = "OpenSSL_" + version.replace(".", "_") if old else f"openssl-{version}"
        filename = "LICENSE" if old else "LICENSE.txt"
        target = stage / f"OpenSSL-{version}"
        target.mkdir(exist_ok=True)
        (target / filename).write_bytes(_upstream_file("openssl/openssl", tag, filename))
