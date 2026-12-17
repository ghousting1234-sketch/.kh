from __future__ import annotations

import unittest

from myx_code_analysis import MAX_SOURCE_CHARS, analyze_source


class MyxCodeAnalysisTests(unittest.TestCase):
    def test_python_ast_reports_syntax_and_structure(self) -> None:
        source = (
            "import json\n"
            "from pathlib import Path\n"
            "\n"
            "class Service:\n"
            "    async def run(self, values):\n"
            "        for value in values:\n"
            "            if value:\n"
            "                print(value)\n"
        )
        result = analyze_source("python", source)
        self.assertTrue(result["ok"])
        self.assertEqual(result["syntax"], "valid")
        self.assertEqual(result["metrics"]["imports"], 2)
        self.assertEqual(result["metrics"]["classes"], 1)
        self.assertEqual(result["metrics"]["functions"], 1)
        self.assertEqual(result["functions"][0]["async"], True)
        self.assertGreaterEqual(result["metrics"]["branches"], 2)
        self.assertFalse(result["executed"])
        self.assertFalse(result["stored"])

    def test_python_syntax_errors_return_line_and_no_source(self) -> None:
        result = analyze_source("python", "def broken(:\n    pass\n")
        self.assertEqual(result["syntax"], "invalid")
        syntax = next(item for item in result["findings"] if item["code"] == "SYNTAX_ERROR")
        self.assertEqual(syntax["line"], 1)
        self.assertNotIn("source", result)

    def test_possible_credentials_are_flagged_without_disclosing_values(self) -> None:
        secret = "DISCORD_TOKEN = 'example-secret-value-123456'"
        result = analyze_source("python", secret)
        finding = next(item for item in result["findings"] if item["code"] == "POSSIBLE_SECRET")
        self.assertEqual(finding["line"], 1)
        self.assertNotIn("example-secret-value-123456", str(result))

    def test_dynamic_execution_is_reported_not_performed(self) -> None:
        result = analyze_source("python", "value = eval(user_input)\n")
        self.assertTrue(any(item["code"] == "DYNAMIC_EXECUTION" for item in result["findings"]))
        self.assertFalse(result["executed"])

    def test_javascript_returns_metrics_and_declares_partial_syntax(self) -> None:
        source = (
            "import { readFile } from 'node:fs';\n"
            "class Panel {}\n"
            "async function loadData() { return readFile('x'); }\n"
            "const render = (items) => items.map(x => x.name);\n"
            "// TODO: improve cache\n"
        )
        result = analyze_source("javascript", source)
        self.assertEqual(result["syntax"], "not_checked")
        self.assertGreaterEqual(result["metrics"]["functions"], 2)
        self.assertEqual(result["metrics"]["classes"], 1)
        self.assertGreaterEqual(result["metrics"]["todos"], 1)
        self.assertIn("node:fs", result["imports"])

    def test_unsupported_language_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            analyze_source("ruby", "puts 'hello'")

    def test_empty_and_oversized_source_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            analyze_source("python", "  \n")
        with self.assertRaises(ValueError):
            analyze_source("python", "x" * (MAX_SOURCE_CHARS + 1))

    def test_language_is_normalized(self) -> None:
        result = analyze_source(" Python ", "def greet():\n    return 'hi'\n")
        self.assertEqual(result["language"], "python")
        self.assertEqual(result["syntax"], "valid")


if __name__ == "__main__":
    unittest.main()
