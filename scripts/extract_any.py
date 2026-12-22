#!/usr/bin/env python3
"""统一抽取入口：把任意常见格式的课件抽成统一的「讲解单元」列表。

支持：.pptx .pdf .docx .xlsx .html/.htm .txt/.md .png/.jpg/.jpeg/.webp/.bmp
输出：out/units.json（统一结构）、out/slides.md（人类可读）、out/assets/（图片）

用法:
    python scripts/extract_any.py 课件.pptx 讲义.pdf 截图.png -o out/课件名
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

TEXT_EXT = {".txt", ".md", ".markdown", ".csv", ".log"}
HTML_EXT = {".html", ".htm", ".xhtml"}
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
KIND = {".pptx": "pptx", ".pdf": "pdf", ".docx": "docx", ".xlsx": "xlsx",
        ".html": "html", ".htm": "html"}


# ---------------------------------------------------------------- 小工具

def _read_text(path: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "latin-1"):
        try:
            return path.read_text(encoding=enc)
        except Exception:
            continue
    return ""


def _clean(s: str) -> str:
    return re.sub(r"[ \t\u3000]+", " ", (s or "").replace("\u00a0", " ")).strip()


def _unit(source: str, title: str, texts=None, tables=None, notes: str = "",
          images=None, needs_vision: bool = False) -> dict:
    texts = [t for t in (_clean(x) for x in (texts or [])) if t]
    tables = [_clean(t) for t in (tables or []) if _clean(t)]
    chars = sum(len(t) for t in texts) + sum(len(t) for t in tables)
    return {"source": source, "title": title or (texts[0][:36] if texts else source),
            "texts": texts, "tables": tables, "notes": _clean(notes),
            "images": images or [], "char_count": chars, "needs_vision": needs_vision}


# ---------------------------------------------------------------- 各格式

def _from_pptx(path: Path, out_dir: Path, images: bool) -> list[dict]:
    import extract_pptx
    sub = out_dir / "pptx" / path.stem
    slides = extract_pptx.extract(path, sub, images=images)
    units = []
    for s in slides:
        units.append(_unit(f"{path.name} 第{s['index']}页", s["title"], s["texts"], s["tables"],
                           s.get("notes", ""), [str(sub / im) for im in s.get("images", [])]))
    return units


def _from_pdf(path: Path, out_dir: Path, images: bool) -> list[dict]:
    pages: list[tuple[int, str, list[list[str]]]] = []
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        for i, pg in enumerate(reader.pages, 1):
            try:
                txt = pg.extract_text() or ""
            except Exception:
                txt = ""
            pages.append((i, txt, []))
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"读取 PDF 失败：{e}（pip install pypdf）")

    # 有 pdfplumber 就顺带抽表格
    try:
        import pdfplumber
        with pdfplumber.open(str(path)) as pdf:
            for i, pg in enumerate(pdf.pages[: len(pages)]):
                try:
                    for tb in (pg.extract_tables() or []):
                        rows = [" | ".join(_clean(c or "") for c in r) for r in tb if any(r)]
                        if rows:
                            pages[i][2].append("\n".join(rows))
                except Exception:
                    pass
    except Exception:
        pass

    units: list[dict] = []
    scanned: list[int] = []
    for i, txt, tables in pages:
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        title = lines[0][:40] if lines else f"第 {i} 页"
        u = _unit(f"{path.name} 第{i}页", title, lines, tables)
        if u["char_count"] < 40:  # 扫描件 / 图片页
            u["needs_vision"] = True
            scanned.append(i)
        units.append(u)

    if images and scanned:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "runtime"))
            import vision
            rendered = vision.render_pdf_pages(path, scanned, out_dir / "assets" / f"{path.stem}_pages")
            for u, pno in zip([u for u in units if u["needs_vision"]], scanned):
                if pno in rendered:
                    u["images"] = [rendered[pno]]
        except Exception:
            pass
    return units


def _from_docx(path: Path, out_dir: Path, images: bool) -> list[dict]:
    units: list[dict] = []
    try:
        from docx import Document
        from docx.table import Table
        from docx.text.paragraph import Paragraph

        doc = Document(str(path))
        cur = {"title": "", "texts": [], "tables": []}

        def flush():
            nonlocal cur
            if cur["texts"] or cur["tables"]:
                units.append(_unit(f"{path.name} §{len(units) + 1}", cur["title"] or "",
                                   cur["texts"], cur["tables"]))
            cur = {"title": "", "texts": [], "tables": []}

        for child in doc.element.body.iterchildren():
            tag = child.tag.split("}")[-1]
            if tag == "p":
                p = Paragraph(child, doc)
                t = _clean(p.text)
                if not t:
                    continue
                style = (p.style.name if p.style is not None else "") or ""
                is_head = style.lower().startswith("heading") or style.startswith("标题")
                if is_head and (len(cur["texts"]) + len(cur["tables"])) >= 2:
                    flush()
                if is_head and not cur["title"]:
                    cur["title"] = t[:40]
                cur["texts"].append(t)
            elif tag == "tbl":
                tb = Table(child, doc)
                rows = [" | ".join(_clean(c.text) for c in r.cells) for r in tb.rows]
                cur["tables"].append("\n".join(rows))
            if sum(len(x) for x in cur["texts"]) > 1800:
                flush()
        flush()
    except Exception:
        # 兜底：docx 本质是 zip + XML
        import zipfile
        import xml.etree.ElementTree as ET
        with zipfile.ZipFile(path) as z:
            root = ET.fromstring(z.read("word/document.xml"))
        ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        texts = []
        for p in root.iter(ns + "p"):
            t = "".join(n.text or "" for n in p.iter(ns + "t"))
            if t.strip():
                texts.append(_clean(t))
        chunks = [texts[i:i + 40] for i in range(0, max(len(texts), 1), 40)]
        for i, ch in enumerate(chunks):
            units.append(_unit(f"{path.name} §{i + 1}", ch[0][:36] if ch else "", ch))
    if not units:
        units.append(_unit(path.name, path.stem, [_read_text(path)[:500] or "（空文档）"]))
    return units


def _from_xlsx(path: Path, out_dir: Path, images: bool) -> list[dict]:
    units: list[dict] = []
    try:
        import openpyxl
        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"读取 xlsx 失败：{e}（pip install openpyxl）")
    for ws in wb.worksheets:
        rows = []
        for r_i, row in enumerate(ws.iter_rows(values_only=True)):
            if r_i > 200:
                rows.append("…（其余行已省略）")
                break
            vals = ["" if c is None else str(c).strip() for c in row]
            if any(vals):
                rows.append(" | ".join(vals).strip(" |"))
        if not rows:
            continue
        units.append(_unit(f"{path.name} 工作表「{ws.title}」", ws.title, [], rows))
    try:
        wb.close()
    except Exception:
        pass
    return units or [_unit(path.name, path.stem, ["（空工作簿）"])]


def _from_html(path: Path, out_dir: Path, images: bool) -> list[dict]:
    raw = _read_text(path)
    units: list[dict] = []
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(raw, "html.parser")
        for bad in soup(["script", "style", "noscript"]):
            bad.decompose()
        heads = soup.find_all(["h1", "h2"])
        if len(heads) >= 2:
            cur_title, cur = path.stem, []
            for el in soup.find_all(["h1", "h2", "h3", "p", "li", "td", "th", "pre"]):
                if el.name in ("h1", "h2"):
                    if cur:
                        units.append(_unit(f"{path.name} §{len(units) + 1}", cur_title, cur))
                    cur_title, cur = _clean(el.get_text(" "))[:40], []
                else:
                    t = _clean(el.get_text(" "))
                    if t:
                        cur.append(t)
            if cur:
                units.append(_unit(f"{path.name} §{len(units) + 1}", cur_title, cur))
        if not units:
            lines = [_clean(x) for x in soup.get_text("\n").splitlines() if _clean(x)]
            units.append(_unit(path.name, (soup.title.string or path.stem).strip(), lines))
    except Exception:
        text = re.sub(r"<[^>]+>", "\n", raw)
        lines = [_clean(x) for x in text.splitlines() if _clean(x)]
        units.append(_unit(path.name, path.stem, lines))
    return units


def _from_text(path: Path, out_dir: Path, images: bool) -> list[dict]:
    raw = _read_text(path)
    lines = [ln.rstrip() for ln in raw.splitlines()]
    has_heads = sum(1 for ln in lines if re.match(r"^#{1,3}\s+\S", ln)) >= 2
    units: list[dict] = []
    cur_title, cur = "", []
    if has_heads:
        for ln in lines:
            m = re.match(r"^#{1,3}\s+(.+)$", ln)
            if m:
                if cur:
                    units.append(_unit(f"{path.name} §{len(units) + 1}", cur_title, cur))
                cur_title, cur = _clean(m.group(1))[:40], []
            elif ln.strip():
                cur.append(_clean(ln))
        if cur:
            units.append(_unit(f"{path.name} §{len(units) + 1}", cur_title, cur))
    if not units:  # 无标题：按段落切块
        paras = [p.strip() for p in re.split(r"\n\s*\n", raw) if p.strip()]
        buf = []
        for p in paras:
            buf.append(p)
            if sum(len(x) for x in buf) >= 2200:
                units.append(_unit(f"{path.name} §{len(units) + 1}", path.stem, buf))
                buf = []
        if buf:
            units.append(_unit(f"{path.name} §{len(units) + 1}", path.stem, buf))
    return units or [_unit(path.name, path.stem, ["（空文本）"])]


def _from_image(path: Path, out_dir: Path, images: bool) -> list[dict]:
    assets = out_dir / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    dst = assets / path.name
    if path.resolve() != dst.resolve():
        shutil.copy2(path, dst)
    return [_unit(f"{path.name}", path.stem, [], images=[str(dst)], needs_vision=True)]


# ---------------------------------------------------------------- 入口

def kind_of(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in IMG_EXT:
        return "image"
    if ext in TEXT_EXT:
        return "text"
    if ext in HTML_EXT:
        return "html"
    return KIND.get(ext, "unknown")


def extract_any(paths, out_dir: str | Path, images: bool = True) -> dict:
    paths = [Path(p) for p in (paths if isinstance(paths, (list, tuple)) else [paths])]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    units: list[dict] = []
    files_meta: list[dict] = []
    for p in paths:
        if not p.exists():
            raise FileNotFoundError(p)
        k = kind_of(p)
        if k == "pptx":
            us = _from_pptx(p, out_dir, images)
        elif k == "pdf":
            us = _from_pdf(p, out_dir, images)
        elif k == "docx":
            us = _from_docx(p, out_dir, images)
        elif k == "xlsx":
            us = _from_xlsx(p, out_dir, images)
        elif k == "html":
            us = _from_html(p, out_dir, images)
        elif k == "text":
            us = _from_text(p, out_dir, images)
        elif k == "image":
            us = _from_image(p, out_dir, images)
        else:
            raise RuntimeError(f"不支持的格式：{p.suffix}（支持 pptx/pdf/docx/xlsx/html/txt/md/png/jpg）")
        for u in us:
            u["file"] = p.name
            u["kind"] = k
        files_meta.append({"name": p.name, "kind": k, "units": len(us)})
        units.extend(us)

    for i, u in enumerate(units, 1):
        u["index"] = i

    payload = {
        "files": files_meta,
        "units": units,
        "meta": {"n_files": len(files_meta), "n_units": len(units),
                 "total_chars": sum(u["char_count"] for u in units),
                 "needs_vision": sum(1 for u in units if u["needs_vision"])},
    }
    (out_dir / "units.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    md = []
    for u in units:
        md.append(f"\n## [{u['index']}] {u['source']} · {u['title']}")
        if u["texts"]:
            md.append("\n".join(f"- {t}" for t in u["texts"]))
        if u["tables"]:
            md.append("\n**表格**\n\n" + "\n".join(f"- {t.replace(chr(10), ' / ')}" for t in u["tables"]))
    (out_dir / "slides.md").write_text("# 抽取结果\n" + "\n".join(md) + "\n", encoding="utf-8")
    return payload


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="统一抽取 pptx/pdf/docx/xlsx/html/txt/图片 → units.json")
    ap.add_argument("files", nargs="+")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--no-images", action="store_true")
    a = ap.parse_args(argv)
    data = extract_any(a.files, a.out, images=not a.no_images)
    m = data["meta"]
    print(f"{m['n_files']} 个文件 → {m['n_units']} 个单元，约 {m['total_chars']} 字，"
          f"需识图 {m['needs_vision']} 个 → {a.out}/units.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())