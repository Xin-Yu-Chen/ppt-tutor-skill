#!/usr/bin/env python3
"""ppt-tutor 命令行入口：抽取 → 判场景 → 逐单元生成 → 校验 → 渲染；支持修订与答疑。

常用：
    python runtime/tutor.py doctor  --provider deepseek --model deepseek-chat
    python runtime/tutor.py extract 课件.pptx 讲义.pdf -o out/x
    python runtime/tutor.py build   课件.pptx --provider deepseek -o out/x
    python runtime/tutor.py build   第一章.pdf 第二章.pdf 第三章.pdf --provider doubao -o out/x
    python runtime/tutor.py build   截图.png --provider openai --vision-model gpt-4o-mini -o out/x
    python runtime/tutor.py revise  out/x/lesson.json --slide 2 --feedback "太浅了" --provider deepseek
    python runtime/tutor.py ask     out/x/lesson.json --q "边际产量和平均产量啥关系" --provider deepseek
    python runtime/tutor.py render  out/x/lesson.json -o out/x/index.html
    python runtime/tutor.py selfcheck
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RUNTIME = Path(__file__).resolve().parent
ROOT = RUNTIME.parent
sys.path.insert(0, str(RUNTIME))
sys.path.insert(0, str(ROOT / "scripts"))

import models  # noqa: E402
import providers  # noqa: E402
import render as render_mod  # noqa: E402
import router  # noqa: E402
import vision  # noqa: E402
from schema import validate_slide  # noqa: E402


# ---------------------------------------------------------------- 工具函数

def read_prompt(name: str) -> str:
    p = ROOT / "prompts" / name
    if not p.exists():
        p = Path(__file__).resolve().parent.parent / "prompts" / name
    return p.read_text(encoding="utf-8")


def build_system(*extra: str) -> str:
    parts = [read_prompt("system.md"), read_prompt("diagram.md")]
    for e in extra:
        if e:
            parts.append(read_prompt(e))
    return "\n\n---\n\n".join(parts)


def parse_json_reply(text: str):
    """从模型回复里抠出 JSON 对象，容忍 ```json 围栏与前后废话。"""
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```\s*$", "", t)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        start, end = t.find("{"), t.rfind("}")
        if start >= 0 and end > start:
            return json.loads(t[start:end + 1])
        raise


def pick_units(units: list[dict], spec: str) -> list[dict]:
    if not spec:
        return units
    want: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            want.update(range(int(a), int(b) + 1))
        elif part:
            want.add(int(part))
    return [u for u in units if u["index"] in want]


def unit_digest(u: dict, max_chars: int = 6000) -> str:
    lines = [f"【第 {u['index']} 单元】{u['title']}（来源：{u['source']}）"]
    body = "\n".join(f"- {t}" for t in u["texts"])
    if u["tables"]:
        body += "\n表格：\n" + "\n".join(f"- {t}" for t in u["tables"])
    if u.get("notes"):
        body += f"\n备注：{u['notes']}"
    if u.get("vision_method"):
        body += f"\n（图片已由 {u['vision_method']} 转成文字，可能有误差）"
    lines.append(body[:max_chars])
    return "\n".join(lines)


def _client_factory(a):
    def client(messages, *, json_mode="auto", temperature=None, max_tokens=None, model=None):
        return providers.chat(
            a.provider, messages,
            model=model or a.model, api_key=a.api_key, base_url=a.base_url,
            temperature=a.temperature if temperature is None else temperature,
            max_tokens=max_tokens or a.max_tokens, json_mode=json_mode,
        )
    return client


def _vision_kwargs(a, prof: dict) -> dict:
    """决定用哪个视觉模型读图。"""
    if a.vision_model:
        return {"vision_provider": a.vision_provider or a.provider, "vision_model": a.vision_model,
                "api_key": a.api_key, "base_url": a.base_url}
    if prof["vision"] and a.vision_backend in ("auto", "model"):
        return {"vision_provider": a.provider, "vision_model": a.model or providers.PROVIDERS[a.provider]["model"],
                "api_key": a.api_key, "base_url": a.base_url}
    return {}


