---
name: ppt-deep-tutor
description: 把课件（.pptx/.pdf/.docx/.xlsx/.html/.txt/.png/.jpg，单页或整套多文件）讲成零基础学生能彻底学懂的期末复习材料：先判场景（单页/短内容/单文件/长文档/多文件一套课件）再分路处理；开篇先用「导读」交代学什么、与哪份材料承接、需要先会什么、学完能做什么；逐单元产出术语卡、概念→关系→深入三层讲解、确定性 SVG 配图（9 种图型：流程/闭环/对比/分类树/曲线/四格矩阵/思维导图/饼图/条形图）、必背点与易错点、考法和自测；术语、英文缩写与公式在出现处就近解释（{{术语|解释}} 标记）；文风客观冷静、句子简洁，按学术材料排版；课件里的例题、习题、思考题一律逐题精解（题干→已知求→分步演算→答案→验算→易错，自己算一遍并标注教材笔误）；HTML 支持纸白/墨黑/米黄三套配色切换；输出后按学生反馈定向修改，并可回答追问（锚→差→正）。当用户说“帮我讲这页/这份 PDF/这套课件”“看不懂”“梳理期末重点”“配张图讲清楚”“太浅了/太多了”“把上面的题解出来/给解题过程”，或上传课件 PDF/PPT/截图要求讲解、做复习讲义、把一页 PPT 展开讲透时触发。默认在豆包/Agent 内直接运行（不需要 API Key），也可外接 OpenAI、DeepSeek、豆包等 OpenAI 兼容模型批量生成。
---

# PPT 精读教练（ppt-deep-tutor）

把一份课件（一页 PPT、一个 PDF、一套多文件讲义……）变成**零基础学生一次学透的复习材料**。

**核心信念**：课件是提纲，不是教材。学生卡住的地方，往往不是那行字，而是那行字**省略掉的前提、没解释的术语、没画出来的关系**。你的工作是把这些补上，并且按材料的分量、形态换不同的讲法。

---

## 0. 先确认跑哪种模式（默认「模式 A」）

两条运行路线，**在豆包/Agent 会话里默认走 A，不要一上来就要 API Key**：

| 模式 | 适用 | 谁写讲解内容 | 要跑的命令 |
| --- | --- | --- | --- |
| **A. 内嵌直连（默认）** | 在豆包、Claude Code、任意 Agent 会话里，模型自己就是那个「会讲课的模型」 | **你自己**——读完 `units.json` 后按 schema 手写 `lesson.json` | `extract_any.py` + `render.py` + `export_docx.py` |
| **B. 外接模型 API** | 批量无人值守、想封装成命令行工具 / 接到 GitHub Action | `runtime/tutor.py build` 调 OpenAI 兼容接口 | 需要 `OPENAI_API_KEY` / `DEEPSEEK_API_KEY` / `ARK_API_KEY`（豆包） |

模式 A 是它在豆包里的主场：不烧 API 额度，讲解质量由你自己把控，而且你本身能看图片，不需要 OCR 兜底。

路径约定：下文命令里的 `SKILL/` 指本 skill 目录（`SKILL.md` 所在目录），以实际 `Read` 到的位置为准。
产出目录放到**用户项目目录**下按主题命名（如 `<项目>/ch4-边际分析/`），不要写进 skill 目录。

```bash
pip install -r requirements.txt        # pptx/pdf/docx/xlsx/html 抽取 + 图片处理
pip install python-docx playwright     # 出 Word 版、截图渲染（只在需要 docx 时）
```

---

## 1. 先判场景：五条路线，别用一套讲法打天下

进工作流之前，先看材料是什么（`runtime/router.py` 会按规则自动判，也可由用户指定）：

| 场景 `scenario` | 触发条件 | 讲法 | 图 | 追加提示词 |
| --- | --- | --- | --- | --- |
| `single_slide` 单页精讲 | 单页 PPT / 单张图 / 单页 PDF | 把这一页讲透：概念边界、易混对比、类比、延伸一步 | 优先 `compare` / `matrix` / `curve` | `prompts/short.md` |
| `focused_short` 短内容聚焦 | ≤ 900 字、单个主题 | 概念辨析 + 形象化 + 联想 + 适当延伸 | `compare` / `matrix` | `prompts/short.md` |
| `single_doc` 单文件精读 | 一个文件，单元数 2–14 | 逐单元讲清，标注 `priority` 与 `key_points` | 按单元内容选型 | — |
| `big_doc` 长文档 | 单文件 ≥ 15 单元或 ≥ 12000 字 | **先总览 + 思维导图**，再逐节；给必背/基础/延伸三张清单 | 总览 `mindmap` | `prompts/course.md`（总览） |
| `course_pack` 一套课件 | ≥ 2 个文件 | 跨文件合并主题：全局思维导图 + 学习依赖顺序 + 三张清单，再逐单元 | 总览 `mindmap` | `prompts/course.md`（总览） |

