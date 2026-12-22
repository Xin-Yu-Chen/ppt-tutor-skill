# ppt-tutor-skill · 课件精读教练

![tests](https://img.shields.io/badge/tests-32%20passing-2ea44f) ![python](https://img.shields.io/badge/python-3.10%2B-blue) ![license](https://img.shields.io/badge/license-MIT-green)

> 把 PPT、PDF、Word、表格、网页、讲义稿与课件截图，转换为零基础读者可直接学透的结构化复习讲义：自动识别场景、三层递进讲解、原题逐题精解、九种离线逻辑图型、三套配色切换，并导出单文件 HTML 与带配图 Word。

- **模型无关**：接入任意 OpenAI 兼容接口（OpenAI / DeepSeek / 豆包 / 自定义网关），视觉模型可与主模型分离。
- **离线渲染**：配图与页面全部由标准库确定性生成，不依赖 CDN、前端框架或在线图表服务。
- **双形态可用**：既可作为 Agent Skill 挂载到对话客户端，也可通过命令行批量生成；提示词亦可单独抽出使用。
- **可审计**：每一单元对应一份结构化 `lesson.json`，校验、重试、定点修改、追问留痕均可回溯。

示例产出（克隆后用浏览器打开）：

- 单文件短讲稿：[`examples/农业技术经济学-ch2/demo.html`](examples/农业技术经济学-ch2/demo.html)
- 长文档整章（12 单元 / 15 图 / 10 道题精解）：[`examples/农业技术经济学-ch4/demo.html`](examples/农业技术经济学-ch4/demo.html)

---

## 功能总览

### 1. 多格式课件抽取

`scripts/extract_any.py` 统一解析常见课件与文本格式，输出结构化 `units.json`；一次可传入多个文件，依赖缺失时只跳过对应格式并提示安装，不整体中断。

| 格式 | 抽取方式 | 单元划分 |
| --- | --- | --- |
| `.pptx` | python-pptx：文本框、表格、备注、图片 | 每页幻灯片一个单元 |
| `.pdf` | pypdf / pdfplumber；页内文字少于 40 字判为扫描页，标记 `needs_vision` 并渲染页面 | 每页一个单元 |
| `.docx` | python-docx，按 Heading 或每 1800 字切块 | 每节 / 每块一个 |
| `.xlsx` | openpyxl，每个 sheet 一个单元，行以 ` \| ` 拼接（截 200 行） | 每 sheet 一个 |
| `.html` | BeautifulSoup，按 h1 / h2 切分 | 每节一个 |
| `.txt` `.md` | 每 1800 字切块 | 每块一个 |
| `.png` `.jpg` `.jpeg` `.webp` `.bmp` | 拷贝到 assets，标记 `needs_vision: true` | 每图一个单元 |

### 2. 五种场景自动路由

`runtime/router.py` 按文件数量、篇幅与字数判定场景，为不同场景匹配对应的讲解侧重与是否启用总览导图；场景也可通过 `--scenario` 强制指定。

| 场景 | 适用输入 | 处理侧重 |
| --- | --- | --- |
| `single_slide` | 单页 PPT / 单张图 / 一页 PDF / 一小段文字 | 讲透单点 + 形象化类比 |
| `focused_short` | 短内容（≤ 900 字、单一主题） | 概念辨析、易混对比、生活类比、一句延伸 |
| `single_doc` | 单个 PDF / Word / Excel / HTML | 逐页、逐节精读 |
| `big_doc` | 单文件长文档（≥ 15 单元或 ≥ 12000 字） | 先出思维导图总览，再逐节展开 |
| `course_pack` | 多个文件构成一套课件 | 全局思维导图 + 跨文件重点分层 |

### 3. 结构化讲义生成

每一单元按固定骨架产出，重点、先修与延伸内容严格分层，避免基础概念与考点混在一起。

| 模块 | 内容 |
| --- | --- |
| 优先级徽章 | `核心必考` / `基础概念` / `延伸了解` |
| 必背重点 `key_points` | 会背即可得分的结论性要点 |
| 先修基础 `foundations` | 不熟则需回头补齐的前置知识，与重点分列 |
| 一句话主旨 | 本单元要论证的核心判断 |
| 导读 `intro` | 学什么、与前面材料是否承接、需要先备哪些知识、学完能做什么 |
| 术语卡 | 2–5 个术语：白话解释（含类比）、规范定义、在本单元出现的原因 |
| 即用即释 | 正文首次出现的术语、英文缩写、公式就地给出短解释（`{{术语\|解释}}`），同一术语全篇只释一次 |
| 概念层 | 是什么、由什么组成、怎么算 |
| 关系层 | 谁影响谁、因果链、条件与对比、与前后单元的接口 |
| 深入层 | 为什么成立、一步推导或最小算例、边界与反例、考试陷阱 |
| 易错点 | 「错误想法 → 正确理解」2–4 条 |
| 考法 | 选择 / 判断 / 简答 / 计算，只列考查方向 |
| 自测题 | 2–3 题，至少一题考关系或计算，答案与解析默认折叠 |
| 带走三句话 | 是什么 / 怎么串 / 怎么考 |

长文档与多文件课件在单元之前生成总览：整体逻辑、先修知识、学习顺序、思维导图，以及必背重点 / 基础知识 / 延伸了解三张清单；短内容不启用导图。

### 4. 习题逐题精解

`prompts/solve.md` 与 `schema.validate_problems` 约束习题输出；题干缺步骤或缺答案时校验直接卡住。HTML 题卡与 Word 精解段按同一顺序排列。

- **题干拆解**：已知条件、所求问题分列。
- **分步演算**：每一步给出算式与该步理由，不只给最终结果。
- **答案与验算**：给出结论后附验算过程；发现教材原解笔误时单独标注勘误。
- **易错提醒**：列出常见错用与边界条件。

### 5. 九种确定性逻辑图型

`runtime/diagrams.py` 只依赖标准库，输出 360 宽、手机友好的内联 SVG；模型只产出 JSON 数据，不直接写 SVG，避免注入与画风漂移。一页可带第二张副图 `diagram_b`，两张图须说明同一对象的不同侧面。

| 类型 | 适用场景 | 关键字段 |
| --- | --- | --- |
| `flow` | 步骤、推导链、因果链 | `nodes`（2–6），`edges[].label` |
| `cycle` | 反馈回路、闭环 | `nodes`（2–6），自动绘制回环虚线 |
| `compare` | 2–3 个对象逐维对比 | `columns[].title/rows` |
| `tree` | 分类、层级、构成拆解 | `root` + `groups[].items` |
| `curve` | 变量关系（生产函数、递减曲线、供需） | `series[].points`、`vline`，可加右轴 `axis:"right"` + `y2_range` |
| `matrix` | 两维四格（象限定位） | `cells`（4 个，左上 → 右下） |
| `mindmap` | 整套材料的全局知识地图（仅总览使用） | `root` + `groups`（2–6 分支，每支 1–5 要点） |
| `pie` | 构成占比（收益拆分、成本结构） | `items[].label/value`，可选两行中心文字 `center` |
| `bar` | 同一口径下 3–6 项横向比较 | `items[].label/value`、`unit`、`max`、`note` |

### 6. 识图与 OCR 三级链

`runtime/vision.py` 按「视觉模型 → 本地 OCR → 明确告警」逐级兜底；扫描版 PDF 页面先渲染为图片再识别。

- **视觉模型**：可指定独立于主模型的 `--vision-model` 与 `--vision-provider`。
- **本地 OCR**：支持 rapidocr-onnxruntime（轻量推荐）与 tesseract-cli（需系统 OCR 引擎与语言包）。
- **识别兜底**：识别为空时给出告警，不补造内容；`doctor` 命令输出当前模型能力表与 OCR 后端状态。

### 7. 多模型接入

`runtime/providers.py` 以标准库 `urllib` 实现 OpenAI 兼容的 `/chat/completions`，零额外三方依赖；JSON 模式使用 `response_format={"type":"json_object"}`，接口不支持时自动降级。

| provider | 内置 base_url | Key 环境变量 | 默认模型 |
| --- | --- | --- | --- |
| `openai` | `https://api.openai.com/v1` | `OPENAI_API_KEY` | `gpt-4o-mini` |
| `deepseek` | `https://api.deepseek.com` | `DEEPSEEK_API_KEY` | `deepseek-chat` |
| `doubao` | `https://ark.cn-beijing.volces.com/api/v3` | `ARK_API_KEY` / `DOUBAO_API_KEY` | `doubao-1-5-pro-32k-250115`（以控制台为准） |
| `custom` | `--base-url` | `LLM_API_KEY` | `--model` 指定 |

`runtime/models.py` 按规则推断模型能力（视觉、JSON 模式、上下文长度），未知模型按保守配置处理。

| 模型族 | 视觉 | 备注 |
| --- | --- | --- |
| gpt-4o / gpt-4.1 / gpt-5 / o3 / o4 | ✅ | |
| claude / gemini / qwen-vl / glm-4v / internvl / `*-vl` | ✅ | |
| doubao-vision / doubao-1.5-vision / doubao-seed | ✅ | |
| deepseek-chat / deepseek-reasoner | ❌ | 走本地 OCR 或指定视觉模型 |
| doubao-1-5-pro / doubao-pro / doubao-lite | ❌ | 同上 |
| gpt-3.5 | ❌ | |
| deepseek-reasoner / o1 | ❌ JSON 模式 | 自动降级，不使用 `response_format` |

### 8. 产物导出

**单文件 HTML**（`runtime/render.py`）

- 导读、术语卡、三层讲解、题卡、反馈条、答疑记录同页组织；
- 纸白 / 墨黑 / 米黄三套配色一键切换，`localStorage` 记忆选择，内联脚本提前应用避免闪白；深色模式下配图保留浅色纸底；
- 390px 宽度无横向溢出；打印时回纸白，隐藏导航与反馈条；
- 全部文本经 `html.escape` 转义，模型输出无法注入 `<script>`。

**带配图 Word**（`scripts/export_docx.py`）

- 由 `lesson.json` 生成可编辑 `.docx`，SVG 图三级降级转为 PNG 嵌入；
- 答案加粗、验算与易错内容缩进，版式与 HTML 同序。

### 9. 迭代闭环

| 命令 | 作用 |
| --- | --- |
| `revise` | 按反馈只重写指定单元，其余原样；改完自动重新校验并重渲染 |
| `ask` | 以「锚 → 差 → 正」的记忆联想结构回答追问，追加到 `qa` 区，不覆盖原讲解 |
| `render` | 将已有 `lesson.json` 重新渲染为 HTML，不调用模型 |
| `selfcheck` | 离线自检：示例校验、九种图型渲染、OCR 后端探测，不联网 |

### 10. 工程质量

- **结构校验**：`schema.validate_slide` 检查字段、空层级、`priority` 枚举、图型 spec 与 `mindmap` / `qa` 合法性；不通过则带错误清单重试一次。
- **失败降级**：重试仍失败的单元存至 `out/failed/unit-N.txt` 并跳过；单页配图损坏仅在该页提示，不影响整页。
- **可复核**：示例算例可手算核对；提示词要求缺失信息不编造。
- **测试与 CI**：32 个离线 unittest 用例；GitHub Actions 在 Python 3.10 / 3.12 双版本跑编译检查、单元测试与 selfcheck。

---

## 快速开始

### 环境准备

```bash
git clone https://github.com/Xin-Yu-Chen/ppt-tutor-skill.git && cd ppt-tutor-skill
pip install -r requirements.txt

cp .env.example .env        # 可选：填入 Key；真实 Key 不提交仓库
export DEEPSEEK_API_KEY=sk-...   # 或 OPENAI_API_KEY / ARK_API_KEY
```

### 命令行生成

```bash
# 先检查模型能力与本地 OCR 状态
python runtime/tutor.py doctor --provider deepseek --model deepseek-chat --need-vision

# 单个文件（pptx / pdf / docx / xlsx / html / txt / 图片均可）
python runtime/tutor.py build 期末课件.pdf --provider deepseek -o out/课件名

# 一整套多文件课件：先出思维导图总览，再逐单元生成
python runtime/tutor.py build ch1.pdf ch2.pdf 习题.docx --provider doubao -o out/课名

# 单页截图交给纯文本模型自行 OCR
python runtime/tutor.py build 这一页.png --provider deepseek --vision-backend auto -o out/单页

# 主模型纯文本读图，另起视觉模型替它识图
python runtime/tutor.py build 扫描件.pdf --provider deepseek --vision-model gpt-4o-mini -o out/x

# 只跑前两单元；强制指定场景
python runtime/tutor.py build 课件.pdf --slides 1-2 --scenario single_doc -o out/x
```

常用 `build` 参数：

| 参数 | 说明 |
| --- | --- |
| `--slides "1,3-5"` | 只处理指定单元 |
| `--scenario` | `single_slide` / `focused_short` / `single_doc` / `big_doc` / `course_pack` |
| `--title` `--course` | 覆盖讲义标题与课程名 |
| `--no-overview` | 不生成总览区 |
| `--no-images` | 跳过图片抽取 |
| `--force-mindmap` | 强制生成思维导图 |
| `--vision-model` `--vision-provider` | 独立视觉模型与服务商 |
| `--vision-backend` | `model` / `ocr` / `auto` / `none` |

### 定向修改与追问

```bash
# 只重写第 2 单元，按反馈精简
python runtime/tutor.py revise out/课件名/lesson.json --slide 2 \
  --feedback "太多了，精简到 1200 字以内" --provider deepseek

# 就某单元提问，记入答疑区
python runtime/tutor.py ask out/课件名/lesson.json --q "边际产量一直降，为什么总产量还在涨？" --slide 2 --provider deepseek
```

### 导出 HTML 与 Word

```bash
# 已有 lesson.json → 单文件 HTML
python runtime/tutor.py render examples/农业技术经济学-ch2/lesson.json -o demo.html

# lesson.json → 带配图 Word
python scripts/export_docx.py out/x/lesson.json -o out/x/讲义.docx

# 离线自检
python runtime/tutor.py selfcheck
```

### 零代码：提示词直连

将 `prompts/system.md` 与 `prompts/diagram.md` 贴入任意对话的系统提示；短内容追加 `prompts/short.md`，整套课件追加 `prompts/course.md`。之后按提示词输出单页 JSON，反馈迭代使用 `prompts/revise.md`，追问使用 `prompts/ask.md`，习题讲解使用 `prompts/solve.md`。

### Agent Skill 挂载

将整个文件夹放入 skills 目录（例如 `~/.claude/skills/ppt-tutor-skill/`），`SKILL.md` 头部的 `name` / `description` 即作为触发依据。

---

## 工作流

```mermaid
flowchart TD
    A[pptx / pdf / docx / xlsx / html / txt / png / jpg<br/>可多文件] --> B[extract_any.py<br/>units.json + assets/]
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
    J --> L[revise 定向修改<br/>只改点名单元]
    J --> M[ask 追问答疑<br/>锚 → 差 → 正 → 答疑区]
```

一次生成整章会使各单元缩水为「正确的废话」；因此按单元逐次调用，每单元独立校验、可重试、可断点续跑、可定点修订。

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
│   ├── revise.md             # 按反馈定向修改（太浅/太多/偏题/图不懂/要例子/题少）
│   ├── ask.md                # 追问答疑（锚 → 差 → 正，只出 JSON）
│   ├── solve.md              # 课件原题逐题精解（已知/求/步骤/验算/易错/勘误）
│   └── style.md             # 文风与排版规范（去 AI 腔、即用即释、学术版式）
├── scripts/
│   ├── extract_any.py        # 多格式统一抽取 → units.json
│   ├── extract_pptx.py       # pptx 专用（可单独使用）
│   └── export_docx.py        # lesson.json → 带配图 Word（三级降级出图）
├── runtime/
│   ├── tutor.py              # CLI：extract / doctor / build / revise / ask / render / selfcheck
│   ├── providers.py          # OpenAI / DeepSeek / 豆包 适配（标准库）
│   ├── models.py              # 模型能力表（vision / json_mode / ctx）
│   ├── vision.py             # 视觉模型 + OCR 链 + PDF 页渲染
│   ├── router.py             # 场景判定与策略
│   ├── diagrams.py           # 9 种图型 → SVG（确定性）
│   ├── render.py              # lesson.json → 单文件 HTML（导读、题卡、三套配色、反馈条、答疑区）
│   └── schema.py             # 轻量校验（intro/gloss/priority/problems/diagram/mindmap/qa）
├── adapters/                 # openai.md / deepseek.md / doubao.md / vision-ocr.md
├── examples/                 # ch2 单文件短讲稿、ch4 长文档整章（lesson.json + demo.html）
├── tests/                    # unittest（32 个离线用例）
└── .github/workflows/ci.yml  # 语法检查 + 单元测试 + selfcheck
```

## 环境变量

| 变量 | 用途 |
| --- | --- |
| `OPENAI_API_KEY` | OpenAI 接口 Key |
| `DEEPSEEK_API_KEY` | DeepSeek 接口 Key |
| `ARK_API_KEY` / `DOUBAO_API_KEY` | 豆包 / 火山方舟接口 Key |
| `LLM_API_KEY` | `custom` 服务商 Key |
| `TUTOR_MODEL` | 可选：覆盖默认模型 |

## 已知限制

1. 识图为尽力而为：OCR 可能认错公式符号（`Δ`、上下标），视觉模型描述也可能存在偏差；关键公式须对照原图复核，识别为空时告警而非补造。
2. 讲解由大模型生成，可能存在事实或公式偏差，示例之外的学科建议抽查；HTML 页脚与提示词均要求对照教材复核。
3. 公式以纯文本呈现（如 `MP = Δ产量 / Δ投入`），暂不做 LaTeX 渲染。
4. `doubao` 模型 ID 随平台更新变化，内置默认值仅为占位，以火山方舟控制台为准。
5. 单单元 JSON 约 1200–2000 字，一份 40 页课件约对应 40 次模型调用；可用 `--slides` 分批控制 token 成本。
6. 思维导图仅在总览出现，建议 2–6 个分支；超大课程按章拆分为多次 `build`。
7. `revise` / `ask` 依赖 `lesson.json`（CLI 生成产物）；纯对话模式下改用对应 prompt 文件手工替换 JSON。

## Roadmap

- [x] 多格式抽取（pptx / pdf / docx / xlsx / html / txt / 图片）
- [x] 场景路由（单页 / 短内容 / 单文件 / 长文档 / 多文件）
- [x] 思维导图 + 必背 / 基础 / 延伸清单
- [x] 反馈按钮 + `revise` 定向修改
- [x] 识图：视觉模型 / 本地 OCR 三级补全 + `doctor`
- [x] 追问答疑（锚 → 差 → 正）
- [x] 课件原题逐题精解 + 教材笔误勘误
- [x] 导读、即用即释、学术版式、九种图型、三套配色
- [x] 导出带图 Word（`export_docx.py`）
- [ ] 导出 PDF 与 Anki 卡片（CSV）
- [ ] 多张单页结果合并为一份课程（跨文件 `lesson.json` 合并）
- [ ] 英文版提示词与 i18n
- [ ] 浏览器插件：在网页版 PPT 旁直接开启侧栏

## 贡献

欢迎 PR：新增图型（在 `diagrams.py` 增加 `_render_xxx` 并在 `validate` 注册）、改进提示词、补充不同学科示例（`examples/`）、接入新 OCR 后端（见 `adapters/vision-ocr.md` 末节）。提交前请运行：

```bash
python -m unittest discover -s tests -v && python runtime/tutor.py selfcheck
```

## License

MIT © 2026 contributors
