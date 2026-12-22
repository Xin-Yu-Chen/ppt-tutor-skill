#!/usr/bin/env python3
"""把 .pptx 抽成结构化 slides.json + 人类可读 slides.md，并导出图片。

用法:
    python scripts/extract_pptx.py deck.pptx -o out/deck [--no-images]

输出（写到 out 目录）:
    slides.json   [{index, title, texts, tables, notes, images, char_count}, ...]
    slides.md     每页文本，方便直接贴给不支持附件的大模型
    assets/       幻灯片里的图片（可选）
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

try:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
except ImportError:  # pragma: no cover
    print("需要安装 python-pptx： pip install python-pptx", file=sys.stderr)
    raise SystemExit(2)


def _iter_shapes(shapes):
    """递归展开组合形状，按文档顺序产出叶子形状。"""
    for sh in shapes:
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _iter_shapes(sh.shapes)
        else:
            yield sh


def _shape_texts(sh) -> list[str]:
    out: list[str] = []
    if getattr(sh, "has_text_frame", False):
        for p in sh.text_frame.paragraphs:
            t = "".join(r.text for r in p.runs).strip() or (p.text or "").strip()
            if t:
                out.append(t)
    return out


def _shape_table(sh) -> list[str] | None:
    if not getattr(sh, "has_table", False):
        return None
    rows = []
    for r in sh.table.rows:
        cells = [" ".join(c.text.split()) for c in r.cells]
        rows.append(" | ".join(cells))
    return rows


def extract(pptx_path: str | Path, out_dir: str | Path, images: bool = True) -> list[dict]:
    pptx_path = Path(pptx_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    assets = out_dir / "assets"
    if images:
        assets.mkdir(exist_ok=True)

    prs = Presentation(str(pptx_path))
    slides: list[dict] = []

    for idx, slide in enumerate(prs.slides, 1):
        texts: list[str] = []
        tables: list[str] = []
        imgs: list[str] = []
        title = ""

        for sh in _iter_shapes(slide.shapes):
            ts = _shape_texts(sh)
            if ts:
                texts.extend(ts)
                if not title:
                    title = ts[0][:40]
            tb = _shape_table(sh)
            if tb:
                tables.extend(tb)
            if images and sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                try:
                    blob = sh.image.blob
                    ext = (sh.image.ext or "png").lower()
                    digest = hashlib.md5(blob).hexdigest()[:10]
                    fn = f"s{idx:02d}_{digest}.{ext}"
                    (assets / fn).write_bytes(blob)
                    imgs.append(f"assets/{fn}")
                except Exception:  # 某些图片是链接外链，跳过
                    pass

        notes = ""
        try:
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
                notes = slide.notes_slide.notes_text_frame.text.strip()
        except Exception:
            notes = ""

        char_count = sum(len(t) for t in texts) + sum(len(t) for t in tables)
        slides.append({
            "index": idx,
            "title": title or f"第 {idx} 页",
            "texts": texts,
            "tables": tables,
            "notes": notes,
            "images": imgs,
            "char_count": char_count,
        })

    (out_dir / "slides.json").write_text(json.dumps(slides, ensure_ascii=False, indent=2), encoding="utf-8")

    md = [f"# {pptx_path.stem}"]
    for s in slides:
        md.append(f"\n## 第 {s['index']} 页 · {s['title']}")
        if s["texts"]:
            md.append("\n".join(f"- {t}" for t in s["texts"]))
        if s["tables"]:
            md.append("\n**表格**\n\n" + "\n".join(f"- {t}" for t in s["tables"]))
        if s["notes"]:
            md.append(f"\n**备注**：{s['notes']}")
    (out_dir / "slides.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return slides


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="抽取 pptx 文本/表格/图片")
    ap.add_argument("pptx")
    ap.add_argument("-o", "--out", default="")
    ap.add_argument("--no-images", action="store_true")
    a = ap.parse_args(argv)
    out = a.out or str(Path(a.pptx).with_suffix("")) + "_extract"
    slides = extract(a.pptx, out, images=not a.no_images)
    total = sum(s["char_count"] for s in slides)
    print(f"抽到 {len(slides)} 页，正文约 {total} 字 → {out}/slides.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())