判不出来时问一句；用户已指定就听用户的。
**要点**：`mindmap` 只用于总览（长文档 / 多文件），单页的 `diagram` 不用 mindmap。

---

## 2. 输入与文件格式

| 输入 | 处理 |
| --- | --- |
| `.pptx` `.pdf` `.docx` `.xlsx` `.html` `.txt` `.md` | `python scripts/extract_any.py <文件...> -o out/` → 统一 `units.json`（可一次传多个文件） |
| `.png` `.jpg` `.jpeg` `.webp` `.bmp` | 同上；单元会带 `needs_vision: true`，进入第 3 步 |
| 逐页文字 / 截图 | 直接作为 `raw_points` 的依据；截图看不清的地方不编，写明“原页是图片” |

**前提假设**：读者只见过这份材料、零基础、目标期末考 → 陌生术语必解释，公式必给最小算例，结论必说清成立条件。

---

## 3. 模型能力与识图补全（纯文本模型读不了图）

先看能力表，再决定用哪条路：

```bash
python runtime/tutor.py doctor --provider deepseek --model deepseek-chat --need-vision
```

- `runtime/models.py` 内置能力表（vision / json_mode / 上下文长度），规则匹配，未知模型按保守处理并提示；
- 含图单元（含扫描版 PDF 页）三条补全路线：**① `--vision-model` 视觉模型**（可与主模型不同家，如主模型 deepseek、读图用 gpt-4o-mini）→ **② 本地 OCR**（rapidocr-onnxruntime → pytesseract → tesseract `chi_sim`）→ **③ 明确失败并告警**（`--vision-backend none`，绝不假装读到图）；
- 详细方案与 GitHub 项目（PaddleOCR / RapidOCR / MinerU / markitdown / tesseract）见 `adapters/vision-ocr.md`。

**模式 A 下这步通常可跳过**：你本身能读图，直接 `Read` 打开看图即可；只有图片糊、字太小才转 OCR 交叉核对，并在讲义里标“可能有误差”。

---

## 4. 工作流（逐单元闭环）

```
Step 0  抽取      scripts/extract_any.py（多格式、多文件 → units.json）
Step 1  判场景    runtime/router.py → scenario + strategy（讲法 / 图偏好 / 是否要导图）
Step 2  识图补全  （模式 A：Read 看图；模式 B：models.profile 选视觉模型或本地 OCR）
Step 3  开篇+总览  intro（学什么 / 承接哪份材料 / 先修 / 目标）必写；
                  big_doc / course_pack 再加 overview + mindmap + must_know / basic_knowledge / extend
Step 4  逐单元    一次产出一个 slide JSON（schema 见 prompts/system.md；短内容追加 short.md；
                  原页带例题/习题则同时产 problems，规则见 prompts/solve.md）
Step 5  校验      schema.validate_slide；不通过 → 带错误清单重试 1 次 → 仍失败跳过并告知
Step 6  渲染      runtime/render.py → 单文件 HTML（手机优先、暗色、折叠自测、反馈按钮、答疑区）
Step 7  修订      revise（按学生观感改单页）/ ask（追问：锚→差→正）→ 写回 lesson.json 并重渲染
Step 8  出 Word   scripts/export_docx.py → 带配图的可编辑 .docx（图由 diagrams.py 渲成 PNG 嵌入）
```

**为什么一单元一调用**：一次生成整章，每单元都缩水成“正确的废话”。一单元一个 JSON 还能校验、重试、断点续跑、定点修订。

**模式 A 最小命令序列**（跑完即可交付）：

```bash
cd <项目>/<主题>/
python SKILL/scripts/extract_any.py 课件.pdf -o out/       # ① 抽取
# ② 自己读 out/units.json（含图就 Read 原图），按 §5 写 lesson.json
python SKILL/runtime/render.py lesson.json -o index.html   # ③ HTML
python SKILL/scripts/export_docx.py lesson.json            # ④ Word（自动出图）
```

写 `lesson.json` 前先 `Read` 一下 `runtime/schema.py` 与 `prompts/system.md` 对齐字段；
`examples/农业技术经济学-ch2/lesson.json` 是可直接跑的完整样例，照它的结构改最快。

---

## 5. 每个单元必须交付什么

