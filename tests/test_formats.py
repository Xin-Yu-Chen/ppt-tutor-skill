"""多格式抽取测试：pptx / pdf / docx / xlsx / html / txt / png(OCR)。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runtime"))
sys.path.insert(0, str(ROOT / "scripts"))

import extract_any  # noqa: E402
import vision  # noqa: E402


class FormatTests(unittest.TestCase):
    def test_pptx_docx_xlsx_html_txt_in_one_call(self):
        from pptx import Presentation
        from docx import Document
        import openpyxl

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)

            prs = Presentation()
            s = prs.slides.add_slide(prs.slide_layouts[1])
            s.shapes.title.text = "第一页"
            s.placeholders[1].text = "要点一\n要点二"
            prs.save(str(tmp / "a.pptx"))

            doc = Document()
            doc.add_heading("第一章 导论", level=1)
            doc.add_paragraph("农业技术经济学研究技术应用的经济效果。")
            tb = doc.add_table(rows=2, cols=2)
            tb.cell(0, 0).text = "概念"
            tb.cell(0, 1).text = "解释"
            tb.cell(1, 0).text = "边际产量"
            tb.cell(1, 1).text = "多投入一单位的产出增量"
            doc.add_heading("第二章 扩散", level=1)
            doc.add_paragraph("杂交玉米的扩散呈 S 型曲线。")
            doc.save(str(tmp / "b.docx"))

            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "施磷试验"
            ws.append(["施磷量", "产量", "边际产量"])
            ws.append([0, 400, None])
            ws.append([5, 460, 12])
            wb.save(str(tmp / "c.xlsx"))

            (tmp / "d.html").write_text(
                "<html><head><title>网页讲义</title></head><body><h1>第一节</h1><p>需求与供给</p>"
                "<h2>第二节</h2><p>弹性概念</p></body></html>", encoding="utf-8")
            (tmp / "e.txt").write_text("# 标题一\n第一段内容\n# 标题二\n第二段内容\n", encoding="utf-8")

            data = extract_any.extract_any(
                [tmp / "a.pptx", tmp / "b.docx", tmp / "c.xlsx", tmp / "d.html", tmp / "e.txt"],
                tmp / "out", images=False)
            kinds = [f["kind"] for f in data["files"]]
            self.assertEqual(kinds, ["pptx", "docx", "xlsx", "html", "text"])
            self.assertEqual(data["meta"]["n_files"], 5)

            by_kind = {}
            for u in data["units"]:
                by_kind.setdefault(u["kind"], []).append(u)
            self.assertIn("要点一", by_kind["pptx"][0]["texts"])
            self.assertTrue(any("边际产量" in t for t in by_kind["docx"][0]["tables"]))
            self.assertGreaterEqual(len(by_kind["docx"]), 2)
            self.assertIn("施磷量 | 产量 | 边际产量", by_kind["xlsx"][0]["tables"][0])
            self.assertTrue(any("需求与供给" in t for t in by_kind["html"][0]["texts"]))
            self.assertIn("第一段内容", " ".join(by_kind["text"][0]["texts"]))

    def test_pdf_extract(self):
        try:
            from reportlab.pdfgen import canvas
        except Exception:
            self.skipTest("reportlab 未安装")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            pdf = tmp / "x.pdf"
            c = canvas.Canvas(str(pdf))
            c.drawString(72, 720, "Chapter 1 Agricultural Technology")
            c.drawString(72, 700, "Marginal product equals delta output over delta input.")
            c.showPage()
            c.drawString(72, 720, "Chapter 2 Diffusion")
            c.save()

            data = extract_any.extract_any([pdf], tmp / "out", images=False)
            self.assertEqual(data["meta"]["n_units"], 2)
            self.assertIn("Marginal product", " ".join(data["units"][0]["texts"]))

    def test_image_unit_and_ocr(self):
        try:
            from PIL import Image, ImageDraw, ImageFont
        except Exception:
            self.skipTest("PIL 未安装")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            img = Image.new("RGB", (900, 200), "white")
            d = ImageDraw.Draw(img)
            try:
                f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 40)
            except Exception:
                f = ImageFont.load_default()
            d.text((20, 40), "Marginal product MP = 12", fill="black", font=f)
            d.text((20, 110), "Total output = 460", fill="black", font=f)
            png = tmp / "shot.png"
            img.save(png)

            data = extract_any.extract_any([png], tmp / "out", images=True)
            u = data["units"][0]
            self.assertTrue(u["needs_vision"])
            self.assertEqual(u["kind"], "image")

            if not vision.available_ocr():
                self.skipTest("本地没有 OCR 后端")
            got = vision.read_image(png, backend="ocr")
            self.assertEqual(got["method"], "ocr:tesseract-cli")
            self.assertIn("Marginal", got["text"])


if __name__ == "__main__":
    unittest.main()