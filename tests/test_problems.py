"""解题能力（problems 字段）的离线测试：校验 + HTML 渲染 + Word 导出。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runtime"))
sys.path.insert(0, str(ROOT))

import render as render_mod  # noqa: E402
from schema import validate_problems  # noqa: E402

PROBLEM = {
    "no": "例4-1",
    "title": "饲料最佳投入量",
    "prompt": "已知 y = 3x + 0.2x² − 0.005x³，Px = 9，Py = 3，求最佳投入量。",
    "given": ["y = 3x + 0.2x² − 0.005x³", "Px/Py = 3"],
    "ask": ["最佳投入量"],
    "steps": [
        {"expr": "MP = 3 + 0.4x − 0.015x²", "why": "对总产量求导"},
        {"expr": "3 + 0.4x − 0.015x² = 3", "why": "代入 MP = Px/Py"},
        {"expr": "x = 26.67", "why": "解二次方程，另一根 0 舍去"},
    ],
    "answer": "最佳投入量 26.67 单位",
    "check": "AP 最大 x=20、MP=0 处 x=32.77，26.67 落在区间内",
    "trap": "解完不校验是否在第二阶段",
    "errata": "教材写 26.6，按条件应为 26.67",
}


def _slide(**over) -> dict:
    s = {
        "index": 1,
        "page_title": "单项要素最佳投入",
        "core_sentence": "边际产值等于边际成本时利润最大。",
        "raw_points": ["MP = Px/Py"],
        "terms": [{"term": "边际产量", "plain": "多投一份多收多少", "formal": "MP = dy/dx"}],
        "layers": {"concept": "c", "relation": "r", "deep": "d"},
        "misconceptions": ["只看 MP 不看区间 → 要校验第二阶段"],
        "summary": "是什么；怎么串；怎么考",
    }
    s.update(over)
    return s


class ProblemSchemaTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate_problems([PROBLEM]), [])

    def test_missing_steps_and_answer(self):
        errs = validate_problems([{"no": "例1", "prompt": "题", "steps": []}])
        self.assertTrue(any("steps" in e for e in errs))
        self.assertTrue(any("answer" in e for e in errs))

    def test_step_needs_why(self):
        bad = dict(PROBLEM)
        bad["steps"] = [{"expr": "x = 1"}]
        self.assertTrue(any("why" in e for e in validate_problems([bad])))

    def test_not_a_list(self):
        self.assertTrue(validate_problems({"no": "例1"}))


class ProblemRenderTests(unittest.TestCase):
    def test_html_contains_all_parts(self):
        html = render_mod.render_lesson_html({
            "deck": {"title": "测试讲义"},
            "slides": [_slide(problems=[PROBLEM])],
        })
        for token in ("例题与习题精解", "例4-1", "MP = 3 + 0.4x", "26.67 单位",
                      "验算", "易错", "与教材原解不一致处"):
            self.assertIn(token, html)

    def test_html_escapes_and_handles_empty(self):
        weird = dict(PROBLEM, prompt="<script>alert(1)</script>")
        html = render_mod.render_lesson_html({
            "deck": {"title": "t"}, "slides": [_slide(problems=[weird])],
        })
        self.assertNotIn("<script>alert(1)</script>", html)
        no_p = render_mod.render_lesson_html({"deck": {"title": "t"}, "slides": [_slide()]})
        self.assertNotIn("例题与习题精解", no_p)


class ProblemDocxTests(unittest.TestCase):
    def test_docx_export(self):
        try:
            import docx  # noqa: F401
        except ImportError:
            self.skipTest("python-docx 未安装")
        sys.path.insert(0, str(ROOT / "scripts"))
        import export_docx  # noqa: E402
        lesson = {"deck": {"title": "测试讲义"}, "slides": [_slide(problems=[PROBLEM])]}
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "t.docx"
            export_docx.build_docx(lesson, out, with_images=False)
            self.assertTrue(out.exists() and out.stat().st_size > 5000)


if __name__ == "__main__":
    unittest.main()
