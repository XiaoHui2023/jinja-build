"""Run the distributed executable and examples from a freshly extracted archive."""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import tempfile
import zipfile


EXAMPLES = {
    "config-variables": ("summary", "output_dir=acme_root/out"),
    "filters": ("demo", "title_filter: title:hello"),
    "graph-model": ("order", "order=source,gate,sink"),
    "jinja-basics": ("05_set_and_filters", "合计数量: 8"),
    "macros-advanced": ("macro_call", "[info] Widget v2.1"),
    "models-imports": ("out", "via_filter=my-sample-project"),
    "multifile-config": ("summary", "node_a_freq=128"),
    "optional-output": ("optional_readme", "# demo-app"),
    "third-party-rich": ("out", "├── models.py"),
}

NOTICE_DIR = "THIRD_PARTY_LICENSES"


def _sha(path: Path) -> bytes:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.digest()


def _safe_name(name: str) -> bool:
    path = PurePosixPath(name)
    return not path.is_absolute() and not {"..", "."}.intersection(path.parts) and ":" not in name and "\\" not in name


def _extract(archive: Path, destination: Path) -> None:
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as package:
            if not all(_safe_name(name) for name in package.namelist()):
                raise ValueError("unsafe release archive member")
            package.extractall(destination)
    else:
        with tarfile.open(archive, "r:gz") as package:
            members = package.getmembers()
            if not all(_safe_name(member.name) and (member.isfile() or member.isdir()) for member in members):
                raise ValueError("unsafe release archive member")
            package.extractall(destination, members)