def _fill_vision(units: list[dict], a, prof: dict) -> list[str]:
    """把 needs_vision 的单元补成文字；返回告警列表。"""
    warn: list[str] = []
    todo = [u for u in units if u["needs_vision"]]
    if not todo:
        return warn
    backend = a.vision_backend
    if backend == "auto" and not prof["vision"] and not a.vision_model:
        backend = "ocr"  # 纯文本模型：优先本地 OCR，不要空等
    vk = _vision_kwargs(a, prof)
    for u in todo:
        imgs = u.get("images") or []
        if not imgs:
            warn.append(f"第 {u['index']} 单元需要识图但没有导出图片（{u['source']}）")
            continue
        got = vision.read_image(imgs[0], backend=backend, **vk)
        if got["text"]:
            u["texts"].append(got["text"])
            u["tables"] = u["tables"]
            u["char_count"] += len(got["text"])
            u["vision_method"] = got["method"]
            for w in got["warnings"]:
                warn.append(f"第 {u['index']} 单元：{w}")
        else:
            warn.append(f"第 {u['index']} 单元识图失败：{'；'.join(got['warnings'])[:160]}")
    return warn


# ---------------------------------------------------------------- 子命令

def cmd_extract(a) -> int:
    import extract_any
    out = a.out or "extract_out"
    data = extract_any.extract_any(a.files, out, images=not a.no_images)
    m = data["meta"]
    r = router.detect(m["n_files"], m["n_units"], m["total_chars"], [f["kind"] for f in data["files"]])
    print(f"{m['n_files']} 个文件 → {m['n_units']} 个单元，约 {m['total_chars']} 字，需识图 {m['needs_vision']} 个")
    print(f"场景判定：{r['scenario']}（{r['label']}） — {'；'.join(r['reasons'])}")
    print(f"输出：{out}/units.json")
    return 0


def cmd_doctor(a) -> int:
    prof = models.profile(a.provider, a.model or providers.PROVIDERS[a.provider]["model"])
    cfg = providers.PROVIDERS[a.provider]
    print(models.doctor(a.provider, a.model or cfg["model"], need_vision=bool(a.need_vision)))
    for env in cfg["key_env"]:
        import os
        print(f"env {env:<16}: {'已设置' if os.environ.get(env) else '未设置'}")
    print("本地 OCR 后端  :", ", ".join(vision.available_ocr()) or "无（pip install rapidocr-onnxruntime 或装 tesseract）")
    return 0


def _ask_overview(client, system: str, deck_title: str, units: list[dict], want_mindmap: bool) -> dict:
    brief = "\n".join(unit_digest(u, 500) for u in units)[:9000]
    tail = ("请按《总览 + 思维导图》规范输出完整 JSON（必须含 mindmap）。" if want_mindmap
            else '请输出 JSON：{"big_picture":"2-4 句整体逻辑","prerequisites":["先修 2-4 条"],"roadmap":["学习顺序 3-6 条"],'
                 '"must_know":["必背重点 3-8 条"],"basic_knowledge":["基础知识 3-8 条"],"extend":["延伸了解 1-4 条"]}')
    user = f"【课程/章节】{deck_title}\n【材料摘要】\n{brief}\n\n{tail}"
    try:
        obj = parse_json_reply(client([{"role": "system", "content": system},
                                       {"role": "user", "content": user}], json_mode="auto"))
    except Exception:  # noqa: BLE001
        return {}
    if not isinstance(obj, dict):
        return {}
    keep = ("big_picture", "prerequisites", "roadmap", "must_know", "basic_knowledge", "extend", "mindmap")
    out = {k: obj[k] for k in keep if obj.get(k)}
    if want_mindmap and not out.get("mindmap"):
        out["mindmap"] = None
    if not want_mindmap:
        out.pop("mindmap", None)
    return out


