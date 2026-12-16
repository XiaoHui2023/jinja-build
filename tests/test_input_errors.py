import sys
import tempfile
import textwrap
import unittest
from io import StringIO
from pathlib import Path
from unittest import mock

from pydantic import BaseModel, ValidationError
from rich.console import Console

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from _utils._cli_user_error import AlreadyReportedError  # noqa: E402
from _utils._input_errors import (  # noqa: E402
    build_input_load_error_report,
    print_input_model_error,
)
from _utils._jinja_rich import configure_jinja_error_theme, jinja_error_console, theme_for_background  # noqa: E402


class Item(BaseModel):
    name: str
    qty: int


class Data(BaseModel):
    items: list[Item]


class InputErrorReportTests(unittest.TestCase):
    def test_validation_error_collects_all_fields(self) -> None:
        try:
            Data(items=[{"name": "a"}, {"name": "b", "qty": "x"}])
        except ValidationError as exc:
            report = build_input_load_error_report(
                exc,
                input_path=Path("in.json"),
                models_path=Path("template/models.py"),
                models_type=Data,
                stage="model",
            )

        self.assertEqual(report.exc_type, "ValidationError")
        self.assertEqual(len(report.field_errors), 2)
        self.assertEqual(report.field_errors[0].loc, "items[0].qty")
        self.assertEqual(report.field_errors[1].loc, "items[1].qty")
        self.assertIn("qty", report.field_errors[0].loc)
        self.assertEqual(report.models_type_name, "Data")

    def test_type_error_includes_init_hints(self) -> None:
        class Plain:
            def __init__(self, name: str) -> None:
                self.name = name

        try:
            Plain(unknown=1)  # type: ignore[call-arg]
        except TypeError as exc:
            report = build_input_load_error_report(
                exc,
                input_path=None,
                models_path=Path("models.py"),
                models_type=Plain,
                stage="model",
            )

        self.assertTrue(any("__init__ 参数" in hint for hint in report.hints))

    def test_print_writes_rich_output(self) -> None:
        configure_jinja_error_theme("light")
        try:
            Data(items=[{"name": "only"}])
        except ValidationError as exc:
            buffer = StringIO()
            shared = jinja_error_console()
            shared.file = buffer
            with mock.patch(
                "_utils._input_errors.jinja_error_console",
                return_value=shared,
            ):
                print_input_model_error(
                    exc,
                    input_path=Path("cfg.json"),
                    models_path=Path("template/models.py"),
                    models_type=Data,
                    stage="model",
                )
            text = buffer.getvalue()
            self.assertIn("ValidationError", text)
            self.assertIn("items[0].qty", text)
            self.assertIn("cfg.json", text)


