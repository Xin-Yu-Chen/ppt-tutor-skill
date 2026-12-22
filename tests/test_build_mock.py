"""用假模型跑通 build / revise / ask 全链路（不联网）。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runtime"))
sys.path.insert(0, str(ROOT / "scripts"))

import providers  # noqa: E402
import tutor  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples" / "农业技术经济学-ch2" / "lesson.json").read_text(encoding="utf-8"))


def _build_args(files, out, **kw):
    base = dict(files=[str(f) for f in files], provider="deepseek", model=None, api_key="x",
                base_url=None, out=str(out), slides="", scenario="auto", title="", course="",
                temperature=0.3, max_tokens=4096, no_overview=False, no_images=True,
                force_mindmap=False, vision_model=None, vision_provider=None, vision_backend="auto")
    base.update(kw)
    return Namespace(**base)


class BuildMockTests(unittest.TestCase):
    def _make_pptx(self, tmp: Path) -> Path:
        from pptx import Presentation
        deck = tmp / "demo.pptx"
        prs = Presentation()
        for s in EXAMPLE["slides"]:
            sl = prs.slides.add_slide(prs.slide_layouts[1])
            sl.shapes.title.text = s["page_title"]
            sl.placeholders[1].text = "\n".join(s["raw_points"])
        prs.save(str(deck))
        return deck

    def test_build_then_revise_then_ask(self):
        prompts_seen = []

        def fake_chat(provider, messages, **kwargs):
            user = messages[-1]["content"]
            prompts_seen.append(user)
            if "生成总览" in user or "总览对象" in user or "【材料摘要】" in user:
                return json.dumps(EXAMPLE["overview"], ensure_ascii=False)
            if "【学生反馈】" in user:
                new = json.loads(json.dumps(EXAMPLE["slides"][0], ensure_ascii=False))
                new["layers"]["deep"] = new["layers"]["deep"] + "\n（按反馈补：多给了一个最小算例。）"
                return json.dumps(new, ensure_ascii=False)
            if "【学生的问题】" in user:
                return json.dumps({"answer": "因为总产量是边际产量的累加。", "analogy": "像往杯里倒水，每杯越来越少但水位还在升。",
                                   "followup": "那边际产量为 0 时呢？"}, ensure_ascii=False)
            for s in EXAMPLE["slides"]:
                if f"第 {s['index']} 单元" in user:
                    return "```json\n" + json.dumps(s, ensure_ascii=False) + "\n```"
            raise AssertionError("unexpected prompt: " + user[:120])

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            deck = self._make_pptx(tmp)
            out = tmp / "out"

            orig = providers.chat
            providers.chat = fake_chat
            try:
                rc = tutor.cmd_build(_build_args([deck], out))
                self.assertEqual(rc, 0)

                lesson_p = out / "lesson.json"
                lesson = json.loads(lesson_p.read_text(encoding="utf-8"))
                self.assertEqual(len(lesson["slides"]), 2)
                self.assertEqual(lesson["route"]["scenario"], "single_doc")
                self.assertIn("<svg", (out / "index.html").read_text(encoding="utf-8"))
                self.assertEqual(lesson["slides"][0]["source"], "demo.pptx 第1页")

                # ---- revise
                before = lesson["slides"][0]["layers"]["deep"]
                rc = tutor.cmd_revise(Namespace(
                    lesson=str(lesson_p), slide="1", feedback="太浅了", provider="deepseek",
                    model=None, api_key="x", base_url=None, temperature=0.3, max_tokens=4096))
                self.assertEqual(rc, 0)
                lesson2 = json.loads(lesson_p.read_text(encoding="utf-8"))
                self.assertNotEqual(lesson2["slides"][0]["layers"]["deep"], before)
                self.assertEqual(lesson2["slides"][1], lesson["slides"][1])  # 其它单元不动

                # ---- ask
                rc = tutor.cmd_ask(Namespace(
                    lesson=str(lesson_p), q="边际产量一直在降为什么总产量还在涨？", slide="2",
                    provider="deepseek", model=None, api_key="x", base_url=None,
                    temperature=0.3, max_tokens=4096))
                self.assertEqual(rc, 0)
                lesson3 = json.loads(lesson_p.read_text(encoding="utf-8"))
                self.assertEqual(len(lesson3["qa"]), 1)
                self.assertIn("累加", lesson3["qa"][0]["answer"])
                html_text = (out / "index.html").read_text(encoding="utf-8")
                self.assertIn("答疑记录", html_text)
                self.assertIn("打个比方", html_text)
            finally:
                providers.chat = orig

    def test_course_pack_requests_mindmap(self):
        """多文件 → 走 course 提示词，要求总览含 mindmap。"""
        seen = {}

        def fake_chat(provider, messages, **kwargs):
            user = messages[-1]["content"]
            if "【材料摘要】" in user:
                seen["overview_user"] = user
                seen["overview_system"] = messages[0]["content"]
                return json.dumps(EXAMPLE["overview"], ensure_ascii=False)
            if "第 1 单元" in user:
                return json.dumps(EXAMPLE["slides"][0], ensure_ascii=False)
            raise AssertionError("unexpected")

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "a.txt").write_text("# 第一章\n边际产量是增量。\n", encoding="utf-8")
            (tmp / "b.txt").write_text("# 第二章\n报酬递减规律。\n", encoding="utf-8")
            orig = providers.chat
            providers.chat = fake_chat
            try:
                rc = tutor.cmd_build(_build_args([tmp / "a.txt", tmp / "b.txt"], tmp / "out",
                                                 no_overview=False, slides="1"))
                self.assertEqual(rc, 0)
            finally:
                providers.chat = orig
            self.assertIn("mindmap", seen["overview_user"])
            self.assertIn("思维导图", seen["overview_system"])

    def test_pick_units_parse_json(self):
        us = [{"index": i, "source": "x", "title": "t", "texts": [], "tables": [], "notes": "",
               "images": [], "char_count": 0, "needs_vision": False} for i in range(1, 9)]
        self.assertEqual([u["index"] for u in tutor.pick_units(us, "1,3-5")], [1, 3, 4, 5])
        self.assertEqual(tutor.parse_json_reply('```json\n{"a":1}\n```')["a"], 1)
        self.assertEqual(tutor.parse_json_reply('前言 {"a": {"b": 2}} 尾巴')["a"]["b"], 2)


if __name__ == "__main__":
    unittest.main()