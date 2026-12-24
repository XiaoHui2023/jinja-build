from __future__ import annotations

import re
import tempfile
from collections.abc import Mapping
from pathlib import Path

from configlib import load_config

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


def load_bundle_config(path: Path) -> dict[str, object] | None:
    """加载 ``# 文件名`` 多段捆绑配置；非捆绑文件返回 ``None``。"""
    text = path.read_text(encoding="utf-8")
    if not is_config_bundle_text(text):
        return None

    sections = parse_config_bundle(text)
    if not sections:
        return None

    bundle_dir = path.parent.resolve()
    with tempfile.TemporaryDirectory(prefix="jinja_build_cfg_") as tmp:
        root = Path(tmp).resolve()
        seen: set[Path] = set()
        for name, content in sections:
            dest = (root / _normalize_section_name(name)).resolve()
            if not dest.is_relative_to(root):
                raise ValueError(f"Bundle section escapes its root: {name!r}")
            if dest in seen:
                raise ValueError(f"捆绑配置中重复的文件名: {name!r}")
            seen.add(dest)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding="utf-8")

        def resolve_include(source: Path, reference: str) -> Path:
            target = Path(reference)
            if target.is_absolute() or not source.is_relative_to(root):
                return source.parent / target
            staged = (source.parent / target).resolve()
            if staged.is_relative_to(root) and staged.is_file():
                return staged
            return bundle_dir / source.parent.relative_to(root) / target

        entry = root / _normalize_section_name(sections[0][0])
        loaded = load_config(entry, resolve_include=resolve_include)
        if loaded is None:
            return {}
        if isinstance(loaded, Mapping):
            return dict(loaded)
        raise TypeError(
            f"捆绑配置入口 {sections[0][0]!r} 须解析为 mapping，"
            f"实际为 {type(loaded).__name__}"
        )


__all__ = [
    "is_config_bundle_text",
    "load_bundle_config",
    "parse_config_bundle",
]
