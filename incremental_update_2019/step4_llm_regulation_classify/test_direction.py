"""Offline parity checks. No provider clients or secrets are used."""
import ast
import csv
import json
import runpy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import openpyxl

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / "step4_llm_regulation_classify/LLM_on_full_sample"
ORIGINAL = OLD / "1_run_full_sample_4o_opus.py"
NEW = HERE / "3_classify_direction.py"


def calls(tree):
    return sorted(ast.dump(n) for n in ast.walk(tree) if isinstance(n, ast.Call)
                  and isinstance(n.func, ast.Attribute) and n.func.attr == "create")


class Parity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runner = runpy.run_path(str(NEW))
        cls.bills = cls.runner["load"]()

    def test_original(self):
        tree = ast.parse(ORIGINAL.read_text(encoding="utf-8"))
        self.assertEqual(calls(tree), calls(ast.parse(NEW.read_text(encoding="utf-8"))))
        # Only evaluate selected literals and the message formatter, never the old API loop.
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
                if name in ("GPT_MODEL", "OPUS_MODEL", "EXPECTED_FIELDS", "MAX_FULL_TEXT"):
                    self.assertEqual(ast.literal_eval(node.value), self.runner[name])
        formatter = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "build_user_message")
        env = dict(get_summary=self.runner["summaries"].get, get_full_text=self.runner["texts"].get)
        exec(compile(ast.Module(body=[formatter], type_ignores=[]), str(ORIGINAL), "exec"), env)
        for row in self.bills:
            text = self.runner["texts"][row["bill_id"]]
            expected = env["build_user_message"](row)
            if len(text) > 60000:
                expected = expected[:-len(text)] + text[:60000] + "\n\n[... truncated at 60,000 chars ...]"
            self.assertEqual(expected, self.runner["build_user_message"](row))
        with (OLD/"OUTPUT/2026-10-01_161152/regulation_direction_full_4o_opus.csv").open(encoding="utf-8-sig") as f:
            old_ids = {r["bill_id"] for r in csv.DictReader(f)}
        self.assertEqual(len(old_ids), 1132)
        self.assertTrue(old_ids.isdisjoint(r["bill_id"] for r in self.bills))

    def test_resume_and_review(self):
        run = self.runner["run"]
        bills = self.bills[:2]
        def response(effect):
            return json.dumps(dict(dict.fromkeys(self.runner["EXPECTED_FIELDS"], "n/a"), net_effect=effect))
        gpt, opus = Mock(), Mock()
        gpt.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=response(1)))],
            usage=SimpleNamespace(prompt_tokens=100, completion_tokens=50))
        opus.messages.create.side_effect = [
            SimpleNamespace(content=[SimpleNamespace(text=response(v))],
                            usage=SimpleNamespace(input_tokens=100, output_tokens=50)) for v in [1,-1]]
        with tempfile.TemporaryDirectory() as tmp, patch.dict(run.__globals__, OUT=Path(tmp)), \
                patch.dict("os.environ", OPENAI_API_KEY="test", ANTHROPIC_API_KEY="test"), \
                patch("openai.OpenAI", return_value=gpt), patch("anthropic.Anthropic", return_value=opus):
            run(bills)
            run(bills)
            self.assertEqual(gpt.chat.completions.create.call_count, 2)
            self.assertEqual(opus.messages.create.call_count, 2)
            wb = openpyxl.load_workbook(next(Path(tmp).glob("*.xlsx")))
            self.assertEqual(wb.active.max_row, 2)
            self.assertEqual(wb.active["A2"].value, bills[1]["bill_id"])
            wb.close()


if __name__ == "__main__":
    unittest.main()
