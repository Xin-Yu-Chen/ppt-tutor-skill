# 识图补全：纯文本模型读不了图怎么办

很多模型（DeepSeek-Chat、doubao-1.5-pro 等）是纯文本的：PPT 里的截图、PDF 里的曲线图、拍照的笔记，它都"看不见"。
本项目给三条补全路线，`build` 时会自动按模型能力（`runtime/models.py`）选择：

```
python runtime/tutor.py doctor --provider deepseek --model deepseek-chat --need-vision
python runtime/tutor.py build 截图.png 讲义.pdf --provider deepseek --vision-backend auto -o out/x
```

| 路线 | 触发方式 | 说明 |
| --- | --- | --- |
| ① 视觉模型 | `--vision-model gpt-4o-mini`（可和主模型不同家）| 把图 base64 发给多模态模型转写成文字，再喂给主模型 |
| ② 本地 OCR | `--vision-backend ocr`，或 auto 下主模型无视觉时自动走 | rapidocr → pytesseract → tesseract CLI，按可用性降级 |
| ③ 明确失败 | `--vision-backend none` | 不假装读到了图，在报告里列出"第 N 单元缺图" |

PDF 扫描页（某页抽不到 40 字）会被自动标记 `needs_vision`，用 `pdftoppm` 渲染成 PNG 后走上面三条路。

---

## GitHub 上可用的现成方案（按场景选）

| 项目 | 它做什么 | 什么时候选它 | 接入方式 |
| --- | --- | --- | --- |
| [PaddlePaddle/PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) | 轻量 OCR 工具箱，支持 100+ 语言，能把 PDF/图片转成结构化数据（Apache-2.0） | 中文扫描件多、想要高精度版面还原 | `pip install paddleocr`，自己包一层接进 `vision.py` 的 `ocr_image` |
| [RapidAI/RapidOCR](https://github.com/RapidAI/RapidOCR) | 基于 ONNX Runtime / OpenVINO 等推理后端的 OCR 工具集，装完即用、无需 GPU | **本地轻量首选**（本项目已内置它的调用分支） | `pip install rapidocr-onnxruntime`，装完 `available_ocr()` 自动识别为 `rapidocr` |
| [opendatalab/MinerU](https://github.com/opendatalab/MinerU) | 把复杂 PDF、Office 文档转成 LLM 可读的 markdown/JSON（版面、公式、表格） | 整本教材 / 双栏论文 / 带公式的 PDF | 先用 MinerU 转成 `.md`，再交给 `extract_any.py` 走 `text` 通道 |
| [microsoft/markitdown](https://github.com/microsoft/markitdown) | 微软官方：把 pptx/pdf/docx/xlsx 等转成 markdown | 想要一个统一转换器省事 | `pip install markitdown`，转出的 md 走 `text` 通道；本项目环境已预装 |
| [tesseract-ocr/tesseract](https://github.com/tesseract-ocr/tesseract) | 最老牌的本地 OCR 引擎（命令行） | 系统里已有 `tesseract`（`chi_sim` 语言包） | 本项目直接调用 `tesseract path stdout -l chi_sim+eng` |
| 云端视觉模型（gpt-4o-mini / doubao-vision / qwen-vl 等） | 不只转文字，还能描述架构图、判断图的类型 | 图里有流程图/示意图，需要"看懂"而不只是"认字" | `--vision-model`；必须是与主模型兼容的 OpenAI 风格端点 |

> 上述仓库的 star 数与描述会变，以 GitHub 页面为准；本项目不复制它们的代码，只做调用/衔接。

## 怎么自己接一个新的 OCR 后端

在 `runtime/vision.py` 里加一个分支即可，`ocr_image` 的约定是：输入图片路径，返回 `(文字, 后端名)`：

```python
# 伪代码
from paddleocr import PaddleOCR
def ocr_image(path):
    res = PaddleOCR(use_angle_cls=True, lang="ch").ocr(path)
    lines = [item[1][0] for item in (res[0] or [])]
    return "\n".join(lines), "paddleocr"
```

然后把后端名加进 `available_ocr()` 的探测里，`doctor` 会显示它。

## 注意

- OCR 会把公式识别错（如 `Δ`、上下标），提示词会带上「图片已由 OCR 转成文字，可能有误差」，关键公式请对照原图复核。
- 视觉模型和 OCR 都是"尽力而为"：识别为空时本工具会告警并在输出里留下缺口，而不是编内容。
- 大批量扫描 PDF 建议先用 MinerU/markitdown 批量转 markdown，成本远低于逐页调视觉模型。