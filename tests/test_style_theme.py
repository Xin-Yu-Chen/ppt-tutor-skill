"""版式升级相关：饼图/条形图、即用即释、开篇导读、主题换色。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runtime"))

import diagrams  # noqa: E402
import render as render_mod  # noqa: E402
from schema import _gloss_errors, validate_intro, validate_lesson  # noqa: E402


def _lesson(**extra) -> dict:
    base = {
        "deck": {"title": "测试讲义"},
        "slides": [{
            "index": 1, "page_title": "一页", "raw_points": [], "core_sentence": "边际报酬递减",
            "terms": [{"term": "MP", "plain": "多投一份多收多少", "formal": "边际产量"}],
            "layers": {"concept": "边际产量{{MP|Marginal Product，多投一单位要素的产量增量}}递减",
                       "relation": "MP 与 AP 相交于 AP 最大处", "deep": "因为固定要素被摊薄"},
            "diagram": {"type": "curve", "title": "线", "series": [{"name": "MP", "points": [[0, 1], [5, 5]]}]},
            "misconceptions": [], "summary": "s",
        }],
    }
    base.update(extra)
    return base


class PieBarTests(unittest.TestCase):
    def test_pie_render(self):
        svg = diagrams.render({"type": "pie", "title": "收益构成", "center": "合计 177.3",
                               "items": [{"label": "y1 玉米", "value": 114.47},
                                         {"label": "y2 大豆", "value": 62.83}]})
        self.assertTrue(svg.startswith("<svg"))
        self.assertEqual(svg.count("<path"), 2)
        self.assertIn("64.6%", svg.replace("65%", "64.6%"))  # 至少出现一个百分比
        self.assertIn("</svg>", svg)

    def test_bar_render(self):
        svg = diagrams.render({"type": "bar", "title": "分配与收益", "unit": "%", "max": 100,
                               "items": [{"label": "饲料占比", "value": 8, "note": "投入结构"},
                                         {"label": "收益占比", "value": 5}]})
        self.assertIn("<rect", svg)
        self.assertIn("8%", svg)
        self.assertIn("投入结构", svg)

    def test_pie_bar_validation(self):
        bad = [
            {"type": "pie", "title": "t", "items": [{"label": "只有一个", "value": 1}]},
            {"type": "pie", "title": "t", "items": [{"label": "a", "value": 0}, {"label": "b", "value": 1}]},
            {"type": "bar", "title": "t", "items": [{"label": "a", "value": "x"}, {"label": "b", "value": 1}]},
        ]
        for spec in bad:
            with self.assertRaises(ValueError):
                diagrams.validate(spec)
        diagrams.validate({"type": "pie", "title": "t",
                           "items": [{"label": "a", "value": 1}, {"label": "b", "value": 2}]})
        diagrams.validate({"type": "bar", "title": "t",
                           "items": [{"label": "a", "value": 1}, {"label": "b", "value": 2}]})


class GlossTests(unittest.TestCase):
    def test_gloss_renders_inline(self):
        html = render_mod._md("边际产量{{MP|Marginal Product，产量增量}}递减")
        self.assertIn('<span class="g">MP</span>', html)
        self.assertIn('<span class="gn">（Marginal Product，产量增量）</span>', html)
        self.assertNotIn("{{", html)

    def test_gloss_in_problem_steps(self):
        lesson = _lesson()
        lesson["slides"][0]["problems"] = [{
            "no": "例4—1", "prompt": "求最佳投入", "given": ["{{Py|产品价格}} = 2"],
            "ask": ["x*"], "steps": [{"expr": "MP = {{Px|要素价格}} / Py", "why": "均衡条件"}],
            "answer": "x* = 26.67", "check": "MP 回代等于 1/13",
        }]
        html = render_mod.render_lesson_html(lesson)
        self.assertIn('<span class="g">Py</span>', html)
        self.assertIn('<span class="g">Px</span>', html)
        self.assertNotIn("{{", html)

    def test_gloss_validation(self):
        self.assertTrue(_gloss_errors("{{MP}}", "t"))
        self.assertTrue(_gloss_errors("未闭合 {{MP|解释", "t"))
        self.assertTrue(_gloss_errors("{{MP|" + "长" * 61 + "}}", "t"))
        self.assertEqual(_gloss_errors("{{MP|产量增量}}", "t"), [])
        lesson = _lesson()
        lesson["slides"][0]["layers"]["concept"] = "未闭合 {{MP|解释"
        self.assertTrue(validate_lesson(lesson))


class IntroTests(unittest.TestCase):
    def test_intro_renders_before_overview(self):
        lesson = _lesson(intro={
            "topic": "本章讲生产要素投入多少才划算。",
            "bridge": "承接第三章的需求函数，把一种要素换成两种。",
            "prerequisites": ["会求一阶导数", "知道平均量的含义"],
            "outcomes": ["能判断投入量落在第几阶段"],
        })
        html = render_mod.render_lesson_html(lesson)
        self.assertIn('id="intro"', html)
        self.assertIn("承接第三章", html)
        self.assertLess(html.index('id="intro"'), html.index('id="s1"'))

    def test_intro_optional(self):
        html = render_mod.render_lesson_html(_lesson())
        self.assertNotIn('id="intro"', html)

    def test_intro_validation(self):
        self.assertTrue(validate_intro({"topic": "x"}))  # 缺先修/承接
        self.assertTrue(validate_intro({"prerequisites": ["a"]}))  # 缺 topic
        self.assertEqual(validate_intro({"topic": "x", "bridge": "y"}), [])
        self.assertEqual(validate_intro(None), [])


class ThemeTests(unittest.TestCase):
    def test_theme_switch_present(self):
        html = render_mod.render_lesson_html(_lesson())
        for key in ('data-set-theme="paper"', 'data-set-theme="ink"', 'data-set-theme="amber"'):
            self.assertIn(key, html)
        self.assertIn(':root[data-theme="amber"]', html)
        self.assertIn(':root[data-theme="ink"]', html)
        self.assertIn("pdt-theme", html)  # 记住选择
        self.assertIn("@media print", html)


if __name__ == "__main__":
    unittest.main()