def _ask_slide(client, system: str, deck_title: str, route: dict, u: dict, max_retry: int = 1):
    """调模型拿一个单元的对象；返回 (obj|None, errors, raw_text)。"""
    user = (
        f"【课程/章节】{deck_title}\n"
        f"【本次路线】{route['label']}：{route['focus']}（配图偏好：{route['diagram_hint']}）\n"
        f"【本单元位置】第 {u['index']} 单元（来源：{u['source']}）\n"
        f"【原标题】{u['title']}\n"
        f"【原页文字】\n{unit_digest(u)}\n\n"
        "请只输出这一单元对应的 JSON 对象（字段见系统提示词里的 slide 结构），"
        f"不要输出解释、不要用 markdown 代码块包裹。index 必须等于 {u['index']}。"
    )
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    raw = ""
    errs: list[str] = []
    for attempt in range(max_retry + 1):
        raw = client(messages)
        try:
            obj = parse_json_reply(raw)
        except Exception as e:  # noqa: BLE001
            errs, obj = [f"输出不是合法 JSON：{e}"], None
        if obj is not None:
            errs = validate_slide(obj, u["index"])
            if not errs:
                return obj, [], raw
        if attempt < max_retry:
            messages.append({"role": "assistant", "content": raw[:4000]})
            messages.append({"role": "user", "content": "上一版不通过校验，问题如下：\n- " + "\n- ".join(errs[:12]) +
                                 "\n请修正后重新输出完整 JSON 对象，只输出 JSON。"})
    return None, errs, raw


def cmd_build(a) -> int:
    import extract_any
    out = Path(a.out or "tutor_out")
    out.mkdir(parents=True, exist_ok=True)

    data = extract_any.extract_any(a.files, out, images=not a.no_images)
    units, meta, files = data["units"], data["meta"], data["files"]
    route = router.detect(meta["n_files"], meta["n_units"], meta["total_chars"], [f["kind"] for f in files])
    if a.scenario != "auto":
        route = {"scenario": a.scenario, **router.strategy(a.scenario), "reasons": route["reasons"]}
    if a.force_mindmap:
        route["mindmap"] = True
    print(f"场景：{route['scenario']}（{route['label']}）— {'；'.join(route['reasons'])}")

    model_name = a.model or providers.PROVIDERS[a.provider]["model"]
    prof = models.profile(a.provider, model_name)
    print(f"模型：{a.provider}/{model_name}  vision={'是' if prof['vision'] else '否'}  json={prof['json_mode']}  ctx≈{prof['context']}")
    for n in prof["notes"]:
        print("  ·", n)

    warns = _fill_vision(units, a, prof)
    for w in warns:
        print("  !", w)

    chosen = pick_units(units, a.slides)
    if not chosen:
        print("没有选中任何单元，检查 --slides", file=sys.stderr)
        return 2

    client = _client_factory(a)
    extra = [route["prompt"]] if route.get("prompt") else []
    system = build_system(*extra)
    deck_title = a.title or (Path(a.files[0]).stem if len(a.files) == 1 else f"{Path(a.files[0]).stem} 等 {len(a.files)} 份材料")

    lesson = {
        "deck": {"title": deck_title, "course": a.course or "", "sources": [f["name"] for f in files],
                 "scenario": route["scenario"]},
        "route": {"scenario": route["scenario"], "label": route["label"], "reasons": route["reasons"],
                  "focus": route["focus"]},
        "overview": {},
        "slides": [],
        "qa": [],
    }

    if not a.no_overview:
        print("· 生成总览" + (" + 思维导图" if route.get("mindmap") else "") + " …")
        ov_system = system + ("\n\n---\n\n" + read_prompt("course.md") if route.get("mindmap") else "")
        lesson["overview"] = _ask_overview(client, ov_system, deck_title, chosen, bool(route.get("mindmap")))
        if route.get("mindmap") and not lesson["overview"].get("mindmap"):
            print("  ! 总览缺思维导图，稍后可用 revise/重跑补")

    failed_dir = out / "failed"
    errors: list[str] = []
    for i, u in enumerate(chosen, 1):
        print(f"· [{i}/{len(chosen)}] 第 {u['index']} 单元 {u['source']} …", end="", flush=True)
        obj, errs, raw = _ask_slide(client, system, deck_title, route, u)
        if obj is None:
            failed_dir.mkdir(exist_ok=True)
            (failed_dir / f"unit-{u['index']}.txt").write_text(raw, encoding="utf-8")
            errors.append(f"第 {u['index']} 单元失败：{'; '.join(errs[:3])}")
            print(" 失败（原文见 failed/）")
            continue
        obj["source"] = u["source"]
        obj.setdefault("page_title", u["title"])
        lesson["slides"].append(obj)
        (out / "lesson.json").write_text(json.dumps(lesson, ensure_ascii=False, indent=2), encoding="utf-8")
        print(" 完成")

    lesson["slides"].sort(key=lambda x: x.get("index", 0))
    (out / "lesson.json").write_text(json.dumps(lesson, ensure_ascii=False, indent=2), encoding="utf-8")
    html_path = out / "index.html"
    html_path.write_text(render_mod.render_lesson_html(lesson), encoding="utf-8")
    print(f"\n完成：{len(lesson['slides'])}/{len(chosen)} 个单元 → {html_path}")
    for e in errors:
        print("  !", e)
    return 0


