"""Stage notices for the Python runtime and distributions frozen by PyInstaller."""

from __future__ import annotations

from base64 import b64decode
from importlib import metadata
import json
from pathlib import Path
from packaging.utils import canonicalize_name
import platform
import shutil
import ssl
import sys
from urllib.request import urlopen

from check_frozen_release import NOTICE_DIR

FIRST_PARTY = {"jinja-build", "python-library-configlib"}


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
        if not (cache / "licenses").is_dir():
            raise ValueError(f"Missing build package licenses for {item.stem}: {sorted(files)}")
        target = stage / f"conda-{item.stem}"
        shutil.copytree(cache / "licenses", target, dirs_exist_ok=True)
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
