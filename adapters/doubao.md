# 接入豆包 / 火山方舟（Ark）

三条路：豆包对话页贴提示词、火山方舟 API 跑 CLI、扣子/智能体工作流。

## 方式 A：豆包 App / 网页对话

1. 新建一个对话（或「智能体」），把 `prompts/system.md` 全文作为开场消息发过去，说「这是你的工作说明，回复『收到』」。
2. 把 PPT 抽取后的文字（`out/slides.md` 里的一页）或截图里能看清的文字贴进去，追加一句：
   > 只输出这一页的 JSON，index 必须等于 3。
3. 豆包若输出 Markdown 表格版，也可以直接用——`SKILL.md` 第 6 节给了降级版式。
4. 图：把 JSON 里的 `diagram` 字段贴到本地跑 `runtime/diagrams.py` 渲染成 SVG（见下）。

## 方式 B：火山方舟 API + CLI（推荐批量）

1. 在火山方舟控制台创建 API Key，并确认你要用的模型已开通（记下 **Model ID** 或推理接入点 **ep-xxxx**）。
2. 运行：

```bash
pip install -r requirements.txt
export ARK_API_KEY=你的key
python runtime/tutor.py build 期末课件.pptx --provider doubao \
  --model doubao-1-5-pro-32k-250115 -o out/课件名
# 或用自己的接入点：
python runtime/tutor.py build 期末课件.pptx --provider doubao --model ep-2026xxxx-xxxxx -o out/课件名
```

- 接口地址内置为 `https://ark.cn-beijing.volces.com/api/v3`（OpenAI 兼容）。
- 默认模型名 `doubao-1-5-pro-32k-250115` 只是起步值，**以你控制台里可用的模型 ID / 接入点为准**。
- 若报 `ModelNotOpen` / `InvalidEndpointOrModel`：换 `--model` 为控制台里已开通的模型或 `ep-` 接入点。
- 若报 `response_format` 相关 400：脚本会自动退回普通模式（`json_mode="auto"`）。

## 方式 C：扣子（Coze）/ 豆包智能体工作流

把流程拆成 3 个节点即可：

1. **开始节点**：输入 `slide_text`（字符串）、`index`（数字）
2. **LLM 节点**
   - 系统提示词：`prompts/system.md` 全文 + `prompts/diagram.md` 全文
   - 用户提示词：`第 {{index}} 页，原页文字：{{slide_text}}。只输出 slide JSON。`
   - 输出格式选 JSON / 纯文本，温度 0.3
3. **代码节点（Python）**：拿 LLM 输出的 JSON 字符串，用 `runtime/diagrams.py` 的 `render(spec)` 生成 SVG 文本；或把整份 lesson JSON 交给 `runtime/render.py` 的 `render_lesson_html()` 输出完整 HTML 文件

> 扣子代码节点环境若无 `json`/`html` 之外的库没关系——`diagrams.py` 与 `render.py` **只依赖标准库**，把这两个文件的内容直接贴进代码节点即可（或打包成插件上传）。

## 抽取端小提示

豆包对话里直接传 `.pptx` 通常能读文字，但表格、备注容易丢；稳妥做法是先本地 `python scripts/extract_pptx.py 课件.pptx -o out/` 再贴 `slides.md`。

## 读图与追问（v0.2）

豆包模型分两类：`doubao-vision` / `doubao-1.5-vision` / `doubao-seed` 系列带视觉，`doubao-1-5-pro` / `doubao-pro` / `doubao-lite` 是纯文本（会自动走本地 OCR 或 `--vision-model`）。`doctor` 会按模型名判断并打印：

```bash
python runtime/tutor.py doctor --provider doubao --model <你的模型ID> --need-vision
python runtime/tutor.py build 讲义.pdf 课件.pptx --provider doubao -o out/课名      # 多文件 → 先出思维导图
python runtime/tutor.py revise out/课名/lesson.json --slide 3 --feedback "想要例子" --provider doubao
python runtime/tutor.py ask    out/课名/lesson.json --q "…" --provider doubao
```

接入点 `ep-xxx` 无法按名字判断能力时会按保守处理（当作无视觉），用 `--vision-backend ocr` 或 `--vision-backend none` 明确指定。
