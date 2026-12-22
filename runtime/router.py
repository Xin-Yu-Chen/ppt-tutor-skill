"""场景路由：先判断手里是什么样的材料，再决定怎么讲。

五种场景：
  single_slide   单页 PPT / 单张图 / 一页 PDF / 一小段文字 → 讲透 + 形象化
  focused_short  短内容（≤ 900 字、单个主题）→ 概念辨析 + 类比 + 延伸
  single_doc     一个 PDF/Word/Excel/HTML → 逐页/逐节精读
  big_doc        单个文件但很长（≥15 单元或 ≥12000 字）→ 先思维导图，再逐节
  course_pack    多个文件构成一套课件 → 全局思维导图 + 跨文件重点分层
"""

from __future__ import annotations

SCENARIOS = ("single_slide", "focused_short", "single_doc", "big_doc", "course_pack")


def detect(n_files: int, n_units: int, total_chars: int, kinds: list[str]) -> dict:
    """按硬规则判场景，返回 {scenario, label, reasons, strategy}。"""
    reasons: list[str] = []

    if n_files >= 2:
        scenario = "course_pack"
        reasons.append(f"输入了 {n_files} 个文件，按「一套课件」处理")
    elif n_units <= 1:
        if kinds and kinds[0] == "image":
            scenario = "single_slide"
            reasons.append("单个图片文件，按「单页精讲」处理")
        elif total_chars <= 900:
            scenario = "focused_short"
            reasons.append(f"单个短内容（约 {total_chars} 字），按「短内容聚焦」处理")
        else:
            scenario = "single_slide"
            reasons.append("单个文档但只有 1 个单元，按「单页精讲」处理")
    else:
        if n_units >= 15 or total_chars >= 12000:
            scenario = "big_doc"
            reasons.append(f"单个文件含 {n_units} 个单元 / 约 {total_chars} 字，按「长文档」处理")
        else:
            scenario = "single_doc"
            reasons.append(f"单个文件 {n_units} 个单元 / 约 {total_chars} 字，按「单文件精读」处理")

    return {"scenario": scenario, **strategy(scenario), "reasons": reasons}


def strategy(scenario: str) -> dict:
    table = {
        "single_slide": {
            "label": "单页精讲 · 形象化",
            "prompt": "short.md",
            "mindmap": False,
            "focus": "把这一页彻底讲透：概念边界、类比、易混对比、延伸一步、考法",
            "diagram_hint": "优先 compare / matrix / curve，用图形把概念之间的差别与关系摆出来",
            "quiz": 2,
        },
        "focused_short": {
            "label": "短内容 · 概念辨析 + 联想",
            "prompt": "short.md",
            "mindmap": False,
            "focus": "先拆概念（是什么/不是什么），再用类比与联想挂钩学生已知，最后给一个延伸",
            "diagram_hint": "优先 compare（与相邻概念）或 matrix（两维定位）",
            "quiz": 2,
        },
        "single_doc": {
            "label": "单文件精读 · 分清重点与基础",
            "prompt": "",
            "mindmap": False,
            "focus": "逐单元讲清，术语全覆盖；每个单元标注 priority（核心必考 / 基础概念 / 延伸了解）与 key_points",
            "diagram_hint": "按每单元内容选图型；不要每页都画同一种",
            "quiz": 2,
        },
        "big_doc": {
            "label": "长文档 · 先导图再精读",
            "prompt": "",
            "mindmap": True,
            "focus": "先产出全局思维导图 + 必背重点/基础知识清单，再逐单元精讲",
            "diagram_hint": "导图用 mindmap；单元图按内容选型",
            "quiz": 2,
        },
        "course_pack": {
            "label": "一套课件 · 全局图谱 + 跨文件重点",
            "prompt": "",
            "mindmap": True,
            "focus": "跨文件合并：全局思维导图、章节依赖顺序、必背重点/基础知识/延伸三张清单，再逐单元精讲",
            "diagram_hint": "导图用 mindmap，跨文件共用的核心概念在单元里要互相呼应",
            "quiz": 2,
        },
    }
    return dict(table[scenario])