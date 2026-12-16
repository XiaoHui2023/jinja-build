from __future__ import annotations

import sys
import re
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from _utils import _config_bundle as bundle_module  # noqa: E402
from _utils._config_bundle import (  # noqa: E402
    is_config_bundle_text,
    load_bundle_config,
    parse_config_bundle,
)


class TestConfigBundle(unittest.TestCase):
    def test_parse_sections(self) -> None:
        text = textwrap.dedent(
            """
            #a.yaml
            key: 1

            #b.json
            {"x": 2}
            """
        ).strip()
        self.assertTrue(is_config_bundle_text(text))
        sections = parse_config_bundle(text)
        self.assertEqual([name for name, _ in sections], ["a.yaml", "b.json"])
        self.assertIn("key: 1", sections[0][1])

    def test_load_user_multifile_example(self) -> None:
        bundle = textwrap.dedent(
            """
            #a.yaml
            !include spec.yaml
            class_prefix: CLock_
            trees:
              - name: orion
              - nodes: ${vars.nodes}

            # spec.yaml
            vars:
              nodes:
                !include b.json
                !include c.yaml

            # b.json
            {
              "a": {"name": 6},
              "b": {"name": 7}
            }

            # c.yaml
            a:
              freq: 128
            """
        ).strip() + "\n"

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bundle.yaml"
            path.write_text(bundle, encoding="utf-8")
            loaded = load_bundle_config(path)
            self.assertIsNotNone(loaded)
            assert loaded is not None
            self.assertEqual(loaded["class_prefix"], "CLock_")
            self.assertEqual(loaded["vars"]["nodes"]["a"]["freq"], 128)
            self.assertEqual(loaded["trees"][1]["nodes"]["b"]["name"], 7)

    def test_non_bundle_returns_none(self) -> None:
        text = "class_prefix: X\n"
        self.assertFalse(is_config_bundle_text(text))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "plain.yaml"
            path.write_text(text, encoding="utf-8")
            self.assertIsNone(load_bundle_config(path))

    def test_strict_bundle_imports_nested_external_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "domain.json").write_text('{"ref": {"freq": 24}}', encoding="utf-8")
            (root / "nested").mkdir()
            (root / "nested/live.yaml").write_text("!include_unique [../domain.json]\n", encoding="utf-8")
            bundle = root / "bundle.yaml"
            bundle.write_text("#entry.yaml\nnodes: !include nested/live.yaml\n", encoding="utf-8")
            self.assertEqual(load_bundle_config(bundle), {"nodes": {"ref": {"freq": 24}}})
            (root / "domain.json").unlink()
            with self.assertRaisesRegex(FileNotFoundError, r"live.yaml: ../domain.json"):
                load_bundle_config(bundle)

    def test_bundle_section_cannot_write_outside_temporary_tree(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "bundle.yaml"
            bundle.write_text("#../outside.yaml\nvalue: 1\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "捆绑配置路径超出临时目录"):
                load_bundle_config(bundle)

    def test_strict_conflict_labels_embedded_and_external_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            external = root / "external.json"
            external.write_text('{"cpu/main": {"freq": 25}}', encoding="utf-8")
            bundle = root / "bundle.yaml"
            bundle.write_text("#entry.yaml\nnodes: !include_unique [embedded.json, external.json]\n"
                              '#embedded.json\n{"cpu/main": {"freq": 24}}\n', encoding="utf-8")
            embedded_label = Path(f"{bundle}!") / "embedded.json"
            entry_label = Path(f"{bundle}!") / "entry.yaml"
            expected = f"{entry_label}:1: conflicting key 'cpu/main' in {embedded_label} and {external}"
            with self.assertRaisesRegex(ValueError, re.escape(expected)) as conflict:
                load_bundle_config(bundle)
            self.assertNotIn("jinja_build_cfg_", str(conflict.exception))

    def test_strict_duplicate_members_label_nested_external_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "link.yaml").write_text("!include domain.json\n", encoding="utf-8")
            domain = root / "domain.json"
            domain.write_text('{"cpu/main": {"freq": 24, "freq": 25}}', encoding="utf-8")
            bundle = root / "bundle.yaml"
            bundle.write_text("#entry.yaml\nnodes: !include_unique [link.yaml]\n", encoding="utf-8")
            expected = f"{Path(f'{bundle}!') / 'entry.yaml'}:1: {domain}"
            with self.assertRaisesRegex(ValueError, re.escape(expected)) as duplicate:
                load_bundle_config(bundle)
            self.assertIn("Duplicate key", str(duplicate.exception))
            self.assertNotIn("jinja_build_cfg_", str(duplicate.exception))

    def test_shared_external_document_is_discovered_once(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "shared.yaml").write_text("!include_unique [domain.json]\n", encoding="utf-8")
            (root / "domain.json").write_text('{"ref": 24}', encoding="utf-8")
            for label in ("left", "right"):
                (root / f"{label}.yaml").write_text("!include shared.yaml\n", encoding="utf-8")
            bundle = root / "bundle.yaml"
            bundle.write_text("#entry.yaml\nleft: !include left.yaml\nright: !include right.yaml\n",
                              encoding="utf-8")
            with mock.patch.object(bundle_module, "yaml_include_paths",
                                   wraps=bundle_module.yaml_include_paths) as read_paths:
                self.assertEqual(load_bundle_config(bundle), {"left": {"ref": 24}, "right": {"ref": 24}})
            inspected = [call.kwargs["source_name"] for call in read_paths.call_args_list]
            expected = [Path(f"{bundle.resolve()}!") / "entry.yaml"]
            expected.extend(bundle.parent.resolve() / name for name in ("left.yaml", "right.yaml", "shared.yaml"))
            self.assertCountEqual(inspected, list(map(str, expected)))

    def test_rejects_duplicate_resolved_section_names(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "bundle.yaml"
            bundle.write_text("#a.yaml\nvalue: 1\n#sub/../a.yaml\nvalue: 2\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "捆绑配置中重复的文件名"):
                load_bundle_config(bundle)


if __name__ == "__main__":
    unittest.main()
