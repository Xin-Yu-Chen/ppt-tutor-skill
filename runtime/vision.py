"""识图补全：纯文本模型读不了图时，用「视觉模型」或「本地 OCR」把图变成文字。

三条路（按优先级）：
1. vision model  —— 任意 OpenAI 兼容的多模态模型（gpt-4o-mini / doubao-vision / qwen-vl …）
2. local OCR     —— rapidocr_onnxruntime → pytesseract → tesseract CLI（任一可用即可）
3. 都不可用       —— 明确告诉用户怎么补，不假装读到了图

GitHub 上常用的补充方案见 adapters/vision-ocr.md（PaddleOCR / RapidOCR / MinerU / markitdown / tesseract）。
"""

from __future__ import annotations

import base64
import shutil
import subprocess
import tempfile
from pathlib import Path

import providers

OCR_INSTRUCTION = (
    "你会收到一张课件截图或文档图片。请尽最大可能如实转写图中的全部文字（包括标题、正文、公式、坐标轴、图例、表格），"
    "保留原有的层级与顺序；表格用 | 分隔列。公式用纯文本写（例如 MP = ΔY / ΔX）。"
    "不要解释，不要补充图中没有的内容；看不清的地方写 [不清]。"
)


# ---------------------------------------------------------------- 本地 OCR

def available_ocr() -> list[str]:
    backends = []
    try:
        import rapidocr_onnxruntime  # noqa: F401
        backends.append("rapidocr")
    except Exception:
        pass
    try:
        import pytesseract  # noqa: F401
        backends.append("pytesseract")
    except Exception:
        pass
    if shutil.which("tesseract"):
        backends.append("tesseract-cli")
    return backends


def ocr_image(path: str | Path) -> tuple[str, str]:
    """返回 (文字, 使用的后端)。没有可用后端时抛出 RuntimeError。"""
    path = str(path)
    errs = []

    try:
        from rapidocr_onnxruntime import RapidOCR
        engine = RapidOCR()
        result, _ = engine(path)
        text = "\n".join(r[1] for r in (result or []))
        if text.strip():
            return text.strip(), "rapidocr"
    except Exception as e:  # noqa: BLE001
        errs.append(f"rapidocr: {e}")

    try:
        import pytesseract
        from PIL import Image
        text = pytesseract.image_to_string(Image.open(path), lang="chi_sim+eng")
        if text.strip():
            return text.strip(), "pytesseract"
    except Exception as e:  # noqa: BLE001
        errs.append(f"pytesseract: {e}")

    if shutil.which("tesseract"):
        try:
            out = subprocess.run(["tesseract", path, "stdout", "-l", "chi_sim+eng"],
                                 capture_output=True, text=True, timeout=120)
            if out.stdout.strip():
                return out.stdout.strip(), "tesseract-cli"
            errs.append(f"tesseract-cli: {(out.stderr or '').strip()[:200]}")
        except Exception as e:  # noqa: BLE001
            errs.append(f"tesseract-cli: {e}")

    raise RuntimeError("本地 OCR 不可用：" + "；".join(errs)[:400])


# ---------------------------------------------------------------- 视觉模型

def _data_uri(path: str | Path) -> str:
    path = Path(path)
    ext = path.suffix.lower().lstrip(".") or "png"
    mime = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp", "bmp": "bmp",
            "gif": "gif", "tif": "tiff", "tiff": "tiff"}.get(ext, "png")
    raw = path.read_bytes()
    # 太大的图先缩到 1600px 以内再编码，省 token 也避免接口拒收
    try:
        from PIL import Image
        import io
        im = Image.open(path)
        if max(im.size) > 1600:
            im.thumbnail((1600, 1600))
            buf = io.BytesIO()
            im.convert("RGB").save(buf, format="JPEG", quality=85)
            raw, mime = buf.getvalue(), "jpeg"
    except Exception:
        pass
    return f"data:image/{mime};base64,{base64.b64encode(raw).decode('ascii')}"


def vision_describe(path: str | Path, provider: str, model: str, *,
                    api_key: str | None = None, base_url: str | None = None,
                    instruction: str = OCR_INSTRUCTION) -> str:
    """把一张图交给视觉模型，返回转写/描述文本。"""
    content = [
        {"type": "text", "text": instruction},
        {"type": "image_url", "image_url": {"url": _data_uri(path)}},
    ]
    msg = [{"role": "system", "content": "你是严谨的课件 OCR 助手。"},
           {"role": "user", "content": content}]
    return providers.chat(provider, msg, model=model, api_key=api_key, base_url=base_url,
                          temperature=0.1, max_tokens=2048, json_mode="off").strip()


# ---------------------------------------------------------------- 统一入口

def read_image(path: str | Path, *, backend: str = "auto",
               vision_provider: str | None = None, vision_model: str | None = None,
               api_key: str | None = None, base_url: str | None = None) -> dict:
    """按 backend 策略读图。返回 {"text", "method", "warnings"}，不抛异常。"""
    warnings: list[str] = []
    order = {"auto": ["model", "ocr"], "model": ["model"], "ocr": ["ocr"], "none": []}.get(backend, ["ocr"])

    for way in order:
        if way == "model" and vision_provider and vision_model:
            try:
                text = vision_describe(path, vision_provider, vision_model,
                                       api_key=api_key, base_url=base_url)
                if text:
                    return {"text": text, "method": f"vision:{vision_provider}/{vision_model}", "warnings": warnings}
            except Exception as e:  # noqa: BLE001
                warnings.append(f"视觉模型失败：{str(e)[:160]}")
        elif way == "ocr":
            try:
                text, used = ocr_image(path)
                return {"text": text, "method": f"ocr:{used}", "warnings": warnings}
            except Exception as e:  # noqa: BLE001
                warnings.append(str(e)[:160])
    warnings.append("没有可用的识图通道：请加 --vision-model <视觉模型>，或安装 rapidocr-onnxruntime / tesseract")
    return {"text": "", "method": "none", "warnings": warnings}


def render_pdf_pages(pdf_path: str | Path, pages: list[int], out_dir: str | Path, dpi: int = 110) -> dict[int, str]:
    """用 poppler 的 pdftoppm 把指定页渲染成 PNG；返回 {页码: 路径}。没有 pdftoppm 时返回空 dict。"""
    if not shutil.which("pdftoppm"):
        return {}
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    got: dict[int, str] = {}
    for n in pages:
        prefix = out_dir / f"pdfpage_{n:04d}"
        subprocess.run(["pdftoppm", "-f", str(n), "-l", str(n), "-r", str(dpi), "-png",
                        "-singlefile", str(pdf_path), str(prefix)], capture_output=True)
        f = Path(str(prefix) + ".png")
        if f.exists():
            got[n] = str(f)
    return got


def _selftest_note() -> str:
    return f"本地 OCR 后端：{', '.join(available_ocr()) or '无'}"


if __name__ == "__main__":
    print(_selftest_note())