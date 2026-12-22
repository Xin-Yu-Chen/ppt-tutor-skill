"""轻量校验：不依赖 jsonschema，对模型输出的 lesson JSON 做结构与内容体检。"""

from __future__ import annotations

import re

from diagrams import validate as validate_diagram

LAYERS = ("concept", "relation", "deep")
PRIORITIES = ("核心必考", "基础概念", "延伸了解")


def _is_text(v) -> bool:
    return isinstance(v, str) and bool(v.strip())


GLOSS = re.compile(r"\{\{(.+?)\|(.+?)\}\}")


def _gloss_errors(text, where: str) -> list[str]:
    """{{术语|解释}} 必须成对、两个字段都非空、解释 <= 60 字。"""
    errs: list[str] = []
    raw = str(text or "")
    if raw.count("{{") != raw.count("}}") or raw.count("{{") != len(GLOSS.findall(raw)):
        errs.append(f"{where}: 即用即释标记 {{术语|解释}} 不成对")
    for term, note in GLOSS.findall(raw):
        if not term.strip() or not note.strip():
            errs.append(f"{where}: {{}} 里术语与解释都不能为空")
        elif len(note.strip()) > 60:
            errs.append(f"{where}: 「{term}」的解释超过 60 字，请压缩")
    return errs


def _walk_text(node, where: str) -> list[str]:
    errs: list[str] = []
    if isinstance(node, str):
        errs.extend(_gloss_errors(node, where))
    elif isinstance(node, dict):
        for k, v in node.items():
            errs.extend(_walk_text(v, f"{where}.{k}"))
    elif isinstance(node, (list, tuple)):
        for i, v in enumerate(node):
            errs.extend(_walk_text(v, f"{where}[{i}]"))
    return errs


def validate_intro(intro) -> list[str]:
    if intro is None:
        return []
    if not isinstance(intro, dict):
        return ["intro 必须是对象"]
    errs: list[str] = []
    if not _is_text(intro.get("topic")):
        errs.append("intro.topic 必填：开头要说清这份材料学什么")
    for k in ("bridge",):
        if intro.get(k) is not None and not _is_text(intro.get(k)):
            errs.append(f"intro.{k} 必须是字符串")
    for k in ("prerequisites", "outcomes"):
        v = intro.get(k)
        if v is not None and (not isinstance(v, list) or not all(_is_text(x) for x in v)):
            errs.append(f"intro.{k} 必须是字符串数组")
    if not (intro.get("prerequisites") or intro.get("bridge")):
        errs.append("intro 至少给出 prerequisites（需先掌握什么）或 bridge（与哪份材料承接）之一")
    return errs


def validate_problems(problems, where: str = "problems") -> list[str]:
    """课件里的例题/习题：必须带题干、分步、答案；每步都要有算式和理由。"""
    errs: list[str] = []
    if not isinstance(problems, list):
        return [f"{where}: problems 必须是数组"]
    for i, p in enumerate(problems):
        tag = f"{where}.problems[{i}]"
        if not isinstance(p, dict):
            errs.append(f"{tag} 不是对象")
            continue
        if not _is_text(p.get("prompt")):
            errs.append(f"{tag} 缺少 prompt（题干）")
        if not _is_text(p.get("answer")):
            errs.append(f"{tag} 缺少 answer（结论要给出数值与单位）")
        steps = p.get("steps")
        if not isinstance(steps, list) or not steps:
            errs.append(f"{tag} 至少要有 1 步 steps")
        else:
            for j, s in enumerate(steps):
                if not isinstance(s, dict):
                    errs.append(f"{tag}.steps[{j}] 不是对象")
                    continue
                for k in ("expr", "why"):
                    if not _is_text(s.get(k)):
                        errs.append(f"{tag}.steps[{j}] 缺少 {k}")
        for key in ("given", "ask"):
            v = p.get(key)
            if v is not None and not isinstance(v, list):
                errs.append(f"{tag}: {key} 必须是字符串数组")
    return errs