class CoreInputErrorIntegrationTests(unittest.TestCase):
    def test_property_validation_reports_the_input_field_origin(self) -> None:
        from _case import TemplateProject

        with tempfile.TemporaryDirectory() as tmp:
            p = TemplateProject(Path(tmp))
            p.write_models(
                "from pydantic import BaseModel, ValidationError\n"
                "class Data(BaseModel):\n"
                "    limits: dict[str, str]\n"
                "    @property\n"
                "    def generated_value(self):\n"
                "        raise ValidationError.from_exception_data('Input', [\n"
                "            {'loc': ('limits', 'field'), 'type': 'int_parsing',"
                " 'input': self.limits['field']}])\n"
            )
            p.write_template("x.txt.j2", "{{ generated_value }}")
            p.write_json("bindings.json", {"field": "pll[hclk]"})
            entry = p.write_yaml("entry.yaml", "limits: !include bindings.json\n")
            for debug in (False, True):
                with self.subTest(debug_models=debug):
                    buffer = StringIO()
                    console = Console(file=buffer, width=180, theme=theme_for_background("dark"))
                    with mock.patch("_utils._input_errors.jinja_error_console", return_value=console):
                        with self.assertRaises(AlreadyReportedError) as caught:
                            options = {"debug_models": str(p.root / "debug.json")} if debug else {}
                            p.run(input_path=str(entry), **options)
                    self.assertIsInstance(caught.exception.source, ValidationError)
                    text = buffer.getvalue()
                    self.assertIn("limits.field", text)
                    self.assertIn("bindings.json", text)
                    self.assertIn("int_parsing", text)
                    self.assertIn("pll[hclk]", text)
                    self.assertTrue(p.output_is_empty())

    def test_imported_field_errors_point_to_external_and_bundled_files(self) -> None:
        from _case import TemplateProject

        with tempfile.TemporaryDirectory() as tmp:
            p = TemplateProject(Path(tmp))
            p.write_models("from pydantic import BaseModel\n"
                           "class Data(BaseModel):\n    clocks: dict[str, int]\n")
            p.write_template("x.txt.j2", "{{ clocks }}")
            p.write_json("domain-a.json", {"bus/cpu.core": []})
            p.write_json("domain-b.json", {"bus": {}})
            entry = "clocks: !include_unique [domain-a.json, domain-b.json]\n"
            direct = p.write_yaml("entry.yaml", entry)
            packed = p.write_yaml("packed.yaml", "# root.yaml\n" + entry
                                  + '# domain-a.json\n{"bus/cpu.core": []}\n')
            for source, origin in ((direct, "domain-a.json"),
                                   (packed, str(Path("packed.yaml!") / "domain-a.json"))):
                with self.subTest(source=source):
                    buffer = StringIO()
                    console = Console(file=buffer, width=180, theme=theme_for_background("dark"))
                    with mock.patch("_utils._input_errors.jinja_error_console", return_value=console):
                        with self.assertRaises(AlreadyReportedError):
                            p.run(input_path=str(source))
                    text = buffer.getvalue()
                    rows = [line.lstrip("│ ") for line in text.splitlines()]
                    for field, expected in (("clocks['bus/cpu.core']", origin),
                                            ("clocks.bus", "domain-b.json")):
                        index = next(i for i, row in enumerate(rows) if row.startswith(field + " "))
                        self.assertTrue(rows[index + 1].startswith(expected + " "), text)
                    self.assertNotIn("jinja_build_cfg_", text)
                    self.assertTrue(p.output_is_empty())

    def test_models_can_resolve_files_beside_the_input(self) -> None:
        from _case import TemplateProject  # noqa: E402

        with tempfile.TemporaryDirectory() as tmp:
            p = TemplateProject(Path(tmp))
            inputs = p.root / "inputs"
            inputs.mkdir()
            (inputs / "data").mkdir()
            (inputs / "data/peer.txt").write_text("from input directory", encoding="utf-8")
            plain = p.write_json("inputs/plain.json", {})
            bundled = p.write_yaml("inputs/packed.yaml", "#nested/entry.yaml\n{}\n")
            p.write_models(textwrap.dedent(
                """
                class Models:
                    def __init__(self, text="constructor"):
                        self.text = text

                    @classmethod
                    def model_validate_with_yaml_dir(cls, data, *, yaml_dir=None):
                        return cls((yaml_dir / "data/peer.txt").read_text(encoding="utf-8"), **data)
                """
            ))
            p.write_template("x.txt.j2", "{{ text }}\n")
            for source in (plain, bundled):
                with self.subTest(source=source.name):
                    p.run(input_path=str(source))
                    self.assertEqual(p.read_output_text("x.txt"), "from input directory")
            p.run(input_path=str(inputs))
            for source in (plain, bundled):
                self.assertEqual(p.read_output_text(f"{source.stem}/x.txt"), "from input directory")
            p.run()
            self.assertEqual(p.read_output_text("x.txt"), "constructor")

    def test_pydantic_validation_still_raises(self) -> None:
        from _case import TemplateProject  # noqa: E402

        with tempfile.TemporaryDirectory() as tmp:
            p = TemplateProject(Path(tmp))
            p.write_models(
                textwrap.dedent(
                    """
                    from pydantic import BaseModel


                    class Item(BaseModel):
                        name: str
                        qty: int

                    class Data(BaseModel):
                        items: list[Item]
                    """
                )
            )
            p.write_json("in.json", {"items": [{"name": "a"}]})
            p.write_template("x.txt.j2", "{{ items[0].name }}\n")
            with self.assertRaises(AlreadyReportedError) as ctx:
                p.run(input_path=str(p.root / "in.json"))
            self.assertIsInstance(ctx.exception.source, ValidationError)


if __name__ == "__main__":
    unittest.main()