| 字段 | 内容 | 要求 |
| --- | --- | --- |
| `intro` | **开篇导读**（整份材料一个，不逐页） | `topic`（学什么/解决哪类问题）、`bridge`（承接哪份材料，独立就明说）、`prerequisites`（3–4 条先修）、`outcomes`（2–4 条可检验的能力） |
| `priority` | 这页在期末的分量 | `核心必考` / `基础概念` / `延伸了解` |
| `key_points` | **重点**：会背就能拿分的话 | 1–4 条，每条 ≤ 40 字 |
| `foundations` | **基础**：读它之前应先会的 | 0–3 条，每条 ≤ 30 字（与 key_points 严格区分） |
| `core_sentence` | 一句话主旨 | ≤ 60 字，不是标题复述 |
| `terms` | 术语卡 2–5 个 | `plain`（白话+类比）/ `formal`（规范定义）/ `why`（为何在此出现） |
| `layers.concept` | 概念层 | 是什么、组成、怎么算、怎么分类 |
| `layers.relation` | 关系层 | 谁影响谁、因果链、条件与对比、与前后页接口 |
| `layers.deep` | 深入层 | 为什么成立、一步推导/最小算例、边界与反例、考试陷阱 |
| `diagram` | 一张图 | 9 种图型之一（`flow/cycle/compare/tree/curve/matrix/mindmap/pie/bar`），画关系不画装饰 |
| `misconceptions` | 易错点 2–4 | 「错误想法 → 正确理解」 |
| `exam` | 考法 1–3 | 只说怎么考 |
| `quiz` | 自测 2–3 | 至少 1 题考关系/应用/计算；选择题 `answer` = 某 `options` 原文 |
| `problems` | **课件原题的精解**（有题就必填） | 每题：`no`/`prompt`/`given`/`ask`/`steps[]`/`answer`/`check`/`trap`；规则见 §6.5 |
| `summary` | 带走三句话 | 是什么 / 怎么串 / 怎么考 |

总览还带：`overview.mindmap`（仅长文档/多文件）、`must_know`、`basic_knowledge`、`extend`、`prerequisites`、`roadmap`。

**即用即释**：正文里任何术语、英文缩写、公式，第一次出现时用 `{{术语|解释}}` 把它钉在同一句里，渲染成「术语（解释）」；解释 ≤ 60 字、只解释一次。`terms` 仍是可单独背的完整词条，二者分工不同。写法与文风细则见 `prompts/style.md`。

**三层不重复的检验**：把 `relation` 里的因果词删掉还能读通 → 它只是把 `concept` 换了说法 → 重写。

---

## 6. 制图规则（摘要，完整版 `prompts/diagram.md`）

- 选型：步骤→`flow`；反馈闭环→`cycle`；两者对比→`compare`；分类层级→`tree`；随变量变化的曲线→`curve`；两维四格→`matrix`；占比构成→`pie`（环形饼，百分比自动算）；同口径量级对比→`bar`（横向条）；整套材料的全局地图→`mindmap`（只在 `overview.mindmap`）。
- **图型要分工**：一份长讲义至少出现三种图型，但每张都由内容决定。构成用 `pie`、量级对比用 `bar`、随变量变化用 `curve`，不要 12 页都用 `flow`。
- 一页只一张图；标签必须短（label ≤ 12 字）；曲线两条量级差大时小的走右轴（`axis:"right"` + `y2_range`）。
- **图形要补文字看不到的结构**（分叉、回环、对照、形状、象限），不是把文字卡片重排。
- 数值来自原页或标注“示意”；**绝不手写 SVG/HTML 塞字段**，统一由 `runtime/diagrams.py` 渲染（离线、360 宽、无外链）。

---

## 6.5 课件里的题：逐题精解（`problems`）

**只要原页出现「例 4—1 / 例题 / 习题 / 练习 / 思考题」或「一组数字 + 一个设问」，就在该单元的 `problems` 里逐题解出来。** 有答案没过程的题最该补——学生缺的正是过程。

完整规范见 `prompts/solve.md`，六步闭环：

1. **认题**：判断属于哪类题型，决定用哪条均衡条件（单要素最佳投入 / 三阶段区间 / 两要素成本最低 / 两要素利润最大 / 一要素两产品最大收益）。
2. **摆条件**：函数式、价格、总量约束、目标产量，全部进 `given`；设问进 `ask`。
3. **选公式**：先写均衡条件本身，并说清它从哪来（利润求导、成本最小、边际收益均等）。
4. **分步算**：一步一算式，中间结果写出来；二次方程的两个根要取舍并说明理由。
5. **定论**：回代求出题目问的每一个量，带单位。
6. **验算 + 经济含义**：均衡条件两边是否相等、是否落在合理区间。

