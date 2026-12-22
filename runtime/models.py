"""模型能力表：按 provider/model 推断是否支持视觉、JSON 模式、上下文长度。

没有网络请求，纯规则匹配；未知模型一律按保守能力处理并给出提示。
"""

from __future__ import annotations

# 具备视觉（能直接看图）的模型关键词
_VISION = (
    "gpt-4o", "gpt-4.1", "gpt-4-turbo", "gpt-4-vision", "gpt-5", "o3", "o4",
    "claude", "gemini", "doubao-vision", "doubao-1.5-vision", "doubao-seed",
    "glm-4v", "qwen-vl", "qwen2-vl", "qwen2.5-vl", "internvl", "kimi-vl",
    "minicpm-v", "llava", "-vl-", "_vl_", "-vl", "vision",
)
# 明确不具备视觉的常见对话模型（优先级高于上面的宽泛匹配）
_NO_VISION = (
    "deepseek-chat", "deepseek-reasoner", "deepseek-v3", "deepseek-r1",
    "gpt-3.5", "doubao-1-5-pro", "doubao-1.5-pro", "doubao-pro", "doubao-lite",
)
# 不支持 response_format=json_object 的模型
_NO_JSON = ("reasoner", "deepseek-r1", "o1-", "o1-preview", "o1-mini")

_CONTEXT = (
    ("gpt-4o", 128000), ("gpt-4.1", 1000000), ("gpt-4-turbo", 128000), ("gpt-4o-mini", 128000),
    ("gpt-5", 200000), ("claude", 200000), ("gemini", 1000000),
    ("deepseek", 64000), ("doubao-seed", 256000), ("doubao-1-5-pro", 32000),
    ("doubao-vision", 32000), ("glm-4v", 128000), ("qwen", 32000),
)


def profile(provider: str, model: str) -> dict:
    """返回 {provider, model, vision, json_mode, context, known, note}。"""
    m = (model or "").lower()
    known = True

    if any(k in m for k in _NO_VISION):
        vision = False
    elif any(k in m for k in _VISION):
        vision = True
    else:
        vision = False
        known = False

    if any(k in m for k in _NO_JSON):
        json_mode = "off"
    elif provider in ("openai", "deepseek"):
        json_mode = "on"
    else:
        json_mode = "auto"

    ctx = 32000
    for key, val in _CONTEXT:
        if key in m:
            ctx = val
            break

    notes = []
    if not vision:
        notes.append("纯文本模型：PPT/PDF 里的图片、截图、公式图读不到，需要视觉模型或本地 OCR 补全（见 adapters/vision-ocr.md）")
    if not known:
        notes.append("未收录的模型，按保守能力处理；如它其实支持视觉，请显式传 --vision-model 指定一个视觉模型")
    if json_mode == "off":
        notes.append("该模型不支持 response_format=json_object，将使用普通模式 + 容错解析")
    if ctx < 64000:
        notes.append(f"上下文约 {ctx // 1000}k tokens：长课件请用 --slides 分批")

    return {"provider": provider, "model": model, "vision": vision, "json_mode": json_mode,
            "context": ctx, "known": known, "notes": notes}


def doctor(provider: str, model: str, need_vision: bool = False) -> str:
    p = profile(provider, model)
    lines = [
        f"provider        : {p['provider']}",
        f"model           : {p['model']}",
        f"vision（看图）   : {'是' if p['vision'] else '否'}",
        f"json_mode       : {p['json_mode']}",
        f"context（约）    : {p['context']} tokens",
        f"模型库收录       : {'是' if p['known'] else '否（保守推断）'}",
    ]
    if need_vision and not p["vision"]:
        lines.append("提示：本次输入含图片/扫描页，该模型看不了图。建议之一：")
        lines.append("  1) 加 --vision-model <支持视觉的模型>（如 gpt-4o-mini / doubao-vision-pro / qwen-vl-max）")
        lines.append("  2) 加 --vision-backend ocr 用本地 OCR（tesseract / rapidocr-onnxruntime）")
    for n in p["notes"]:
        lines.append("note: " + n)
    return "\n".join(lines)