def cmd_revise(a) -> int:
    p = Path(a.lesson)
    lesson = json.loads(p.read_text(encoding="utf-8"))
    target = None
    for s in lesson.get("slides", []):
        if str(s.get("index")) == str(a.slide):
            target = s
            break
    if target is None:
        print(f"找不到第 {a.slide} 个单元", file=sys.stderr)
        return 2

    client = _client_factory(a)
    system = build_system("revise.md")
    user = (f"【现有 slide JSON】\n{json.dumps(target, ensure_ascii=False)}\n\n"
            f"【学生反馈】{a.feedback}\n\n请输出修改后的完整 slide JSON，只输出 JSON。")
    raw = client([{"role": "system", "content": system}, {"role": "user", "content": user}])
    try:
        new = parse_json_reply(raw)
    except Exception as e:  # noqa: BLE001
        print(f"模型输出不是合法 JSON：{e}\n{raw[:400]}", file=sys.stderr)
        return 1
    new.setdefault("index", target.get("index"))
    errs = validate_slide(new, target.get("index"))
    if errs:
        print("修改结果未通过校验：\n- " + "\n- ".join(errs[:8]), file=sys.stderr)
        return 1
    for k in ("source",):
        if k in target and k not in new:
            new[k] = target[k]

    changed = [k for k in set(target) | set(new) if target.get(k) != new.get(k)]
    lesson["slides"] = [new if s is target else s for s in lesson["slides"]]
    p.write_text(json.dumps(lesson, ensure_ascii=False, indent=2), encoding="utf-8")
    out_html = p.parent / "index.html"
    out_html.write_text(render_mod.render_lesson_html(lesson), encoding="utf-8")
    print(f"已按反馈修改第 {a.slide} 单元，变更字段：{', '.join(changed) or '（无变化）'}")
    print(f"已更新 {p} 与 {out_html}")
    return 0