def _invoke(binary: Path, template: Path, config: Path, output: Path, cwd: Path) -> subprocess.CompletedProcess:
    env = {key: value for key, value in os.environ.items()
           if not key.upper().startswith(("PYTHON", "PYINSTALLER", "_PYI", "STATICX"))
           and key.upper() not in {"VIRTUAL_ENV", "PATH"}}
    env.update(PATH=str(cwd), COLUMNS="240", TMP=str(cwd), TEMP=str(cwd), TMPDIR=str(cwd))
    return subprocess.run(
        [str(binary), "-t", str(template), "-i", str(config), "-o", str(output), "--theme", "none"],
        cwd=cwd, env=env, capture_output=True, timeout=45,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def _check_linux_sources(notices: Path) -> None:
    for name in ("libc6", "musl", "zlib1g"):
        source = notices / f"ubuntu-{name}"
        specs = list(source.glob("*.dsc"))
        if len(specs) != 1 or not (source / "COPYRIGHT").read_bytes() or not (source / "SOURCE").read_bytes():
            raise ValueError(f"Missing source materials for {name}")
        verified = 0
        in_hashes = False
        for line in specs[0].read_text(encoding="utf-8").splitlines():
            if line == "Checksums-Sha256:":
                in_hashes = True
            elif in_hashes and line.startswith(" "):
                digest, length, name_in_spec = line.split()
                if PurePosixPath(name_in_spec).name != name_in_spec or not _safe_name(name_in_spec):
                    raise ValueError(f"Unsafe source file in {specs[0].name}")
                file = source / name_in_spec
                if file.stat().st_size != int(length) or _sha(file).hex() != digest:
                    raise ValueError(f"Source checksum mismatch: {name_in_spec}")
                verified += 1
            elif in_hashes:
                break
        if not verified:
            raise ValueError(f"Missing source checksums in {specs[0].name}")
    if len(list((notices / "staticx").glob("staticx-*.tar.gz"))) != 1:
        raise ValueError("Missing StaticX source archive")


def check_archive(archive: Path, standalone: Path, *, require_linux_sources: bool = False) -> None:
    """Check the exact bundled binary and exercise every shipped example."""
    archive = archive.resolve(strict=True)
    standalone = standalone.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="frozen release ", dir=archive.parent) as scratch:
        work = Path(scratch)
        extracted = work / "unpacked"
        cwd = work / "empty cwd"
        cwd.mkdir()
        _extract(archive, extracted)
        roots = list(extracted.iterdir())
        if len(roots) != 1 or not roots[0].is_dir():
            raise ValueError("expected a single release directory")
        bundle = roots[0]
        binary = bundle / standalone.name
        if _sha(binary) != _sha(standalone):
            raise ValueError("standalone binary differs from the bundled binary")
        notices = bundle / NOTICE_DIR
        for component in ("CPython", "pyinstaller", "rich"):
            matches = list(notices.glob(f"{component}-*"))
            if len(matches) != 1 or not any(
                item.is_file() and item.stat().st_size
                for item in matches[0].rglob("*")
            ):
                raise ValueError(f"Missing or empty release notices for {component}")
        if require_linux_sources:
            _check_linux_sources(notices)
        examples = bundle / "examples"
        if {path.name for path in examples.iterdir() if path.is_dir()} != EXAMPLES.keys():
            raise ValueError("each bundled example must have a frozen smoke assertion")
        for name, (file, expected) in EXAMPLES.items():
            template = examples / name
            config = template / ("config.bundle.yaml" if name == "multifile-config" else "config.yaml")
            output = work / name
            result = _invoke(binary, template, config, output, cwd)
            if result.returncode:
                detail = (result.stderr + result.stdout).decode("utf-8", errors="replace").strip()
                raise ValueError(f"{name} exited {result.returncode}:\n{detail}")
            if expected not in (output / file).read_text(encoding="utf-8"):
                raise ValueError(f"{name}: missing expected rendered content {expected!r}")
            if name == "optional-output" and {path.name for path in output.iterdir()} != {"always", "optional_readme"}:
                raise ValueError("unexpected optional output files")
        (work / "a.yaml").write_text("source: []\n", encoding="utf-8")
        (work / "b.yaml").write_text("sink: [source]\n", encoding="utf-8")
        yaml_cases = {
            "adjacent": "dependencies:\n  !include a.yaml\n  # comment\n  !include b.yaml\n",
            "bundle": "#entry.yaml\ndependencies: !include sections/deps.yaml\n"
                      "#sections/deps.yaml\n!include ../a.yaml ../b.yaml\n",
            "literal": "note: !!str |-\n  !include absent.json\n"
                       "dependencies: !include a.yaml b.yaml\n",
        }
        for name, content in yaml_cases.items():
            config = work / f"{name}.yaml"
            config.write_text(content, encoding="utf-8")
            output = work / name
            result = _invoke(binary, examples / "graph-model", config, output, cwd)
            if result.returncode:
                raise ValueError(f"{name} exited {result.returncode}: {(result.stderr + result.stdout)!r}")
            if (output / "order").read_text(encoding="utf-8").strip() != "order=source,sink":
                raise ValueError(f"{name}: wrong dependency order")
        (work / "include-loop.yaml").write_text("!include yaml-cycle.yaml\n", encoding="utf-8")
        for name, example, contents, expected in (
            ("cycle", "graph-model", "dependencies: {a: [b], b: [a]}\n", (b"ValidationError", b"dependency cycle")),
            ("missing-include", "filters", "data: !include absent.json\n", (b"FileNotFoundError", b"absent.json")),
            ("yaml-cycle", "graph-model", "dependencies: !include include-loop.yaml\n", (b"ValueError", b"include-loop.yaml")),
            ("misspelled-tag", "graph-model", "dependencies:\n  !inculde a.yaml\n", (b"ConstructorError", b"!inculde")),
        ):
            config = work / f"{name}.yaml"
            config.write_text(contents, encoding="utf-8")
            output = work / name
            result = _invoke(binary, examples / example, config, output, cwd)
            error = result.stdout + result.stderr
            if (result.returncode != 1 or any(token not in error for token in expected)
                    or any(token in error for token in (b"Traceback", b"MissingStyle", b"\x1b", b"ModuleNotFoundError"))
                    or any(path.is_file() for path in output.rglob("*"))):
                raise ValueError(f"{name}: wrong failure ({result.returncode}): {error!r}")
    print(f"Frozen archive passed: {len(EXAMPLES)} examples, {len(yaml_cases)} include cases, 4 rejected inputs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("standalone", type=Path)
    parser.add_argument("--require-linux-sources", action="store_true")
    args = parser.parse_args()
    check_archive(args.archive, args.standalone, require_linux_sources=args.require_linux_sources)
