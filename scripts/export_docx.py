# -*- coding: utf-8 -*-
"""把 lesson.json 导出为带配图的 Word 文档：图型 → PNG → 嵌入 .docx。

用法（在 skill 目录或任意目录执行均可）：
    python scripts/export_docx.py <lesson.json> [-o 输出.docx] [--no-images]

图 → PNG 的三条路，自动依次尝试：
  1) Playwright + Chromium 截图（本机已验证可用，效果最好）
  2) cairosvg / rsvg-convert（若已安装）
  3) 都不可用 → 文字版 docx（降级并在终端告警，不静默丢图）
"""
from __future__ import annotations

import argparse
import asyncio
import json
import pathlib
import re
import shutil
import subprocess
import sys

SKILL = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "runtime"))
import diagrams  # noqa: E402

from docx import Document  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402

GREEN = RGBColor(0x2E, 0x7D, 0x4F)
DARK = RGBColor(0x1F, 0x2A, 0x22)
MUTED = RGBColor(0x6F, 0x7B, 0x72)
HOT = RGBColor(0xB3, 0x40, 0x1C)
FONT = "Microsoft YaHei"


# ------------------------------------------------------------------ 图 → PNG
def _collect_jobs(lesson: dict):
    jobs = []
    ov = lesson.get("overview") or {}
    if ov.get("mindmap"):
        jobs.append(("mindmap", ov["mindmap"]))
    for s in lesson.get("slides") or []:
        if s.get("index") and s.get("diagram"):
            jobs.append((f"slide{s['index']}", s["diagram"]))
        if s.get("index") and s.get("diagram_b"):
            jobs.append((f"slide{s['index']}b", s["diagram_b"]))
    for i, qa in enumerate(lesson.get("qa") or [], 1):
        if qa.get("diagram"):
            jobs.append((f"qa{i}", qa["diagram"]))
    return jobs


def _render_with_playwright(jobs, img_dir: pathlib.Path) -> dict:
    from playwright.async_api import async_playwright

    async def run():
        pngs = {}
        async with async_playwright() as p:
            try:
                b = await p.chromium.launch()
            except Exception:
                b = await p.chromium.launch(executable_path="/usr/local/bin/chromium")
            pg = await b.new_page(viewport={"width": 760, "height": 1200}, device_scale_factor=2)
            for name, spec in jobs:
                svg = diagrams.render(spec)
                html = (
                    "<!doctype html><html><head><meta charset='utf-8'>"
                    "<style>body{margin:0;padding:18px;background:#fff}"
                    "svg{width:720px;max-width:100%;height:auto}</style></head>"
                    f"<body>{svg}</body></html>"
                )
                await pg.set_content(html)
                path = img_dir / f"{name}.png"
                await pg.locator("svg").screenshot(path=str(path))
                pngs[name] = path
            await b.close()
        return pngs

    return asyncio.run(run())


def _render_with_cairosvg(jobs, img_dir: pathlib.Path) -> dict:
    import cairosvg  # type: ignore

    pngs = {}
    for name, spec in jobs:
        svg = diagrams.render(spec).replace('width="100%"', 'width="720"')
        path = img_dir / f"{name}.png"
        cairosvg.svg2png(bytestring=svg.encode("utf-8"), write_to=str(path), scale=2)
        pngs[name] = path
    return pngs


def _render_with_rsvg(jobs, img_dir: pathlib.Path) -> dict:
    pngs = {}
    for name, spec in jobs:
        svg = diagrams.render(spec).replace('width="100%"', 'width="720"')
        tmp = img_dir / f"{name}.svg"
        tmp.write_text(svg, encoding="utf-8")
        path = img_dir / f"{name}.png"
        subprocess.run(["rsvg-convert", "-z", "2", "-o", str(path), str(tmp)], check=True)
        tmp.unlink(missing_ok=True)
        pngs[name] = path
    return pngs


def render_pngs(lesson: dict, img_dir: pathlib.Path) -> dict:
    jobs = _collect_jobs(lesson)
    if not jobs:
        return {}
    img_dir.mkdir(parents=True, exist_ok=True)
    for fn in (_render_with_playwright, _render_with_cairosvg, _render_with_rsvg):
        try:
            return fn(jobs, img_dir)
        except Exception as e:  # 换下一条路
            print(f"[warn] {fn.__name__} 不可用：{type(e).__name__}: {e}")
    print("[warn] 三条图→PNG 路径都失败，将导出纯文字 Word（图省略）")
    return {}


# ------------------------------------------------------------------ 排版 helpers
GLOSS_RE = re.compile(r"\{\{(.+?)\|(.+?)\}\}")


def add_runs(par, text, bold=False, color=None, size=None):
    text = GLOSS_RE.sub(lambda m: f"{m.group(1)}（{m.group(2)}）", text or "")
    for i, part in enumerate(re.split(r"\*\*", text)):
        if not part:
            continue
        r = par.add_run(part)
        r.bold = bold or (i % 2 == 1)
        if color:
            r.font.color.rgb = color
        if size:
            r.font.size = Pt(size)
        r.font.name = FONT
        r._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)