硬规则（违反了就是错答案）：

- **自己算一遍**，不抄教材/老师的答案；每个数复核，`check` 里写出验算等式。
- 单要素题解完**必须**校验落在 (x_APmax, x_TPmax) 这个第二阶段内。
- 两要素/两产品题的均衡条件只给一个方程，**另一个方程来自产量约束或总量守恒**，必须显式写出来。
- 两产品题的条件是**交叉**的：P_y1·MP_xy1 = P_y2·MP_xy2，价格别写反（最常见的错）。
- **教材算错或标签写反，不能跟着抄**：保留正确推导，在 `errata` 里写明「教材写 X，按条件应为 Y」，`answer` 给正确值。
- 题干缺价格/缺约束时，在 `trap` 或 `check` 里注明「需补充 P_y 才能定最优产量」，不编数字。

产物位置：HTML 会在该单元的三层讲解与配图之后出现「例题与习题精解」卡片；Word 同一顺序，答案加粗、验算与易错缩进。`schema.validate_problems` 会卡住没有 `steps` 或没有 `answer` 的题。

---

## 7. 学生反馈 → 定向修改（revise）

输出之后**主动问一句观感**（HTML 里每页下方就有按钮，并带“复制反馈”框）。收到反馈后：

- **模式 A**：直接改 `lesson.json` 中那一页的相应字段（改法见 `prompts/revise.md`），重跑 `render.py` 与 `export_docx.py`，并列出“变更字段”。
- **模式 B**：

```bash
python runtime/tutor.py revise out/lesson.json --slide 2 --feedback "太浅了" --provider deepseek
```

- 只改被点名的单元，其余原样保留；`prompts/revise.md` 给了「太浅/太多/偏题/图看不懂/想要例子/题太少」各自的改法；
- 不联网时：让用户把 `lesson.json` 那一页贴给模型，附上反馈与 `prompts/revise.md`，拿回新 JSON 替换即可。

---

## 8. 学生追问（ask）：记忆联想式答疑

```bash
python runtime/tutor.py ask out/lesson.json --q "边际产量一直降，为什么总产量还在涨？" --slide 2 --provider deepseek
```

`prompts/ask.md` 的三步法：
1. **锚**：从学生经历过的事（排队、吃饭、倒水）或学过的概念里找一个最像的；
2. **差**：紧跟一句“但不一样的是……”，点出关键差别，防止类比误导；
3. **正**：回到规范定义/公式/条件，落到他问的那个点。
结果写入 `lesson.json` 的 `qa` 并重渲染出“答疑记录”区（可带一张图），不是一次性聊天。

模式 A 同理：把答案写进 `qa` 数组再重渲染，追问就沉淀成可复习的材料。

---

## 9. 没有代码环境时：对话内 Markdown 版式

直接按下面模板逐单元输出（无 `<details>` 就写“答案见下”）：

```markdown
### 第 N 页 · <标题> ｜ 优先级：核心必考
> **一句话**：<core_sentence>
> **必背**：① … ② … ｜ **先修**：…

**先看懂词**
| 词 | 白话（+类比） | 规范说法 | 在这页干嘛 |

**① 概念层** …  **② 关系层** …  **③ 深入层** …

**看图**：<按 diagram spec 渲染，或 mermaid / SVG>

**容易踩的坑** → **会怎么考** → **自测（2–3 题，附答案解析）** → **带走三句话**
```

---

## 10. 质量门槛与反模式

**门槛**：一页 JSON 中文 1200–2000 字；`validate_slide` 零错误；每个术语当页解释；公式有最小算例且算对；图 spec 合法；选择题答案在选项里；`priority/key_points/foundations` 分清重点与基础。

**反模式**：
1. 用术语解释术语（要先用“多投一份，多收多少”这类白话，再给规范定义）。
2. `relation` 只是 `concept` 换个说法，没有方向、条件、对比。
3. 图是“标题 + 等大卡片”堆叠，没有连线、分叉或反馈。
4. 编造原页没有的数字、文献、人名；或假装看见图里的内容（没有视觉模型/OCR 就明说读不到）。
5. 一页 4000 字灌水，或 300 字敷衍；长文档却不给思维导图与重点分层。
6. 自测答案与解析矛盾，或 `answer` 不在 `options` 里。
7. 收到“太多了”却只是把话改短、没删重复信息。
8. 课件上有题，却只在正文里提一句「例如」，不给 `problems` 逐题精解。
9. 照抄教材答案不验算，把教材的笔误、标错的标签一起抄下去。
10. 全篇一个腔调：「不是…而是…」「值得注意的是」「具有重要意义」「由此可见」满页跑；整份材料 12 页都是 `flow` 图。
11. 术语只丢缩写不给中文，公式只摆式子不说符号含义，解释堆到 `terms` 里而正文照旧看不懂。