def validate_slide(slide, index_hint: int | None = None) -> list[str]:
    errs: list[str] = []
    if not isinstance(slide, dict):
        return ["slide 不是对象"]

    where = f"slide[{slide.get('index', index_hint)}]"
    for key in ("index", "page_title", "core_sentence", "summary"):
        if key == "index":
            if not isinstance(slide.get("index"), int):
                errs.append(f"{where}: index 必须是整数")
        elif not _is_text(slide.get(key)):
            errs.append(f"{where}: 缺少或为空的 {key}")

    if not isinstance(slide.get("raw_points"), list):
        errs.append(f"{where}: raw_points 必须是字符串数组")

    terms = slide.get("terms")
    if not isinstance(terms, list) or not terms:
        errs.append(f"{where}: terms 至少给出 1 个关键概念")
    else:
        for i, t in enumerate(terms):
            if not isinstance(t, dict):
                errs.append(f"{where}: terms[{i}] 不是对象")
                continue
            for k in ("term", "plain", "formal"):
                if not _is_text(t.get(k)):
                    errs.append(f"{where}: terms[{i}] 缺少 {k}")
            if t.get("term") and len(str(t["term"])) > 24:
                errs.append(f"{where}: terms[{i}].term 过长（≤24 字）")

    layers = slide.get("layers")
    if not isinstance(layers, dict):
        errs.append(f"{where}: 缺少 layers")
    else:
        for k in LAYERS:
            if not _is_text(layers.get(k)):
                errs.append(f"{where}: layers.{k} 为空")

    try:
        validate_diagram(slide.get("diagram"))
    except ValueError as e:
        errs.append(f"{where}: diagram 非法 — {e}")

    if not isinstance(slide.get("misconceptions"), list):
        errs.append(f"{where}: misconceptions 必须是字符串数组")

    if slide.get("problems") is not None:
        errs.extend(validate_problems(slide["problems"], where))

    for key in ("diagram", "diagram_b"):
        if slide.get(key) is not None:
            try:
                validate_diagram(slide[key])
            except ValueError as e:
                errs.append(f"{where}: {key} 非法 — {e}")

    pr = slide.get("priority")
    if pr is not None and pr not in PRIORITIES:
        errs.append(f"{where}: priority 只能是 {' / '.join(PRIORITIES)}")
    for key in ("key_points", "foundations"):
        v = slide.get(key)
        if v is not None and not isinstance(v, list):
            errs.append(f"{where}: {key} 必须是字符串数组")
    if "quiz" in slide and slide["quiz"] is not None:
        if not isinstance(slide["quiz"], list):
            errs.append(f"{where}: quiz 必须是数组")
        else:
            for i, q in enumerate(slide["quiz"]):
                if not isinstance(q, dict):
                    errs.append(f"{where}: quiz[{i}] 不是对象")
                    continue
                for k in ("q", "answer", "explain"):
                    if not _is_text(q.get(k)):
                        errs.append(f"{where}: quiz[{i}] 缺少 {k}")
    return errs


def validate_lesson(lesson) -> list[str]:
    errs: list[str] = []
    if not isinstance(lesson, dict):
        return ["lesson 不是对象"]
    deck = lesson.get("deck")
    if not isinstance(deck, dict) or not _is_text(deck.get("title")):
        errs.append("缺少 deck.title")
    errs.extend(validate_intro(lesson.get("intro")))
    if not isinstance(lesson.get("slides"), list) or not lesson["slides"]:
        errs.append("slides 必须是非空数组")
        return errs
    for i, s in enumerate(lesson["slides"]):
        errs.extend(validate_slide(s, index_hint=i + 1))

    errs.extend(_walk_text(lesson.get("intro"), "intro"))
    for i, s in enumerate(lesson["slides"]):
        errs.extend(_walk_text(s, f"slide{i + 1}"))
    errs.extend(_walk_text(lesson.get("overview"), "overview"))
    errs.extend(_walk_text(lesson.get("qa"), "qa"))

    ov = lesson.get("overview") or {}
    if isinstance(ov, dict) and ov.get("mindmap") is not None:
        try:
            validate_diagram(ov["mindmap"])
            if ov["mindmap"].get("type") != "mindmap":
                errs.append("overview.mindmap 的 type 应为 mindmap")
        except ValueError as e:
            errs.append(f"overview.mindmap 非法 — {e}")

    qa = lesson.get("qa")
    if qa is not None:
        if not isinstance(qa, list):
            errs.append("qa 必须是数组")
        else:
            for i, item in enumerate(qa):
                if not isinstance(item, dict) or not _is_text(item.get("q")) or not _is_text(item.get("answer")):
                    errs.append(f"qa[{i}] 需要 q 与 answer")
                elif item.get("diagram") is not None:
                    try:
                        validate_diagram(item["diagram"])
                    except ValueError as e:
                        errs.append(f"qa[{i}].diagram 非法 — {e}")
    return errs