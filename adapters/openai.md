# 接入 OpenAI（GPT / ChatGPT / Custom GPT）

两种用法，任选其一。

## 方式 A：全自动 CLI（推荐批量处理整份 PPT）

```bash
pip install -r requirements.txt
export OPENAI_API_KEY=sk-...                 # 不要把 key 写进仓库
python runtime/tutor.py build 期末课件.pptx --provider openai -o out/课件名
# 可选：--model gpt-4o   /   --slides 3-8   /   --no-overview
open out/课件名/index.html
```

默认模型是 `gpt-4o-mini`（便宜、JSON 稳定）；要更扎实的讲解可用 `--model gpt-4o`。

`runtime/providers.py` 调用的是 `POST {base_url}/chat/completions`，默认带 `response_format={"type":"json_object"}`；若你的网关不支持会自动退回普通模式（`json_mode="auto"`）。

## 方式 B：对话式（Custom GPT / ChatGPT 项目 / 助手）

1. 新建 Custom GPT，把 `prompts/system.md` 全文贴进 **Instructions**（约 2.4k 汉字，上限内）。
2. 把 `prompts/diagram.md`、`SKILL.md` 上传到 **Knowledge**。
3. 用户上传 `.pptx` 或直接粘贴某一页文字，说：
   > 按系统提示词，逐页讲解这份 PPT。每页先给 slide JSON（不超 2000 字），再给 Markdown 版讲解；图用规定的 diagram spec。

如果 Instructions 太长被截断，只保留 `prompts/system.md`，图型规则用一句话概括：
> diagram 只用 flow/cycle/compare/tree/curve/matrix 六种，标签≤12字，一页一张图。

## 方式 C：Responses / Assistants API（自己写集成）

- System = `prompts/system.md` + `prompts/diagram.md`
- 每页一条 user 消息（见 `runtime/tutor.py` 的 `_ask_slide` 构造方式）
- 返回后过一遍 `runtime/schema.validate_slide`，不通过就把错误列表回给模型重试一次
- 全部页完成后用 `runtime/render.py` 出 HTML，或用 `runtime/diagrams.py` 把 `diagram` 转成 SVG 嵌进你自己的前端

## 注意

- 模型看不到 PPT 截图里的字，只能看到抽取出来的文字；缺图信息时提示词要求它显式说明「原页信息不足」，不要脑补。
- `gpt-4o-mini` 偶尔会漏字段，`tutor.py` 会自动重试一次并把失败页存到 `out/failed/`。
- 文件上传接口（Files API）不一定直接支持 `.pptx` 解析，稳妥做法是先本地跑 `scripts/extract_pptx.py` 再喂 `slides.md`。

## 读图与追问（v0.2）

`gpt-4o-mini` / `gpt-4o` / `gpt-4.1` 自带视觉，截图和扫描页可以直接读（`vision.backend=auto` 会选 `model`）：

```bash
python runtime/tutor.py doctor --provider openai --model gpt-4o-mini --need-vision
python runtime/tutor.py build 这一页.png --provider openai -o out/单页      # 自动用视觉模型转写图中文字
python runtime/tutor.py revise out/单页/lesson.json --slide 1 --feedback "图看不懂" --provider openai
python runtime/tutor.py ask    out/单页/lesson.json --q "…" --provider openai
```

不想花视觉模型的 token 时加 `--vision-backend ocr` 改走本地 OCR。
