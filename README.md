# ppt-tutor-skill · PPT 精读教练

![tests](https://img.shields.io/badge/tests-32%20passing-2ea44f) ![python](https://img.shields.io/badge/python-3.10%2B-blue) ![license](https://img.shields.io/badge/license-MIT-green)

> 把课件（一页 PPT、一个 PDF、或一整套多文件讲义）讲成**零基础学生一次学透的期末微课**：
> 先判场景 → 导读（学什么 / 与前面材料的承接 / 先修）→ 术语卡 → 概念/关系/深入三层（术语与公式就地解释）→ 确定性 SVG 配图（长内容先给思维导图）→ 必背/基础/易错 → 考法 → 自测 → **课件原题逐题精解** → **按你的观感定向改** → **追问答疑**。最后渲染成一个能直接打开、可切换纸白/墨黑/米黄三套配色的单文件 HTML，并可导出带图 Word。

面向期末考：只见过这份课件、没有教材、时间紧。它不重写课件，它补课件省略掉的前提、关系和为什么。

- 示例产出（克隆后用浏览器打开）：
  - 单文件短讲稿：[`examples/农业技术经济学-ch2/demo.html`](examples/农业技术经济学-ch2/demo.html)
  - 长文档整章（12 单元 / 15 图 / 10 道题精解）：[`examples/农业技术经济学-ch4/demo.html`](examples/农业技术经济学-ch4/demo.html)
- Agent 使用说明：[`SKILL.md`](SKILL.md)
- 接入文档：[OpenAI](adapters/openai.md) · [DeepSeek](adapters/deepseek.md) · [豆包/火山方舟](adapters/doubao.md) · [识图/OCR 补全](adapters/vision-ocr.md)

---

## 这一版（v0.3）新增了什么

| 你的诉求 | 做法 |
| --- | --- |
| 不同输入用不同方法 | `runtime/router.py` 五条路线：单页 `single_slide` / 短内容 `focused_short` / 单文件 `single_doc` / 长文档 `big_doc` / 多文件一套 `course_pack`，各自给重点（`key_points`）与基础（`foundations`） |
| 长内容要思维导图 | 长文档与多文件**先出总览**：`overview.mindmap`（思维导图）+ 必背重点 / 基础知识 / 延伸了解三张清单；短内容不动用导图 |
| 短内容要形象化 | `prompts/short.md`：概念边界、易混对比、生活类比（+“但要注意”收回术语）、一句延伸；图偏 `compare`/`matrix`/`curve` |
| 生成后问观感并改 | 每页底部 6 个反馈按钮（太浅/太多/偏题/图看不懂/想要例子/题太少）+ 反馈框；`tutor.py revise --slide N --feedback "…"` 只改点名那页 |
| 纯文本模型读不了图 | `runtime/models.py` 能力表 + `doctor`；`runtime/vision.py` 走「视觉模型 → 本地 OCR（rapidocr/tesseract）→ 明确告警」三级；扫描版 PDF 页自动渲染后识图 |
| 常见文件格式 | `scripts/extract_any.py`：pptx / pdf / docx / xlsx / html / txt / md / png / jpg，一次可传多个文件换算出 `units.json` |
| 用记忆联想答疑 | `tutor.py ask --q "…"`：锚（熟悉的事/学过的概念）→ 差（哪里不一样）→ 正（回到定义/公式）→ 写进 HTML 的「答疑记录」 |
| 适配多家模型 | 仍走 OpenAI 兼容接口：OpenAI / DeepSeek / 豆包 / 自定义网关；视觉模型可单独指定（`--vision-model`） |
| 课件里的题要讲透 | `problems` 字段 + [`prompts/solve.md`](prompts/solve.md)：已知/求/分步算式/每步理由/答/验算/易错/与教材原解不一致处；HTML 题卡 + Word 精解段 |
| 读者可能完全零基础 | `intro`：学什么、与前面材料是否承接、需要先备哪些知识、学完会做哪几件事；正文每页仍保留「读它之前应先会」 |
| 术语与公式不要堆在后面 | 「即用即释」：写作时用 `{{术语|一句解释}}` 内联，渲染成术语 + 括注；全文同一术语只解释一次（`polish` 与 `schema` 双向保证） |
| 语气不要 AI 腔 | [`prompts/style.md`](prompts/style.md)：客观、冷静、简洁；禁用「不是…而是…」「一句话收尾」「拔高句」「三段式排比」等清单；示例稿用 `polish.py` 定点回改 |
| 排版要像讲义 | 学术版式 CSS：宋体正文、细线分隔、无圆角无阴影、小标签章节号、等宽页码；手机断点 + 打印回纸白 |
| 图要合逻辑且多样 | 图型 7 → 9（新增环形饼图 `pie`、条形图 `bar`）；一页可带第二张副图 `diagram_b`；一份长讲义按内容分工用至少三种图型 |
| 网页要能换色 | 顶栏三键切换纸白 / 墨黑 / 米黄，`localStorage` 记忆，head 内联脚本提前应用避免闪白；深色下配图保留浅色纸底 |

---

## 它每一单元会给你什么

| 模块 | 作用 |
| --- | --- |
| 优先级徽章 | `核心必考` / `基础概念` / `延伸了解` |
| 这一页必须会背（`key_points`） | **重点**：会背就能拿分的话 |
| 读它之前应先会（`foundations`） | **基础**：不熟就先回头补的先修，与重点严格分开 |
| 一句话主旨 | 这页到底在论证什么，先立靶子 |
| 术语卡（2–5 个） | 白话（+类比）+ 规范定义 + “为什么在这页出现”，零基础不再卡词 |
| 即用即释（`{{}}`） | 正文首次出现术语/缩写/公式时就地给出短解释，不把读者打发到术语表 |
| ① 概念层 | 是什么、由什么组成、怎么算 |
| ② 关系层 | 谁影响谁、因果链、条件与对比、和前后页的接口 |
| ③ 深入层 | 为什么成立、一步推导/最小算例、边界与反例、考试陷阱 |
| 一张图（可加副图） | 9 种图型选一，画**关系**：流程/闭环/对比/树/曲线/四象限/思维导图/环形饼图/条形图；必要时再加 `diagram_b` |
| 易错点 | 「错误想法 → 正确理解」2–4 条 |
| 会怎么考 | 选择/判断/简答/计算，只给考法 |
| 自测 2–3 题 | 至少一题考关系或计算，含答案与解析（页面里默认折叠） |
| 原题精解（`problems`） | 课件上的例题与习题逐题拆步，附验算与教材笔误勘误 |
| 带走三句话 | 是什么 / 怎么串 / 怎么考 |
| 这页讲得怎么样 | 6 个一键反馈按钮 → 自动填进反馈框 → 复制回对话或用 `revise` |

总览区还有：整体逻辑、先修知识、学习顺序、**思维导图**（长/多文件）、必背重点 / 基础知识 / 延伸了解三张清单、本次路线说明。

---

## 快速开始

### 路线 1：全自动 CLI（推荐）

```bash
git clone https://github.com/<you>/ppt-tutor-skill.git && cd ppt-tutor-skill
pip install -r requirements.txt

cp .env.example .env                      # 可选：把 key 填进 .env（不要提交真实 key）
export DEEPSEEK_API_KEY=sk-...           # 或 OPENAI_API_KEY / ARK_API_KEY

# 先看模型能不能读图、能不能吐 JSON
python runtime/tutor.py doctor --provider deepseek --model deepseek-chat --need-vision

# 单个文件（pptx / pdf / docx / xlsx / html / txt 都行）
python runtime/tutor.py build 期末课件.pdf --provider deepseek -o out/课件名

# 一整套课件（多个文件）→ 自动先出思维导图总览，再逐单元
python runtime/tutor.py build ch1.pdf ch2.pdf 习题.docx --provider doubao -o out/课名

# 单页截图给纯文本模型看：让它自己 OCR
python runtime/tutor.py build 这一页.png --provider deepseek --vision-backend auto -o out/单页

# 让另一个视觉模型替主模型读图
python runtime/tutor.py build 扫描件.pdf --provider deepseek --vision-model gpt-4o-mini -o out/x

open out/课件名/index.html
```

先试两单元：`--slides 1-2`；强制某个场景：`--scenario single_slide|focused_short|single_doc|big_doc|course_pack`。

### 生成之后：问观感 → 定向改

页面每一页底部点「太浅 / 太多 / 偏题 / 图看不懂 / 想要例子 / 题太少」，或直接写一句，复制回来：

```bash
python runtime/tutor.py revise out/课件名/lesson.json --slide 2 --feedback "太多了，请精简到 1200 字以内" --provider deepseek
```

只重写第 2 单元，其余原样；改完自动重新校验并重渲染 `index.html`。

### 追问答疑

```bash
python runtime/tutor.py ask out/课件名/lesson.json --q "边际产量一直降，为什么总产量还在涨？" --slide 2 --provider deepseek
```

答案按「锚 → 差 → 正」组织，写进 `lesson.json` 的 `qa` 并重新渲染到「答疑记录」区。

### 路线 2：任何 AI 对话里直接用（零代码）

把 [`prompts/system.md`](prompts/system.md) + [`prompts/diagram.md`](prompts/diagram.md)（短内容再加 `prompts/short.md`，整套再加 `prompts/course.md`）贴进 ChatGPT / DeepSeek / 豆包 的对话或系统提示，然后贴某一页的文字（或上传文件），说：

> 按系统提示词，讲解第 3 页，只输出这一页的 JSON。

收到后觉得太浅/太多，把 `prompts/revise.md` 一起贴进去再说“第 2 页太多，按 revise 规则重出这一页 JSON”。追问则用 `prompts/ask.md`。
不想看 JSON 也可以直接要 Markdown 版式（见 `SKILL.md` 第 9 节）。

### 路线 3：Agent Skills 客户端（Claude 等）

把整个文件夹放进 skills 目录（例如 `~/.claude/skills/ppt-tutor-skill/`），`SKILL.md` 头部带 `name` / `description`，命中即触发。

### 路线 4：离线自检

```bash
python runtime/tutor.py render examples/农业技术经济学-ch2/lesson.json -o demo.html
python runtime/tutor.py selfcheck       # 示例校验+渲染、9 种图型渲染、OCR 后端探测，不联网
```

---

## 工作流

```mermaid
flowchart TD
    A[pptx / pdf / docx / xlsx / html / txt / png / jpg<br/>可多个文件] --> B[extract_any.py<br/>units.json + assets/]
    B --> C[router.py 判场景<br/>single_slide · focused_short · single_doc · big_doc · course_pack]
    C --> D{含图单元?}
    D -- 是 --> E[vision.py<br/>视觉模型 → 本地 OCR → 告警]
    D -- 否 --> F
    E --> F[总览<br/>big_picture · prerequisites · roadmap<br/>长/多文件: mindmap + 三张清单]
    F --> G[逐单元调用模型<br/>一单元一次 · 短内容加 short.md]
    G --> H{schema 校验}
    H -- 不通过 --> I[带错误重试 1 次]
    I --> H
    H -- 通过 --> J[render.py<br/>单文件 HTML + 反馈按钮]
    H -- 仍失败 --> K[存 out/failed/ 跳过本单元]
    J --> L[学生观感 → revise<br/>只改点名单元]
    J --> M[学生追问 → ask<br/>锚→差→正 → 答疑区]
```

**为什么一单元一次调用**：一次生成整章，每单元都会缩水成“正确的废话”。一单元一个 JSON 还能校验、重试、断点续跑、定点修订。

---

## 输入格式支持

| 格式 | 抽取方式 | 产出单元 |
| --- | --- | --- |
| `.pptx` | python-pptx：文本框 + 表格 + 备注 + 图片 | 每页幻灯片一个单元 |
| `.pdf` | pypdf / pdfplumber；某页 < 40 字判为扫描页，`needs_vision` 并 `pdftoppm` 渲染 | 每页一个单元 |
| `.docx` | python-docx，按 Heading 或每 1800 字切块 | 每节/每块一个 |
| `.xlsx` | openpyxl，每个 sheet 一个单元，行以 ` \| ` 拼接（截 200 行） | 每 sheet 一个 |
| `.html` | BeautifulSoup，按 h1/h2 切 | 每节一个 |
| `.txt` `.md` | 每 1800 字切块 | 每块一个 |
| `.png` `.jpg` `.jpeg` `.webp` `.bmp` | 拷到 assets，`needs_vision: true` | 每图一个 |

依赖缺失时只跳过对应格式并提示 `pip install ...`，不会整体崩。

---

## 模型能力表与识图

`runtime/models.py` 用规则猜模型能力（vision / json_mode / 上下文长度），未知模型按保守处理：

| 模型族 | 视觉 | 备注 |
| --- | --- | --- |
| gpt-4o / gpt-4.1 / gpt-5 / o3 / o4 | ✅ | |
| claude / gemini / qwen-vl / glm-4v / internvl / *-vl | ✅ | |
| doubao-vision / doubao-1.5-vision / doubao-seed | ✅ | |
| deepseek-chat / deepseek-reasoner | ❌ | 走 OCR 或 `--vision-model` |
| doubao-1-5-pro / doubao-pro / doubao-lite | ❌ | 同上 |
| gpt-3.5 | ❌ | |
| deepseek-reasoner / o1 | ❌ JSON 模式 | 自动降级不用 `response_format` |

`tutor.py doctor` 会打印能力表并给出建议；`--vision-backend model|ocr|auto|none`、`--vision-model`、`--vision-provider` 控制走哪条路。
识图方案、GitHub 项目（PaddleOCR / RapidOCR / MinerU / markitdown / tesseract）与自接方法见 [`adapters/vision-ocr.md`](adapters/vision-ocr.md)。

---

## 制图：9 种图型，本地确定性渲染

渲染器 `runtime/diagrams.py` 只依赖标准库，输出 360 宽手机友好的内联 SVG，**不联网、无 CDN、无 JavaScript**。模型只产出 JSON 数据，不写 SVG——避免注入、避免每家画风乱飘。

| type | 什么时候用 | 关键字段 |
| --- | --- | --- |
| `flow` | 步骤 / 推导链 / 因果链 | `nodes`（2–6），`edges[].label` |
| `cycle` | 反馈回路、闭环 | `nodes`（2–6），自动画回环虚线 |
| `compare` | 2–3 个对象逐维对比 | `columns[].title/rows` |
| `tree` | 分类、层级、构成拆解 | `root` + `groups[].items` |
| `curve` | 变量间关系（生产函数、递减曲线、供需） | `series[].points`、`vline`、可加右轴 `axis:"right"` + `y2_range` |
| `matrix` | 两维四格（象限定位） | `cells`（4 个，左上→右下） |
| `mindmap` | 整套材料的全局知识地图（**仅总览**） | `root` + `groups`（2–6 个分支，每支 1–5 要点） |
| `pie` | 构成占比（收益拆分、成本结构） | `items[].label/value`，可选 `center` 两行中心文字 |
| `bar` | 同一口径下 3–6 项的横向比较 | `items[].label/value`、`unit`、`max`、`note` |

完整字数上限与范例见 [`prompts/diagram.md`](prompts/diagram.md)。一页可再给一张 `diagram_b` 作为副图（例如主图曲线 + 副图饼图），两份图必须说同一件事的不同侧面。

---

## 接入不同模型

`runtime/providers.py` 用标准库 `urllib` 实现 OpenAI 兼容的 `/chat/completions`，零额外依赖：

| provider | base_url（内置） | Key 环境变量 | 默认模型 |
| --- | --- | --- | --- |
| `openai` | `https://api.openai.com/v1` | `OPENAI_API_KEY` | `gpt-4o-mini` |
| `deepseek` | `https://api.deepseek.com` | `DEEPSEEK_API_KEY` | `deepseek-chat` |
| `doubao` | `https://ark.cn-beijing.volces.com/api/v3` | `ARK_API_KEY` / `DOUBAO_API_KEY` | `doubao-1-5-pro-32k-250115`（以控制台为准） |
| `custom` | `--base-url` | `LLM_API_KEY` | `--model` 指定 |

```bash
# 主模型 deepseek（纯文本）+ 读图交给 gpt-4o-mini
python runtime/tutor.py build 扫描讲义.pdf --provider deepseek --vision-provider openai --vision-model gpt-4o-mini -o out/x
```

JSON 模式用 `response_format={"type":"json_object"}`，接口不支持时自动降级，无需手工切换。

---

## 仓库结构

```
ppt-tutor-skill/
├── SKILL.md                  # Agent 技能说明（场景路由 / 工作流 / 质量门槛 / 命令）
├── prompts/
│   ├── system.md             # 系统提示词 + slide schema + 追问三步法
│   ├── diagram.md            # 制图规范：9 种图型、字数上限、反例
│   ├── short.md              # 单页 / 短内容：概念边界、易混对比、类比、延伸
│   ├── course.md             # 总览 + 思维导图 + 必背/基础/延伸清单
│   ├── revise.md             # 按反馈定向改（太浅/太多/偏题/图不懂/要例子/题少）
│   ├── ask.md                # 追问答疑（锚→差→正，只出 JSON）
│   ├── solve.md              # 课件原题逐题精解（已知/求/步骤/验算/易错/勘误）
│   └── style.md              # 文风与排版规范（去 AI 腔、即用即释、学术排版）
├── scripts/
│   ├── extract_any.py        # 多格式统一抽取 → units.json
│   ├── extract_pptx.py       # pptx 专用（可单独用）
│   └── export_docx.py        # lesson.json → 带配图 Word（三级降级出图）
├── runtime/
│   ├── tutor.py              # CLI: extract / doctor / build / revise / ask / render / selfcheck
│   ├── providers.py          # OpenAI / DeepSeek / 豆包 适配（标准库）
│   ├── models.py             # 模型能力表（vision / json_mode / ctx）
│   ├── vision.py             # 视觉模型 + OCR 链 + PDF 页渲染
│   ├── router.py             # 场景判定与策略
│   ├── diagrams.py           # 9 种图型 → SVG（确定性）
│   ├── render.py             # lesson.json → 单文件 HTML（导读、题卡、三套配色、反馈条、答疑区）
│   └── schema.py             # 轻量校验（intro/gloss/priority/problems/diagram/mindmap/qa）
├── adapters/                 # openai.md / deepseek.md / doubao.md / vision-ocr.md
├── examples/                 # ch2 单文件短讲稿、ch4 长文档整章（lesson.json + demo.html）
├── tests/                    # unittest（32 个用例，不联网）
└── .github/workflows/ci.yml  # 语法检查 + 单元测试 + selfcheck
```

## 质量保证

- **结构校验**：`schema.validate_slide` 检查字段、层级是否为空、`priority` 枚举、图的 spec 是否合法（含 `mindmap`、`qa`）；不通过就带着错误清单让模型重试一次。
- **失败降级**：仍失败 → 原文存 `out/failed/unit-N.txt` 并跳过；单页配图坏了只在该页显示提示，不拖垮整页；OCR 没读出字会告警，不编。
- **防注入**：所有文本 `html.escape`，模型不能往页面里塞 `<script>`。
- **数据可复核**：示例里的算例可手算核对（`Δ产量 / Δ投入`）；提示词要求“没有的信息不许编”。
- **移动端**：390px 宽实测无横向溢出；纸白/墨黑/米黄三套配色一键切换并记忆；打印回纸白、隐藏导航与反馈条。
- **可审计的修改**：`revise` 只动点名单元、终端打印变更字段；`ask` 追加到 `qa` 不覆盖原讲解。

## 已知限制（诚实声明）

1. 识图是尽力而为：OCR 会认错公式（`Δ`、上下标），视觉模型也可能描述偏差；提示词要求“可能有误差、关键公式对照原图”，识别为空时会告警而不是编内容。
2. 讲解由大模型生成，可能存在事实/公式偏差——HTML 页脚与提示词都要求“对照教材复核”；示例之外的学科请自行抽查。
3. 公式统一用纯文本（`MP = Δ产量 / Δ投入`），不做 LaTeX 渲染。
4. `doubao` 的模型 ID 随平台更新变化，默认值只是占位，请以火山方舟控制台为准。
5. 单单元 JSON 约 1200–2000 字，一份 40 页课件大约 40 次调用——注意 token 成本，用 `--slides` 分批。
6. 思维导图只在 `overview` 出现且建议 2–6 个分支，超大的课程请按章拆成多次 `build`。
7. `revise` / `ask` 需要 `lesson.json`（即通过 CLI 生成的产物）；纯对话模式下改用对应的 prompt 文件手工替换 JSON。

## Roadmap

- [x] 多格式抽取（pptx/pdf/docx/xlsx/html/txt/图片）
- [x] 场景路由（单页/短内容/单文件/长文档/多文件）
- [x] 思维导图 + 必背/基础/延伸清单
- [x] 观感反馈按钮 + `revise` 定向修改
- [x] 识图：视觉模型 / 本地 OCR 三级补全 + `doctor`
- [x] 追问答疑（锚→差→正）
- [x] 课件原题逐题精解 + 教材笔误勘误
- [x] 导读、即用即释、学术版式、九种图型、三套配色
- [x] 导出带图 Word（`export_docx.py`）
- [ ] 导出 PDF 与 Anki 卡片（CSV）
- [ ] 把多张单页结果合并成一份课程（跨文件 `lesson.json` 合并）
- [ ] 英文版提示词与 i18n
- [ ] 浏览器插件：在网页版 PPT 旁直接开侧栏

## 贡献

欢迎 PR：新增图型（在 `diagrams.py` 加 `_render_xxx` 并在 `validate` 注册）、改进提示词、补充不同学科的示例（`examples/`）、接新 OCR 后端（见 `adapters/vision-ocr.md` 末节）。提交前请跑：

```bash
python -m unittest discover -s tests -v && python runtime/tutor.py selfcheck
```

## License

MIT © 2026 contributors