def cmd_ask(a) -> int:
    p = Path(a.lesson)
    lesson = json.loads(p.read_text(encoding="utf-8"))
    client = _client_factory(a)
    system = build_system("ask.md")

    ctx = [f"【课程】{lesson.get('deck', {}).get('title', '')}"]
    for s in lesson.get("slides", []):
        line = f"- 第{s.get('index')}单元 {s.get('page_title')}：{s.get('core_sentence')}（术语：{', '.join(t.get('term', '') for t in (s.get('terms') or []))}）"
        ctx.append(line)
    focus = None
    if a.slide:
        for s in lesson.get("slides", []):
            if str(s.get("index")) == str(a.slide):
                focus = s
                break
    if focus:
        ctx.append("\n【学生正在看的单元原文】\n" + json.dumps(
            {k: focus.get(k) for k in ("index", "page_title", "core_sentence", "terms", "layers", "diagram")},
            ensure_ascii=False)[:5000])

    user = "\n".join(ctx) + f"\n\n【学生的问题】{a.q}\n\n请按答疑规范只输出 JSON。"
    raw = client([{"role": "system", "content": system}, {"role": "user", "content": user}], json_mode="off")
    try:
        obj = parse_json_reply(raw)
    except Exception as e:  # noqa: BLE001
        print(f"模型输出不是合法 JSON：{e}\n{raw[:400]}", file=sys.stderr)
        return 1
    if not isinstance(obj, dict) or not obj.get("answer"):
        print("回答缺少 answer 字段", file=sys.stderr)
        return 1
    if obj.get("diagram"):
        try:
            import diagrams
            diagrams.validate(obj["diagram"])
        except Exception:
            obj.pop("diagram", None)
    item = {"q": a.q, "answer": obj["answer"]}
    for k in ("analogy", "diagram", "followup"):
        if obj.get(k):
            item[k] = obj[k]
    lesson.setdefault("qa", []).append(item)
    p.write_text(json.dumps(lesson, ensure_ascii=False, indent=2), encoding="utf-8")
    out_html = p.parent / "index.html"
    out_html.write_text(render_mod.render_lesson_html(lesson), encoding="utf-8")
    print("答：" + str(obj["answer"]))
    if obj.get("analogy"):
        print("比方：" + str(obj["analogy"]))
    print(f"\n已记入答疑并更新 {out_html}")
    return 0


def cmd_render(a) -> int:
    src = Path(a.lesson)
    lesson = json.loads(src.read_text(encoding="utf-8"))
    out = Path(a.out) if a.out else src.with_suffix(".html")
    out.write_text(render_mod.render_lesson_html(lesson), encoding="utf-8")
    print(f"已生成 {out}")
    return 0


def cmd_selfcheck(_a) -> int:
    """不联网自检：模块可导入、示例 lesson 合法、7 种图型都能渲染。"""
    import diagrams
    ok = True
    examples = sorted((ROOT / "examples").glob("*/lesson.json"))
    if not examples:
        print("! 没有找到示例 lesson.json")
        ok = False
    for ex in examples:
        lesson = json.loads(ex.read_text(encoding="utf-8"))
        for s in lesson["slides"]:
            errs = validate_slide(s)
            if errs:
                ok = False
                print("! 示例校验失败:", errs[:3])
        html_text = render_mod.render_lesson_html(lesson)
        if "<svg" not in html_text:
            ok = False
            print("! 示例 HTML 未包含 SVG")
        print(f"示例 OK：{ex.name}（{len(html_text)} 字符）")

    samples = {
        "flow": {"type": "flow", "title": "t", "nodes": [{"label": "一", "detail": "说明"}, {"label": "二"}]},
        "cycle": {"type": "cycle", "title": "t", "nodes": [{"label": "一"}, {"label": "二"}, {"label": "三"}]},
        "compare": {"type": "compare", "title": "t", "columns": [{"title": "A", "rows": ["x"]}, {"title": "B", "rows": ["y"]}]},
        "tree": {"type": "tree", "title": "t", "root": "根", "groups": [{"label": "组", "items": ["条目一", "条目二"]}]},
        "curve": {"type": "curve", "title": "t", "series": [{"name": "s", "points": [[0, 0], [1, 1]]}]},
        "matrix": {"type": "matrix", "title": "t", "cells": [{"label": "a"}, {"label": "b"}, {"label": "c"}, {"label": "d"}]},
        "mindmap": {"type": "mindmap", "title": "t", "root": "根", "groups": [{"label": "支", "items": ["要点"]}, {"label": "支2", "items": ["要点"]}]},
        "pie": {"type": "pie", "title": "t", "center": ["合计", "100"], "items": [{"label": "甲", "value": 60}, {"label": "乙", "value": 40}]},
        "bar": {"type": "bar", "title": "t", "unit": "%", "max": 100, "items": [{"label": "甲", "value": 60}, {"label": "乙", "value": 40}]},
    }
    for t, spec in samples.items():
        svg = diagrams.render(spec)
        if not svg.startswith("<svg") or "</svg>" not in svg:
            ok = False
            print(f"! 图型 {t} 渲染异常")
    print("图型渲染 OK：", ", ".join(samples))
    print("OCR 后端：", ", ".join(vision.available_ocr()) or "无")
    print("SELFCHECK", "PASS" if ok else "FAIL")
    return 0 if ok else 1


