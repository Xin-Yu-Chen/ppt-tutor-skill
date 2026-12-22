"""图表、渲染、路由、模型能力表的离线测试。"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runtime"))
sys.path.insert(0, str(ROOT))

import diagrams  # noqa: E402
import models  # noqa: E402
import render as render_mod  # noqa: E402
import router  # noqa: E402
from schema import validate_lesson, validate_slide  # noqa: E402


class DiagramTests(unittest.TestCase):
    def test_all_types_render(self):
        samples = {
            "flow": {"type": "flow", "title": "链", "nodes": [{"label": "a", "detail": "d"}, {"label": "b"}],
                     "edges": [{"label": "因为"}]},
            "cycle": {"type": "cycle", "title": "环", "nodes": [{"label": "a"}, {"label": "b"}, {"label": "c"}]},
            "compare": {"type": "compare", "title": "比", "columns": [
                {"title": "A", "rows": ["x", "y"]}, {"title": "B", "rows": ["z"]}]},
            "tree": {"type": "tree", "title": "树", "root": "根", "groups": [{"label": "组", "items": ["一", "二"]}]},
            "curve": {"type": "curve", "title": "线", "x_range": [0, 10], "y_range": [0, 10],
                      "y2_range": [0, 100], "y_label": "左轴", "y2_label": "右轴",
                      "series": [{"name": "a", "points": [[0, 1], [5, 5], [10, 8]]},
                                 {"name": "b", "axis": "right", "points": [[0, 10], [5, 60], [10, 90]]}],
                      "vline": {"x": 5, "label": "拐点"}},
            "matrix": {"type": "matrix", "title": "阵", "x_label": "X", "y_label": "Y",
                       "cells": [{"label": "a"}, {"label": "b"}, {"label": "c"}, {"label": "d"}]},
            "mindmap": {"type": "mindmap", "title": "导图", "root": "根",
                        "groups": [{"label": "支一", "items": ["要点一", "要点二"]},
                                   {"label": "支二", "items": ["要点三"]}]},
        }
        for t, spec in samples.items():
            svg = diagrams.render(spec)
            self.assertTrue(svg.startswith("<svg"), t)
            self.assertIn("</svg>", svg, t)
            self.assertIn("viewBox=\"0 0 360", svg, t)

    def test_escape(self):
        svg = diagrams.render({"type": "flow", "title": "<b>坏标题</b>",
                               "nodes": [{"label": "<script>alert(1)</script>"}, {"label": "b"}]})
        self.assertNotIn("<script>", svg)
        self.assertIn("&lt;script&gt;", svg)

    def test_validation_errors(self):
        bad = [
            {"type": "unknown", "title": "t"},
            {"type": "flow", "title": "t", "nodes": [{"label": "only one"}]},
            {"type": "compare", "title": "t", "columns": [{"title": "A", "rows": []}]},
            {"type": "curve", "title": "t", "series": [{"points": [[0, 1]]}]},
            {"type": "matrix", "title": "t", "cells": [{"label": "a"}]},
            {"type": "tree", "title": "t"},
            {"type": "mindmap", "title": "t", "root": "根", "groups": [{"label": "唯一", "items": ["x"]}]},
            {"type": "mindmap", "title": "t", "root": "根", "groups": [{"label": "甲", "items": []}, {"label": "乙", "items": ["x"]}]},
        ]
        for spec in bad:
            with self.assertRaises(ValueError):
                diagrams.validate(spec)

    def test_priority_and_optional_fields(self):
        base = {"index": 1, "page_title": "p", "raw_points": [], "core_sentence": "c",
                "terms": [{"term": "t", "plain": "p", "formal": "f"}],
                "layers": {"concept": "a", "relation": "b", "deep": "c"},
                "diagram": {"type": "flow", "title": "t", "nodes": [{"label": "a"}, {"label": "b"}]},
                "misconceptions": [], "summary": "s"}
        self.assertEqual(validate_slide(base), [])
        self.assertEqual(validate_slide({**base, "priority": "核心必考", "key_points": ["k"]}), [])
        self.assertTrue(validate_slide({**base, "priority": "随便写"}))


class RenderTests(unittest.TestCase):
    def test_example_lesson(self):
        lesson_path = ROOT / "examples" / "农业技术经济学-ch2" / "lesson.json"
        lesson = json.loads(lesson_path.read_text(encoding="utf-8"))
        self.assertEqual(validate_lesson(lesson), [])
        html_text = render_mod.render_lesson_html(lesson)
        self.assertIn("<title>", html_text)
        self.assertIn("<svg", html_text)
        self.assertGreaterEqual(html_text.count('<figure class="diagram">'), 3)  # 导图 + 两个单元图
        self.assertIn("navigator.clipboard", html_text)  # 反馈按钮脚本
        self.assertIn("答疑记录", html_text)
        self.assertNotIn("http://", html_text.replace("http://www.w3.org", ""))  # 无外链
        self.assertIn("prefers-color-scheme:dark", html_text)

    def test_bad_diagram_degrades(self):
        lesson = {
            "deck": {"title": "t"},
            "slides": [{
                "index": 1, "page_title": "p", "raw_points": [], "core_sentence": "c",
                "terms": [{"term": "t", "plain": "p", "formal": "f"}],
                "layers": {"concept": "a", "relation": "b", "deep": "c"},
                "diagram": {"type": "flow", "title": "t", "nodes": []},
                "misconceptions": [], "summary": "s",
            }],
        }
        html_text = render_mod.render_lesson_html(lesson)
        self.assertIn("配图未能渲染", html_text)


class RouterTests(unittest.TestCase):
    def test_scenarios(self):
        self.assertEqual(router.detect(1, 1, 300, ["image"])["scenario"], "single_slide")
        self.assertEqual(router.detect(1, 1, 500, ["text"])["scenario"], "focused_short")
        self.assertEqual(router.detect(1, 8, 4000, ["pptx"])["scenario"], "single_doc")
        self.assertEqual(router.detect(1, 20, 20000, ["pdf"])["scenario"], "big_doc")
        self.assertEqual(router.detect(3, 30, 30000, ["pdf", "pdf", "pdf"])["scenario"], "course_pack")

    def test_mindmap_only_for_long(self):
        self.assertFalse(router.strategy("single_slide")["mindmap"])
        self.assertTrue(router.strategy("course_pack")["mindmap"])
        self.assertTrue(router.strategy("big_doc")["mindmap"])


class ModelTests(unittest.TestCase):
    def test_profiles(self):
        p = models.profile("deepseek", "deepseek-chat")
        self.assertFalse(p["vision"])
        self.assertEqual(p["json_mode"], "on")
        self.assertTrue(models.profile("openai", "gpt-4o-mini")["vision"])
        self.assertTrue(models.profile("doubao", "doubao-vision-pro")["vision"])
        self.assertFalse(models.profile("doubao", "doubao-1-5-pro-32k-250115")["vision"])
        self.assertEqual(models.profile("deepseek", "deepseek-reasoner")["json_mode"], "off")
        unknown = models.profile("custom", "my-house-model")
        self.assertFalse(unknown["vision"])
        self.assertFalse(unknown["known"])


if __name__ == "__main__":
    unittest.main()