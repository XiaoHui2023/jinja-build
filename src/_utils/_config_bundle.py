from __future__ import annotations

import re
import shutil
import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path

from configlib import ConfigDocument, is_yaml, load_config_with_sources, yaml_include_paths

_BUNDLE_MARKER = re.compile(
    r"^\s*#\s*([\w./\\-]+\.(?:ya?ml|json5?|toml))\s*$",
    re.IGNORECASE,
)


def is_config_bundle_text(text: str) -> bool:
    """首条非空行是否为 ``#<文件名>`` 分段标记。"""
    for line in text.splitlines():
        if not line.strip():
            continue
        return _BUNDLE_MARKER.match(line) is not None
    return False


def parse_config_bundle(text: str) -> list[tuple[str, str]]:
    """按 ``# 文件名`` 拆成有序虚拟文件列表。"""
    sections: list[tuple[str, str]] = []
    current_name: str | None = None
    current_lines: list[str] = []

    for line in text.splitlines(keepends=True):
        marker = _BUNDLE_MARKER.match(line.rstrip("\r\n"))
        if marker:
            if current_name is not None:
                sections.append((current_name, "".join(current_lines)))
            current_name = marker.group(1)
            current_lines = []
            continue
        if current_name is None:
            if line.strip():
                raise ValueError("捆绑配置须以 #<文件名> 分段标记开头")
            continue
        current_lines.append(line)

    if current_name is None:
        return []

    sections.append((current_name, "".join(current_lines)))
    return sections


def _normalize_section_name(name: str) -> str:
    return name.replace("\\", "/")


def _bundle_path(root: Path, path: Path) -> Path:
    target = path.resolve()
    if not target.is_relative_to(root):
        raise ValueError(f"捆绑配置路径超出临时目录: {path}")
    return target


def _materialize_includes(
    root: Path, bundle_dir: Path, entry: Path, source_label: Callable[[Path], Path],
) -> None:
    visited: set[Path] = set()
    pending = [entry]
    while pending:
        source = pending.pop()
        if source in visited or not is_yaml(str(source)):
            continue
        visited.add(source)
        name = source_label(source)
        refs = yaml_include_paths(source.read_text(encoding="utf-8"), source_name=str(name))
        for ref in refs:
            relative = Path(ref)
            if relative.is_absolute():
                # The config loader reads explicit absolute paths without materialization.
                continue
            target = _bundle_path(root, source.parent / relative)
            if not target.exists():
                external = bundle_dir / target.relative_to(root)
                if not external.is_file():
                    raise FileNotFoundError(f"{name}: {ref} ({external})")
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(external, target)
            pending.append(target)


def load_bundle_document(path: Path) -> ConfigDocument | None:
    """加载 ``# 文件名`` 多段捆绑配置；非捆绑文件返回 ``None``。"""
    path = path.resolve()
    text = path.read_text(encoding="utf-8")
    if not is_config_bundle_text(text):
        return None

    sections = parse_config_bundle(text)
    if not sections:
        return None

    bundle_dir = path.parent
    with tempfile.TemporaryDirectory(prefix="jinja_build_cfg_") as tmp:
        root = Path(tmp).resolve()
        seen: set[Path] = set()
        for name, content in sections:
            dest = _bundle_path(root, root / _normalize_section_name(name))
            if dest in seen:
                raise ValueError(f"捆绑配置中重复的文件名: {name!r}")
            seen.add(dest)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding="utf-8")

        entry = _bundle_path(root, root / _normalize_section_name(sections[0][0]))

        def display_path(source: Path) -> Path:
            if not source.is_relative_to(root):
                return source
            relative = source.relative_to(root)
            return Path(f"{path}!") / relative if source in seen else bundle_dir / relative

        _materialize_includes(root, bundle_dir, entry, display_path)
        document = load_config_with_sources(entry, source_labeler=display_path)
        loaded = document.data
        if loaded is None or isinstance(loaded, Mapping):
            return ConfigDocument(
                dict(loaded) if loaded is not None else {},
                document.sources,
            )
        raise TypeError(
            f"捆绑配置入口 {sections[0][0]!r} 须解析为 mapping，"
            f"实际为 {type(loaded).__name__}"
        )


def load_bundle_config(path: Path) -> dict[str, object] | None:
    document = load_bundle_document(path)
    return document.data if document is not None else None


__all__ = [
    "is_config_bundle_text",
    "load_bundle_config",
    "load_bundle_document",
    "parse_config_bundle",
]