---

## 11. 仓库文件与命令

```
ppt-deep-tutor/
├── SKILL.md                      # 本文件
├── prompts/
│   ├── system.md                 # 逐单元讲解系统提示词 + slide schema（含追问三步法）
│   ├── diagram.md                # 制图规范（9 种图型、字数上限、双轴、饼图/条形图约束）
│   ├── style.md                  # 文风与排版规范（客观冷静、去 AI 腔、即用即释、学术版式）
│   ├── short.md                  # 单页/短内容：概念辨析 + 类比 + 联想 + 延伸
│   ├── course.md                 # 总览 + 思维导图 + 必背/基础/延伸清单
│   ├── revise.md                 # 按反馈定向修改
│   ├── ask.md                    # 追问答疑（锚→差→正）
│   └── solve.md                  # 课件原题逐题精解（已知/求/步骤/验算/易错/勘误）
├── scripts/
│   ├── extract_any.py            # 多格式统一抽取（pptx/pdf/docx/xlsx/html/txt/图片）
│   ├── extract_pptx.py           # pptx 专用（保留，可单独用）
│   └── export_docx.py            # lesson.json → 带配图 Word（三级降级：Playwright/cairosvg/rsvg）
├── runtime/
│   ├── tutor.py                  # CLI：extract/doctor/build/revise/ask/render/selfcheck
│   ├── providers.py              # OpenAI / DeepSeek / 豆包（标准库 urllib）
│   ├── models.py                 # 模型能力表（vision/json/ctx）
│   ├── vision.py                 # 视觉模型 + 本地 OCR 链 + PDF 页渲染
│   ├── router.py                 # 场景判定与策略
│   ├── diagrams.py               # 9 种图型 → 离线 SVG
│   ├── render.py                 # lesson.json → 单文件 HTML（学术版式、三套配色、导读、反馈、答疑）
│   └── schema.py                 # 轻量校验
├── adapters/                     # openai.md / deepseek.md / doubao.md / vision-ocr.md
├── examples/                     # 完整样例（lesson.json + demo.html）
└── tests/                        # unittest（不联网；含 diagram/render/problems/gloss/intro）
```

```bash
pip install -r requirements.txt
python runtime/tutor.py doctor  --provider deepseek --model deepseek-chat --need-vision
python runtime/tutor.py build   课件.pptx 讲义.pdf --provider deepseek -o out/x
python runtime/tutor.py build   单页截图.png --provider openai --vision-model gpt-4o-mini -o out/x
python runtime/tutor.py revise  out/x/lesson.json --slide 2 --feedback "太多了" --provider deepseek
python runtime/tutor.py ask     out/x/lesson.json --q "为什么…" --provider deepseek
python runtime/tutor.py selfcheck
python scripts/export_docx.py   out/x/lesson.json -o out/x/讲义.docx
```

**失败降级**：模型输出非法 JSON/缺字段 → 带错误清单重试 1 次 → 仍失败存 `out/failed/` 跳过该单元、继续其余；单页配图坏了只在该页显示提示；识图失败会列在告警里，不编内容。

---

## 12. 交付前自检（模式 A 必过）

1. `runtime/selfcheck` 跑通；`lesson.json` 过 `schema.validate_lesson` 零错误。
2. HTML 打开看：每单元都有核心句、术语表、三层、图、自测；手机不错位；暗色可读。
3. Word 打开看：图片没空白/截断；表格没串行；术语表字号正常。
4. 数字与图表能回指原课件；标“示意”的地方确实是示意。
5. 课件里的题号一个不缺：每个带「例/习题/练习/思考题」的原页都有对应 `problems`，答案能用 `check` 的等式复现。
6. 与教材原解不一致处已写进 `errata`，没有改数字去迎合教材。
6.5 开篇有 `intro`：说清了学什么、接哪份材料、先修、学完能做什么；术语/缩写/公式在出现处有解释（`{{}}` 标记渲染成括号释义，不残留花括号）。
6.6 配色按钮可用：纸白 / 墨黑 / 米黄三套都能读，切换后刷新仍记住；打印时回到纸白。
6.7 通读一遍正文，删掉「不是…而是…」「值得注意的是」「具有重要意义」一类腔调。
7. 交付时同时给 HTML + Word 两条链接，并问一句“哪一页要再深/再浅”。
