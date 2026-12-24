"""Stage notices for the Python runtime and distributions frozen by PyInstaller."""

from __future__ import annotations

from base64 import b64decode
from importlib import metadata
import json
from pathlib import Path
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


def stage_notices(stage: Path, module_names: list[str], binaries: list) -> None:
    owners = metadata.packages_distributions()
    distributions = {"pyinstaller"}
    distributions.update(
        dist for name in module_names for dist in owners.get(name.split(".", 1)[0], ())
    )
    stage.mkdir(parents=True, exist_ok=True)
    runtime = stage / f"CPython-{platform.python_version()}"
    runtime.mkdir(exist_ok=True)
    (runtime / "LICENSE.txt").write_bytes(_python_license())
    for name in sorted(distributions - FIRST_PARTY, key=str.casefold):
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
