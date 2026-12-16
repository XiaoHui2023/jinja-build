import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from _utils._jinja_rich import (  # noqa: E402
    configure_jinja_error_theme,
    detect_background,
    jinja_error_console,
    normalize_theme_mode,
    reset_jinja_error_console,
    resolve_background,
    theme_for_background,
)


class ThemeModeTests(unittest.TestCase):
    def tearDown(self) -> None:
        reset_jinja_error_console()

    def test_normalize_invalid_falls_back_to_auto(self) -> None:
        self.assertEqual(normalize_theme_mode("AUTO"), "auto")
        self.assertEqual(normalize_theme_mode("bogus"), "auto")

    def test_resolve_auto_unknown_defaults_dark(self) -> None:
        with mock.patch("_utils._jinja_rich.detect_background", return_value="unknown"):
            self.assertEqual(resolve_background("auto"), "dark")

    def test_resolve_auto_light(self) -> None:
        with mock.patch("_utils._jinja_rich.detect_background", return_value="light"):
            self.assertEqual(resolve_background("auto"), "light")

    def test_colorfgbg_dark(self) -> None:
        with mock.patch.dict("os.environ", {"COLORFGBG": "15;0"}, clear=False):
            self.assertEqual(detect_background(), "dark")

    def test_colorfgbg_light(self) -> None:
        with mock.patch.dict("os.environ", {"COLORFGBG": "0;15"}, clear=False):
            self.assertEqual(detect_background(), "light")

    def test_configure_none_disables_color(self) -> None:
        configure_jinja_error_theme("none")
        console = jinja_error_console()
        self.assertTrue(console.no_color)

    def test_configure_dark_uses_dark_theme(self) -> None:
        configure_jinja_error_theme("dark")
        console = jinja_error_console()
        self.assertEqual(
            console.get_style("error.message").color,
            theme_for_background("dark").styles["error.message"].color,
        )

    def test_configure_light_uses_light_theme(self) -> None:
        configure_jinja_error_theme("light")
        console = jinja_error_console()
        self.assertEqual(
            console.get_style("error.message").color,
            theme_for_background("light").styles["error.message"].color,
        )

    def test_detect_without_colorfgbg_is_unknown(self) -> None:
        with mock.patch.dict(os.environ, {"COLORFGBG": ""}, clear=False):
            self.assertEqual(detect_background(), "unknown")

    def test_configure_auto_without_hint_is_instant(self) -> None:
        with mock.patch("_utils._jinja_rich.detect_background", return_value="unknown"):
            configure_jinja_error_theme("auto")
            self.assertEqual(resolve_background("auto"), "dark")


class MainThemeArgTests(unittest.TestCase):
    def tearDown(self) -> None:
        reset_jinja_error_console()

    def _get_args(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "jinja_build_main",
            SRC / "__main__.py",
        )
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.get_args

    def test_get_args_theme_defaults_to_auto(self) -> None:
        get_args = self._get_args()
        with mock.patch("sys.argv", ["jinja-build", "-t", "x", "-o", "y"]):
            args = get_args()
        self.assertEqual(args.theme, "auto")

    def test_get_args_theme_explicit(self) -> None:
        get_args = self._get_args()
        with mock.patch(
            "sys.argv",
            ["jinja-build", "-t", "x", "-o", "y", "--theme", "light"],
        ):
            args = get_args()
        self.assertEqual(args.theme, "light")

    def test_none_theme_preserves_input_error_without_terminal_styles(self) -> None:
        from _case import TemplateProject

        with tempfile.TemporaryDirectory() as directory:
            project = TemplateProject(Path(directory))
            project.write_models("from pydantic import BaseModel\nclass Models(BaseModel):\n    freq: int\n")
            project.write_template("out.txt.j2", "{{ freq }}")
            config = project.root / "clock.json"
            config.write_text('{"freq":"\u4e2d\U0001f527"}', encoding="utf-8")
            for encoding, displayed in (("utf-8", "\U0001f527"), ("cp936", "\\U0001f527")):
                with self.subTest(encoding=encoding):
                    result = subprocess.run(
                        [sys.executable, str(SRC / "__main__.py"), "-t", str(project.template),
                         "-i", str(config), "-o", str(project.output), "--theme", "none"],
                        capture_output=True, text=True, encoding=encoding, timeout=20,
                        env=os.environ | {"PYTHONIOENCODING": f"{encoding}:strict", "COLUMNS": "240"},
                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                    )
                    output = result.stdout + result.stderr
                    self.assertEqual(result.returncode, 1, output)
                    self.assertFalse(project.output.exists())
                    for text in ("ValidationError", "freq", "clock.json", "\u4e2d" + displayed):
                        self.assertIn(text, output)
                    self.assertNotIn("Traceback", output)
                    self.assertNotIn("\x1b", output)


if __name__ == "__main__":
    unittest.main()
