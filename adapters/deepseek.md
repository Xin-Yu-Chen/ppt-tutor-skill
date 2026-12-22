# 接入 DeepSeek

DeepSeek 完全兼容 OpenAI 的 `/chat/completions`，且中文解释质量好、价格低，是本项目**默认推荐**的批量后端。

## 方式 A：全自动 CLI

```bash
pip install -r requirements.txt
export DEEPSEEK_API_KEY=sk-...
python runtime/tutor.py build 期末课件.pptx --provider deepseek -o out/课件名
open out/课件名/index.html
```

默认模型 `deepseek-chat`。常用参数：

| 参数 | 作用 | 建议 |
| --- | --- | --- |
| `--slides 3-8` | 只讲某几页 | 第一次先跑 2 页看效果 |
| `--temperature 0.3` | 创意程度 | 0.2–0.4，太高 JSON 容易抖 |
| `--max-tokens 4096` | 单页上限 | 一般 3000 够；内容多时可调 6000 |
| `--no-overview` | 不生成总览 | 只补几页时用 |

接口地址是 `https://api.deepseek.com`（`runtime/providers.py` 已内置），JSON 模式会自动尝试 `response_format=json_object`，失败时退回普通模式。

> 不建议把 `deepseek-reasoner` 直接用于 JSON 模式：它默认不支持 `response_format`，且输出更长、成本更高；若要用，改成 `--model deepseek-reasoner` 并让自动降级生效即可（会更慢）。

## 方式 B：网页/App 对话式

1. 打开 chat.deepseek.com，把 `prompts/system.md` 全文粘贴，发一句「这是你的工作说明，回复『收到』」。
2. 本地抽取 PPT 后，把 `out/slides.md` 某几页的文本粘进去（一次一页，别整章塞）。
3. 收到 JSON 后，若想看图：
   - 把 `diagram` 字段丢给任意会跑 Python 的地方执行：
     ```bash
     python -c "import json,diagrams,sys; print(diagrams.render(json.loads(sys.argv[1])))" '{...diagram JSON...}'
     ```
     得到 SVG 后存成 `.svg` 用浏览器打开；
   - 或直接在对话里把 JSON 转述成 mermaid（会损失一点排版，但结构不变）。

## 排错

- `HTTP 400: ... response_format ...` → `json_mode` 已自动重试，不需要处理；若仍报错检查 `max_tokens` 是否超过模型上限。
- 返回 `content` 为空或带 ```json 围栏 → `parse_json_reply` 会自动剥离，无需干预。
- 429 / 余额不足 → 看终端错误体；脚本会跳过失败页继续，最后汇总。

## 读图与追问（v0.2）

`deepseek-chat` 是纯文本模型，看不到扫描页/截图里的字，项目会自动走本地 OCR：

```bash
python runtime/tutor.py doctor --provider deepseek --model deepseek-chat --need-vision   # 看能力表与建议
python runtime/tutor.py build 扫描讲义.pdf --provider deepseek -o out/x                  # 自动 OCR（无则告警）
python runtime/tutor.py build 扫描讲义.pdf --provider deepseek --vision-model gpt-4o-mini -o out/x  # 交给视觉模型读图
python runtime/tutor.py revise out/x/lesson.json --slide 2 --feedback "太浅了" --provider deepseek
python runtime/tutor.py ask    out/x/lesson.json --q "为什么…" --provider deepseek
```

`deepseek-reasoner` 不支持 `response_format`，`models.py` 会自动关闭 JSON 模式（更慢但能用）。