def para(doc, text="", bold=False, color=None, size=10.5, align=None, space_after=6, indent=None):
    p = doc.add_paragraph()
    if align:
        p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    if indent:
        p.paragraph_format.left_indent = Cm(indent)
    if text:
        add_runs(p, text, bold=bold, color=color, size=size)
    return p


def bullet(doc, text, indent=0.6):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.left_indent = Cm(indent)
    p.paragraph_format.space_after = Pt(3)
    add_runs(p, text)
    return p


def heading(doc, text, level=1, color=GREEN):
    h = doc.add_heading(level=level)
    r = h.add_run(text)
    r.font.name = FONT
    r._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    r.font.color.rgb = color
    return h


# ------------------------------------------------------------------ 主流程
def build_docx(lesson: dict, docx_path: pathlib.Path, with_images=True):
    pngs = render_pngs(lesson, docx_path.parent / "docx-img") if with_images else {}

    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(10.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    for sec in doc.sections:
        sec.top_margin = sec.bottom_margin = Cm(2.2)
        sec.left_margin = sec.right_margin = Cm(2.4)

    deck = lesson.get("deck") or {}
    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t.add_run(deck.get("title", "精读讲义"))
    r.bold = True
    r.font.size = Pt(20)
    r.font.color.rgb = DARK
    r.font.name = FONT
    r._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    para(doc, "精读讲义 · 总览导图 + 逐单元讲解 + 自测答疑", color=MUTED,
         align=WD_ALIGN_PARAGRAPH.CENTER, size=11)
    if deck.get("sources"):
        para(doc, "来源：" + "、".join(deck["sources"]), color=MUTED,
             align=WD_ALIGN_PARAGRAPH.CENTER, size=9.5)

    it = lesson.get("intro") or {}
    if isinstance(it, dict) and it.get("topic"):
        heading(doc, "导读", 1)
        for label, key in (("学什么", "topic"), ("承接", "bridge")):
            if it.get(key):
                p = para(doc, space_after=4)
                add_runs(p, f"{label}：", bold=True, color=GREEN)
                add_runs(p, it[key])
        for label, key in (("先修", "prerequisites"), ("目标", "outcomes")):
            if it.get(key):
                para(doc, f"{label}：", bold=True, color=GREEN, space_after=2)
                for x in it[key]:
                    bullet(doc, str(x))

    ov = lesson.get("overview") or {}
    heading(doc, "总览", 1)
    if ov.get("big_picture"):
        para(doc, ov["big_picture"], space_after=8)
    if ov.get("mindmap") and "mindmap" in pngs:
        doc.add_picture(str(pngs["mindmap"]), width=Cm(15.5))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    for key, label in (("prerequisites", "先修知识（不熟就先补）"),
                       ("roadmap", "学习顺序")):
        if ov.get(key):
            heading(doc, label, 3)
            for i, x in enumerate(ov[key], 1):
                bullet(doc, f"{i}. {x}" if key == "roadmap" else x)
    for key, label, color in (("must_know", "必背重点", HOT),
                              ("basic_knowledge", "基础知识", GREEN),
                              ("extend", "延伸了解", MUTED)):
        if ov.get(key):
            heading(doc, label, 3)
            for x in ov[key]:
                bullet(doc, x)
    doc.add_page_break()

    for s in lesson.get("slides") or []:
        heading(doc, f"{s.get('index', '?')}. {s.get('page_title', '')}", 1)
        if s.get("source"):
            para(doc, s["source"], color=MUTED, size=9.5, space_after=4)
        pr = s.get("priority")
        if pr:
            p = para(doc, space_after=4)
            add_runs(p, f"优先级：{pr}", bold=True, color=HOT if pr == "核心必考" else GREEN)
        if s.get("core_sentence"):
            para(doc, s["core_sentence"], bold=True, space_after=8)
        if s.get("key_points"):
            heading(doc, "这一页必须会背", 3)
            for x in s["key_points"]:
                bullet(doc, x)
        if s.get("foundations"):
            heading(doc, "读它之前应先会", 3)
            for x in s["foundations"]:
                bullet(doc, x)

        if s.get("terms"):
            heading(doc, "先把词看懂", 3)
            table = doc.add_table(rows=1, cols=4)
            table.style = "Table Grid"
            for i, htxt in enumerate(["术语", "白话", "规范说法", "在这页干嘛"]):
                cell = table.rows[0].cells[i]
                cell.text = htxt
                for pp in cell.paragraphs:
                    for rr in pp.runs:
                        rr.bold = True
            for tm in s["terms"]:
                row = table.add_row().cells
                row[0].text = tm.get("term", "")
                row[1].text = tm.get("plain", "")
                row[2].text = tm.get("formal", "")
                row[3].text = tm.get("why", "")
            for row in table.rows:
                for c in row.cells:
                    for pp in c.paragraphs:
                        for rr in pp.runs:
                            rr.font.size = Pt(9.5)

        lay = s.get("layers") or {}
        for k, label in (("concept", "① 概念层"), ("relation", "② 关系层"), ("deep", "③ 深入层")):
            if lay.get(k):
                heading(doc, label, 3)
                para(doc, lay[k])

        key = f"slide{s.get('index')}"
        if key in pngs:
            doc.add_picture(str(pngs[key]), width=Cm(15.5))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            # SVG 内部已画了 caption，这里不再重复；只有缺 caption 时才用 title 补一行
            dg0 = s.get("diagram") or {}
            if dg0.get("title") and not dg0.get("caption"):
                doc.paragraphs[-1].paragraph_format.keep_with_next = True
                para(doc, dg0["title"], color=MUTED, size=9, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8)

        key2 = f"slide{s.get('index')}b"
        if key2 in pngs:
            doc.add_picture(str(pngs[key2]), width=Cm(14.0))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            dg1 = s.get("diagram_b") or {}
            if dg1.get("title") and not dg1.get("caption"):
                doc.paragraphs[-1].paragraph_format.keep_with_next = True
                para(doc, dg1["title"], color=MUTED, size=9, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8)

        if s.get("problems"):
            heading(doc, "例题与习题精解", 3)
            for pb in s["problems"]:
                head = para(doc, space_after=2)
                add_runs(head, f"【{pb.get('no', '练习')}】", bold=True, color=HOT)
                if pb.get("title"):
                    add_runs(head, pb["title"], bold=True)
                para(doc, pb.get("prompt", ""), size=10, space_after=3)
                for label, key in (("已知：", "given"), ("求：", "ask")):
                    items = pb.get(key) or []
                    if not items:
                        continue
                    para(doc, label, size=9.5, color=MUTED, space_after=1, indent=0.3)
                    for it in items:
                        para(doc, "· " + str(it), size=9.5, color=MUTED, space_after=0, indent=0.9)
                para(doc, "", size=4, space_after=2)
                for i, st in enumerate(pb.get("steps") or [], 1):
                    p = para(doc, space_after=1, indent=0.3)
                    add_runs(p, f"{i}. ", bold=True)
                    add_runs(p, st.get("expr", ""), bold=True)
                    para(doc, st.get("why", ""), size=9.5, color=MUTED, space_after=3, indent=0.7)
                pa = para(doc, space_after=2)
                add_runs(pa, "答：", bold=True, color=GREEN)
                add_runs(pa, pb.get("answer", ""), bold=True)
                if pb.get("check"):
                    para(doc, "验算：" + str(pb["check"]), size=9.5, color=MUTED, space_after=2)
                if pb.get("trap"):
                    para(doc, "易错：" + str(pb["trap"]), size=9.5, color=HOT, space_after=2)
                if pb.get("errata"):
                    para(doc, "与教材原解不一致处：" + str(pb["errata"]), size=9.5, color=HOT, space_after=2)
        if s.get("misconceptions"):
            heading(doc, "最容易踩的坑", 3)
            for x in s["misconceptions"]:
                bullet(doc, x)
        if s.get("exam"):
            heading(doc, "会怎么考", 3)
            for x in s["exam"]:
                bullet(doc, x)
        if s.get("quiz"):
            heading(doc, "合上书自测", 3)
            for i, q in enumerate(s["quiz"], 1):
                p = para(doc, space_after=2)
                add_runs(p, f"{i}. {q.get('q', '')}", bold=True)
                for j, opt in enumerate(q.get("options") or []):
                    para(doc, f"   {chr(65 + j)}. {opt}", indent=0.4, space_after=1)
                pa = para(doc, space_after=1)
                add_runs(pa, f"答案：{q.get('answer', '')}", bold=True, color=GREEN)
                para(doc, f"解析：{q.get('explain', '')}", color=MUTED, size=9.5, space_after=6)
        if s.get("summary"):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(6)
            add_runs(p, "带走三句话：", bold=True)
            add_runs(p, s["summary"])
        doc.add_page_break()

    if lesson.get("qa"):
        heading(doc, "答疑记录", 1)
        for i, qa in enumerate(lesson["qa"], 1):
            heading(doc, f"问 {i}：{qa.get('q', '')}", 3)
            para(doc, qa.get("answer", ""))
            if qa.get("analogy"):
                para(doc, "打个比方：" + qa["analogy"], color=MUTED)
            if qa.get("followup"):
                para(doc, "可以接着问：" + qa["followup"], color=MUTED)

    doc.save(docx_path)
    return len(pngs)


def main(argv=None):
    ap = argparse.ArgumentParser(description="lesson.json → 带配图 Word")
    ap.add_argument("lesson", help="lesson.json 路径")
    ap.add_argument("-o", "--out", help="输出 .docx 路径（默认同名）")
    ap.add_argument("--no-images", action="store_true", help="只出文字，不渲染配图")
    a = ap.parse_args(argv)

    src = pathlib.Path(a.lesson)
    lesson = json.loads(src.read_text(encoding="utf-8"))
    out = pathlib.Path(a.out) if a.out else src.with_suffix(".docx")
    n = build_docx(lesson, out, with_images=not a.no_images)
    print(f"OK：{len(lesson.get('slides') or [])} 单元，{n} 张配图 → {out.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