# ---------------------------------------------------------------- 入口

def _add_llm_args(p, required_provider=True):
    p.add_argument("--provider", required=required_provider, choices=list(providers.PROVIDERS))
    p.add_argument("--model", default=None)
    p.add_argument("--api-key", default=None)
    p.add_argument("--base-url", default=None)
    p.add_argument("--temperature", type=float, default=0.3)
    p.add_argument("--max-tokens", type=int, default=4096)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="tutor", description="PPT/PDF/文档 精读学习页生成器（OpenAI / DeepSeek / 豆包）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("extract", help="只抽取（支持 pptx/pdf/docx/xlsx/html/txt/图片，可多文件）")
    e.add_argument("files", nargs="+")
    e.add_argument("-o", "--out", default="")
    e.add_argument("--no-images", action="store_true")
    e.set_defaults(fn=cmd_extract)

    d = sub.add_parser("doctor", help="看模型能力（视觉/JSON/上下文）与本地 OCR 状态")
    _add_llm_args(d, required_provider=True)
    d.add_argument("--need-vision", action="store_true", help="按“本次含图片”给出建议")
    d.set_defaults(fn=cmd_doctor)

    b = sub.add_parser("build", help="抽取 + 判场景 + 生成学习页")
    b.add_argument("files", nargs="+")
    _add_llm_args(b, required_provider=True)
    b.add_argument("-o", "--out", default="")
    b.add_argument("--slides", default="", help='只处理指定单元，如 "1,3-5"')
    b.add_argument("--scenario", default="auto", choices=["auto", *router.SCENARIOS])
    b.add_argument("--title", default="")
    b.add_argument("--course", default="")
    b.add_argument("--no-overview", action="store_true")
    b.add_argument("--no-images", action="store_true")
    b.add_argument("--force-mindmap", action="store_true")
    b.add_argument("--vision-model", default=None, help="用这个视觉模型读图（可与主模型不同）")
    b.add_argument("--vision-provider", default=None, choices=list(providers.PROVIDERS))
    b.add_argument("--vision-backend", default="auto", choices=["auto", "model", "ocr", "none"])
    b.set_defaults(fn=cmd_build)

    r = sub.add_parser("revise", help="按学生反馈修改某一单元并重新渲染")
    r.add_argument("lesson")
    r.add_argument("--slide", required=True, help="要修改的单元序号")
    r.add_argument("--feedback", required=True, help='学生原话，如 "太浅了" / "太多了"')
    _add_llm_args(r, required_provider=True)
    r.set_defaults(fn=cmd_revise)

    q = sub.add_parser("ask", help="就某页提问（锚→差→正 的记忆联想式答疑），记入 qa 并重新渲染")
    q.add_argument("lesson")
    q.add_argument("--q", required=True)
    q.add_argument("--slide", default="")
    _add_llm_args(q, required_provider=True)
    q.set_defaults(fn=cmd_ask)

    rr = sub.add_parser("render", help="把已有 lesson.json 渲染成 HTML")
    rr.add_argument("lesson")
    rr.add_argument("-o", "--out", default="")
    rr.set_defaults(fn=cmd_render)

    sc = sub.add_parser("selfcheck", help="离线自检")
    sc.set_defaults(fn=cmd_selfcheck)

    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())