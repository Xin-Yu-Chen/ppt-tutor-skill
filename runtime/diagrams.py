"""确定性 SVG 制图：把模型产出的 diagram spec 渲染成手机友好的离线 SVG。

设计约束：
- 只依赖标准库，不联网、不引 CDN；
- 画布宽 360，输出 width=100%，字号在手机上可读；
- 文本全部 escape，不允许模型直接注入 SVG/HTML；
- 支持 6 种图型：flow / cycle / compare / tree / curve / matrix。
"""

from __future__ import annotations

import html

W = 360
M = 12
CW = W - 2 * M  # 336

INK = "#173D28"
BODY = "#38473C"
MUTED = "#6B7A6F"
LINE = "#6B8E77"
ACCENT = "#2E7D4F"
BOX_FILL = "#FFFFFF"
BOX_STROKE = "#C7D6C9"
SOFT_FILL = "#EAF3EC"
SOFT_STROKE = "#9FC3A9"
BG = "#F6F9F6"
SERIES_COLORS = ["#2E7D4F", "#C4713B", "#3B6EA8", "#8A5CB8", "#B0455A"]
FONT = "-apple-system,'PingFang SC','Hiragino Sans GB','Microsoft YaHei',sans-serif"

SUPPORTED = ("flow", "cycle", "compare", "tree", "curve", "matrix", "mindmap", "pie", "bar")


def esc(s) -> str:
    return html.escape(str(s), quote=True)


# ---------------------------------------------------------------- 文本度量

def _cw(ch: str, fs: float) -> float:
    o = ord(ch)
    if o > 0x2E80 or o == 0x00B7:  # CJK 与间隔号按全角
        return fs
    if ch in " .,:;'|!()[]":
        return fs * 0.34
    if ch in "ilI":
        return fs * 0.30
    if ch.isupper():
        return fs * 0.68
    return fs * 0.56


def text_w(s: str, fs: float) -> float:
    return sum(_cw(c, fs) for c in str(s))


def wrap(s, fs: float, maxw: float) -> list[str]:
    lines, cur, curw = [], "", 0.0
    for ch in str(s).replace("\r", ""):
        if ch == "\n":
            lines.append(cur)
            cur, curw = "", 0.0
            continue
        w = _cw(ch, fs)
        if curw + w > maxw and cur:
            lines.append(cur)
            cur, curw = ch, w
        else:
            cur += ch
            curw += w
    if cur or not lines:
        lines.append(cur)
    # 中文排版：行首不出现标点，回拉一个字
    bad = "，。；：、！？）」』%"
    for i in range(1, len(lines)):
        while lines[i] and lines[i][0] in bad and len(lines[i - 1]) > 1:
            lines[i] = lines[i - 1][-1] + lines[i]
            lines[i - 1] = lines[i - 1][:-1]
    return lines


def fit(s, fs: float, maxw: float) -> str:
    """单行截断（带省略号），用于刻度、图例等不换行的位置。"""
    s = str(s)
    if text_w(s, fs) <= maxw:
        return s
    while s and text_w(s + "…", fs) > maxw:
        s = s[:-1]
    return s + "…"


def _n(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


# ---------------------------------------------------------------- SVG 基础件

def _head(title: str, height: int, subtitle: str = "") -> str:
    out = [
        f'<svg viewBox="0 0 {W} {height}" width="100%" role="img" aria-label="{esc(title)}" '
        f'xmlns="http://www.w3.org/2000/svg" '
        f'style="display:block;max-width:100%;height:auto;background:{BG};border-radius:12px;">',
        f'<g font-family="{FONT}" fill="{BODY}" font-size="12">',
        f'<text x="{M}" y="24" font-size="14.5" font-weight="700" fill="{INK}">{esc(title)}</text>',
    ]
    if subtitle:
        out.append(f'<text x="{M}" y="41" font-size="11" fill="{MUTED}">{esc(subtitle)}</text>')
    return "".join(out)


def _box(x, y, w, h, fill=BOX_FILL, stroke=BOX_STROKE, rx=9) -> str:
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
            f'fill="{fill}" stroke="{stroke}"/>')


def _lines(x, y, lines, fs, lh, fill=BODY, weight="400", anchor=None) -> str:
    a = f' text-anchor="{anchor}"' if anchor else ""
    return "".join(
        f'<text x="{x:.1f}" y="{y + i * lh:.1f}" font-size="{fs}" font-weight="{weight}" '
        f'fill="{fill}"{a}>{esc(ln)}</text>'
        for i, ln in enumerate(lines)
    )


def _caption(spec: dict, y_start: float, parts: list) -> float:
    cap = (spec.get("caption") or "").strip()
    if not cap:
        return y_start
    lines = wrap(cap, 10.5, CW)
    parts.append(_lines(M, y_start + 12, lines, 10.5, 14, MUTED))
    return y_start + 12 + 14 * len(lines)


# ---------------------------------------------------------------- 图型实现

def _render_flow(spec: dict, cycle: bool) -> str:
    nodes = spec.get("nodes") or []
    edges = spec.get("edges") or []
    title = spec.get("title") or ("循环" if cycle else "流程")
    subtitle = spec.get("subtitle") or ("闭环：末端结果反过来改变起点条件" if cycle else "")

    bx = 26 if cycle else M
    bw = W - bx - M
    parts: list[str] = []
    y = 56.0
    mids: list[float] = []
    for i, nd in enumerate(nodes):
        lab = wrap(nd.get("label", ""), 13, bw - 24)
        det = wrap(nd.get("detail", ""), 11.5, bw - 24) if nd.get("detail") else []
        h = 10 + 18 * len(lab) + (16 * len(det) + 2 if det else 0) + 10
        parts.append(_box(bx, y, bw, h))
        parts.append(_lines(bx + 12, y + 22, lab, 13, 18, INK, "700"))
        if det:
            parts.append(_lines(bx + 12, y + 24 + 18 * len(lab) + 10, det, 11.5, 16))
        mids.append(y + h / 2)
        y += h
        if i < len(nodes) - 1:
            lab_edge = ""
            if i < len(edges) and isinstance(edges[i], dict):
                lab_edge = (edges[i].get("label") or "").strip()
            cx = bx + bw / 2
            if lab_edge:
                gap = 32
                parts.append(f'<text x="{cx:.1f}" y="{y + 14:.1f}" font-size="11" fill="{ACCENT}" '
                             f'text-anchor="middle">{esc(fit(lab_edge, 11, bw - 16))}</text>')
                parts.append(f'<line x1="{cx:.1f}" y1="{y + 20:.1f}" x2="{cx:.1f}" y2="{y + gap - 8:.1f}" '
                             f'stroke="{LINE}" stroke-width="1.6"/>')
                parts.append(f'<polygon points="{cx:.1f},{y + gap:.1f} {cx - 4.6:.1f},{y + gap - 8:.1f} '
                             f'{cx + 4.6:.1f},{y + gap - 8:.1f}" fill="{LINE}"/>')
            else:
                gap = 20
                parts.append(f'<line x1="{cx:.1f}" y1="{y:.1f}" x2="{cx:.1f}" y2="{y + gap - 8:.1f}" '
                             f'stroke="{LINE}" stroke-width="1.6"/>')
                parts.append(f'<polygon points="{cx:.1f},{y + gap:.1f} {cx - 4.6:.1f},{y + gap - 8:.1f} '
                             f'{cx + 4.6:.1f},{y + gap - 8:.1f}" fill="{LINE}"/>')
            y += gap

    if cycle and len(nodes) >= 2:
        y0, y1 = mids[0], mids[-1]
        parts.append(f'<path d="M{bx} {y1:.1f} H9 V{y0:.1f} H{bx - 4:.1f}" fill="none" '
                     f'stroke="#8AAE95" stroke-width="1.4" stroke-dasharray="4 3"/>'
                     f'<polygon points="{bx},{y0:.1f} {bx - 8},{y0 - 4:.1f} {bx - 8},{y0 + 4:.1f}" fill="#8AAE95"/>')
    height = _caption(spec, y, parts)
    return _head(title, int(height + 8), subtitle) + "".join(parts) + "</g></svg>"


def _render_compare(spec: dict) -> str:
    cols = spec.get("columns") or []
    n = len(cols)
    gap = 9.0
    cw = (CW - gap * (n - 1)) / n
    fs_t = 12 if n == 3 else 12.5
    fs_row = 10.5 if n == 3 else 11
    title = spec.get("title") or "对比"

    laid, col_h = [], 0.0
    for c in cols:
        rows = [wrap(r, fs_row, cw - 14) for r in (c.get("rows") or [])]
        t = wrap(c.get("title", ""), fs_t, cw - 12)
        h = 12 + 16 * len(t) + 6
        for r in rows:
            h += 15 * len(r) + 7
        laid.append((t, rows))
        col_h = max(col_h, h + 12)

    parts: list[str] = []
    top = 56.0
    for i, (t, rows) in enumerate(laid):
        x = M + i * (cw + gap)
        parts.append(_box(x, top, cw, col_h, SOFT_FILL, SOFT_STROKE))
        yy = top + 22
        parts.append(_lines(x + 7, yy, t, fs_t, 16, INK, "700"))
        yy += 16 * len(t) + 8
        for r in rows:
            parts.append(_lines(x + 7, yy, r, fs_row, 15))
            yy += 15 * len(r) + 7
            parts.append(f'<line x1="{x + 7:.1f}" y1="{yy - 9:.1f}" x2="{x + cw - 7:.1f}" '
                         f'y2="{yy - 9:.1f}" stroke="#D6E3D9" stroke-width="0.8"/>')
    height = _caption(spec, top + col_h, parts)
    return _head(title, int(height + 12), spec.get("subtitle") or "") + "".join(parts) + "</g></svg>"


def _render_tree(spec: dict) -> str:
    title = spec.get("title") or "结构"
    parts: list[str] = []
    y = 56.0
    root_lines = wrap(spec["root"], 13, CW - 24)
    rh = 12 + 18 * len(root_lines) + 10
    parts.append(_box(M, y, CW, rh, SOFT_FILL, SOFT_STROKE))
    parts.append(_lines(M + 12, y + 22, root_lines, 13, 18, INK, "700"))
    y += rh + 14
    spine_x = M + 8
    rows = []
    for g in spec["groups"]:
        gl = wrap(g.get("label", ""), 12.5, CW - 48)
        iy = y + 17 * len(gl) + 8
        items = []
        for it in g.get("items") or []:
            il = wrap(it, 11.5, CW - 56)
            items.append((iy, il))
            iy += 15.5 * len(il) + 4
        rows.append((y, gl, items))
        y = iy + 10
    bottom = y - 4

    parts.append(f'<line x1="{spine_x:.1f}" y1="{56 + rh:.1f}" x2="{spine_x:.1f}" y2="{bottom:.1f}" '
                 f'stroke="{LINE}" stroke-width="1.4"/>')
    for gy, gl, items in rows:
        parts.append(f'<line x1="{spine_x:.1f}" y1="{gy + 11:.1f}" x2="{spine_x + 8:.1f}" '
                     f'y2="{gy + 11:.1f}" stroke="{LINE}" stroke-width="1.4"/>')
        parts.append(_lines(spine_x + 12, gy + 16, gl, 12.5, 17, ACCENT, "700"))
        for iy, il in items:
            parts.append(f'<text x="{spine_x + 18}" y="{iy + 12:.1f}" font-size="11.5" fill="{BODY}">· {esc(il[0])}</text>')
            for k in range(1, len(il)):
                parts.append(f'<text x="{spine_x + 27}" y="{iy + 12 + 15.5 * k:.1f}" font-size="11.5" fill="{BODY}">{esc(il[k])}</text>')
    height = _caption(spec, bottom + 4, parts)
    return _head(title, int(height + 12), spec.get("subtitle") or "") + "".join(parts) + "</g></svg>"


def _render_curve(spec: dict) -> str:
    series = spec["series"]
    xr = spec.get("x_range") or [0, 1]
    yr = spec.get("y_range") or [0, 1]
    has_right = any(str(s.get("axis", "")).lower() == "right" for s in series)
    y2r = spec.get("y2_range") or yr
    if xr[1] <= xr[0] or yr[1] <= yr[0] or y2r[1] <= y2r[0]:
        raise ValueError("curve 的 range 必须递增")
    title = spec.get("title") or "曲线"
    parts: list[str] = []

    # ---- 顶部：图例 → 轴名 → 绘图区
    cursor = 52.0
    if len(series) > 1:
        lx = M
        for i, s in enumerate(series):
            color = s.get("color") or SERIES_COLORS[i % len(SERIES_COLORS)]
            nm = fit(s.get("name", f"序列{i + 1}"), 10.5, 80)
            parts.append(f'<rect x="{lx:.1f}" y="{cursor + 2:.1f}" width="11" height="3" rx="1.5" fill="{color}"/>')
            parts.append(f'<text x="{lx + 15:.1f}" y="{cursor + 9:.1f}" font-size="10.5" fill="{BODY}">{esc(nm)}</text>')
            lx += 28 + text_w(nm, 10.5)
            if lx > px_guard(0):
                break
        cursor += 20

    px, ph = 44.0, 158.0
    pw = CW - 44.0 - (36.0 if has_right else 8.0)
    yl = spec.get("y_label") or ""
    y2l = spec.get("y2_label") or ""
    if yl:
        parts.append(f'<text x="{M}" y="{cursor + 10:.1f}" font-size="11" fill="{BODY}">{esc(fit(yl, 11, pw * 0.62))}</text>')
    if y2l and has_right:
        parts.append(f'<text x="{M + CW:.1f}" y="{cursor + 10:.1f}" font-size="11" fill="{BODY}" text-anchor="end">{esc(fit(y2l, 11, pw * 0.36))}</text>')
    if yl or y2l:
        cursor += 16
    py = cursor + 6.0
    bottom = py + ph

    def sx(v): return px + (float(v) - xr[0]) / (xr[1] - xr[0]) * pw

    def mk_sy(rng):
        return lambda v: bottom - (float(v) - rng[0]) / (rng[1] - rng[0]) * ph

    sy = mk_sy(yr)
    sy2 = mk_sy(y2r)

    # ---- 网格与刻度
    for i in range(5):
        tx = xr[0] + (xr[1] - xr[0]) * i / 4
        ty = yr[0] + (yr[1] - yr[0]) * i / 4
        parts.append(f'<line x1="{sx(tx):.1f}" y1="{py:.1f}" x2="{sx(tx):.1f}" y2="{bottom:.1f}" stroke="#E1EAE3" stroke-width="0.8"/>')
        parts.append(f'<line x1="{px:.1f}" y1="{sy(ty):.1f}" x2="{px + pw:.1f}" y2="{sy(ty):.1f}" stroke="#E1EAE3" stroke-width="0.8"/>')
        parts.append(f'<text x="{sx(tx):.1f}" y="{bottom + 15:.1f}" font-size="10.5" fill="{MUTED}" text-anchor="middle">{_n(tx)}</text>')
        parts.append(f'<text x="{px - 5:.1f}" y="{sy(ty) + 3.5:.1f}" font-size="10.5" fill="{MUTED}" text-anchor="end">{_n(ty)}</text>')
        if has_right:
            ty2 = y2r[0] + (y2r[1] - y2r[0]) * i / 4
            parts.append(f'<text x="{px + pw + 5:.1f}" y="{sy2(ty2) + 3.5:.1f}" font-size="10.5" fill="{MUTED}" text-anchor="start">{_n(ty2)}</text>')
    # 坐标轴
    parts.append(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{px:.1f}" y2="{bottom:.1f}" stroke="{BODY}" stroke-width="1.2"/>')
    parts.append(f'<line x1="{px:.1f}" y1="{bottom:.1f}" x2="{px + pw:.1f}" y2="{bottom:.1f}" stroke="{BODY}" stroke-width="1.2"/>')
    if has_right:
        parts.append(f'<line x1="{px + pw:.1f}" y1="{py:.1f}" x2="{px + pw:.1f}" y2="{bottom:.1f}" stroke="#9AAAA0" stroke-width="1"/>')

    if spec.get("x_label"):
        parts.append(f'<text x="{px + pw:.1f}" y="{bottom + 30:.1f}" font-size="11" fill="{BODY}" text-anchor="end">{esc(fit(spec["x_label"], 11, pw))}</text>')

    # ---- 垂直参考线
    vl = spec.get("vline")
    if isinstance(vl, dict) and vl.get("x") is not None:
        vx = sx(vl["x"])
        parts.append(f'<line x1="{vx:.1f}" y1="{py:.1f}" x2="{vx:.1f}" y2="{bottom:.1f}" stroke="#8A9A8F" stroke-width="1.2" stroke-dasharray="4 3"/>')
        if vl.get("label"):
            anchor = "start" if vx < px + pw * 0.55 else "end"
            dx = 4 if anchor == "start" else -4
            parts.append(f'<text x="{vx + dx:.1f}" y="{py + 13:.1f}" font-size="10.5" fill="#4C5E52" text-anchor="{anchor}">{esc(vl["label"])}</text>')

    # ---- 曲线
    for i, s in enumerate(series):
        pts = s["points"]
        color = s.get("color") or SERIES_COLORS[i % len(SERIES_COLORS)]
        fy = sy2 if str(s.get("axis", "")).lower() == "right" else sy
        pstr = " ".join(f"{sx(p[0]):.1f},{fy(p[1]):.1f}" for p in pts)
        dash = ' stroke-dasharray="5 3"' if s.get("dash") else ""
        parts.append(f'<polyline points="{pstr}" fill="none" stroke="{color}" stroke-width="2"{dash}/>')
        if s.get("label_last"):
            lx, ly = pts[-1]
            anchor = "end" if sx(lx) > px + pw * 0.55 else "start"
            ly_adj = -6 if fy(ly) > py + 12 else 12
            parts.append(f'<text x="{sx(lx):.1f}" y="{fy(ly) + ly_adj:.1f}" font-size="10.5" fill="{color}" text-anchor="{anchor}">{esc(s["label_last"])}</text>')

    height = _caption(spec, bottom + 32, parts)
    return _head(title, int(height + 12), spec.get("subtitle") or "") + "".join(parts) + "</g></svg>"


def px_guard(_=0) -> float:
    return W - M


def _render_matrix(spec: dict) -> str:
    cells = spec["cells"]
    title = spec.get("title") or "矩阵"
    xa = spec.get("x_axis") or ["低", "高"]
    ya = spec.get("y_axis") or ["低", "高"]
    xlab = spec.get("x_label") or ""
    ylab = spec.get("y_label") or ""
    note = f"横轴：{xlab}（左 {xa[0]} → 右 {xa[1]}）｜纵轴：{ylab}（下 {ya[0]} → 上 {ya[1]}）"
    gp, ch = 8.0, 104.0
    cwid = (CW - gp) / 2
    top = 76.0
    parts: list[str] = [f'<text x="{M}" y="58" font-size="10.5" fill="{MUTED}">{esc(fit(note, 10.5, CW))}</text>']
    pos = [(M, top), (M + cwid + gp, top), (M, top + ch + gp), (M + cwid + gp, top + ch + gp)]
    for i, cell in enumerate(cells):
        x, y = pos[i]
        parts.append(_box(x, y, cwid, ch, SOFT_FILL if i == 0 else BOX_FILL, SOFT_STROKE if i == 0 else BOX_STROKE))
        lab = wrap(cell.get("label", ""), 12.5, cwid - 16)[:2]
        txt = wrap(cell.get("text", ""), 11, cwid - 16)[:6]
        parts.append(_lines(x + 8, y + 22, lab, 12.5, 16, INK, "700"))
        parts.append(_lines(x + 8, y + 24 + 16 * len(lab) + 8, txt, 11, 15))
    parts.append(f'<text x="{M}" y="{top + ch * 2 + gp + 18:.1f}" font-size="10.5" fill="{MUTED}">'
                 f'{esc(fit(f"← {xa[0]}   {xlab}   {xa[1]} →", 10.5, CW))}</text>')
    height = _caption(spec, top + ch * 2 + gp + 20, parts)
    return _head(title, int(height + 12), spec.get("subtitle") or "") + "".join(parts) + "</g></svg>"


def _render_mindmap(spec: dict) -> str:
    """思维导图：根节点 + 分支面板（每个分支里的要点做成可换行的标签块）。"""
    title = spec.get("title") or "思维导图"
    px = M + 14.0          # 分支面板左边界
    pw = W - px - M
    parts: list[str] = []
    y = 56.0

    root_lines = wrap(spec["root"], 13, CW - 24)
    rh = 12 + 18 * len(root_lines) + 10
    parts.append(_box(M, y, CW, rh, ACCENT, ACCENT))
    parts.append(_lines(M + 12, y + 22, root_lines, 13, 18, "#FFFFFF", "700"))
    y += rh + 12
    spine_x = M + 4

    panels = []
    for g in spec["groups"]:
        gl = wrap(g.get("label", ""), 12.5, pw - 24)
        chip_y0 = y + 12 + 17 * len(gl) + 4
        chips = []
        cx, cy = px + 10, chip_y0
        for it in g.get("items") or []:
            t = fit(it, 11, pw - 34)
            w = text_w(t, 11) + 16
            if cx + w > px + pw - 8 and cx > px + 10:
                cx = px + 10
                cy += 28
            chips.append((cx, cy, w, t))
            cx += w + 6
        bottom = cy + 24 + 8
        panels.append((y, gl, chips, bottom))
        parts_panel = _box(px, y, pw, bottom - y, BOX_FILL, BOX_STROKE, 10)
        panels[-1] = (y, gl, chips, bottom, parts_panel)
        y = bottom + 10

    end_y = panels[-1][3] if panels else y
    parts.append(f'<line x1="{spine_x:.1f}" y1="{56 + rh:.1f}" x2="{spine_x:.1f}" y2="{end_y:.1f}" '
                 f'stroke="#9FC3A9" stroke-width="1.4"/>')
    for (py0, gl, chips, bottom, panel) in panels:
        parts.append(panel)
        parts.append(f'<rect x="{px:.1f}" y="{py0:.1f}" width="4" height="{bottom - py0:.1f}" rx="2" fill="{ACCENT}"/>')
        parts.append(f'<line x1="{spine_x:.1f}" y1="{py0 + 16:.1f}" x2="{px:.1f}" y2="{py0 + 16:.1f}" '
                     f'stroke="#9FC3A9" stroke-width="1.4"/>')
        parts.append(_lines(px + 12, py0 + 18, gl, 12.5, 17, ACCENT, "700"))
        for (cx, cy, w, t) in chips:
            parts.append(f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{w:.1f}" height="24" rx="7" '
                         f'fill="#EAF3EC" stroke="#C7D6C9" stroke-width="0.8"/>')
            parts.append(f'<text x="{cx + 8:.1f}" y="{cy + 16.5:.1f}" font-size="11" fill="{BODY}">{esc(t)}</text>')

    height = _caption(spec, end_y, parts)
    return _head(title, int(height + 12), spec.get("subtitle") or "") + "".join(parts) + "</g></svg>"

# ---------------------------------------------------------------- 对外入口


def _arc_path(cx, cy, r, a0, a1) -> str:
    import math
    x0, y0 = cx + r * math.cos(a0), cy + r * math.sin(a0)
    x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
    large = 1 if (a1 - a0) > math.pi else 0
    return (f"M{cx:.1f},{cy:.1f} L{x0:.1f},{y0:.1f} "
            f"A{r:.1f},{r:.1f} 0 {large} 1 {x1:.1f},{y1:.1f} Z")


def _render_pie(spec: dict) -> str:
    """构成占比：环形饼 + 图例。items=[{label,value}]，value 为原始数值，百分比自动算。"""
    import math
    items = spec["items"]
    total = sum(float(it["value"]) for it in items) or 1.0
    title = spec.get("title") or "构成"
    cx, cy, r = 104.0, 152.0, 62.0
    parts: list[str] = []
    a = -math.pi / 2
    for i, it in enumerate(items):
        share = float(it["value"]) / total
        a1 = a + share * 2 * math.pi
        color = it.get("color") or SERIES_COLORS[i % len(SERIES_COLORS)]
        parts.append(f'<path d="{_arc_path(cx, cy, r, a, a1)}" fill="{color}" stroke="{BG}" stroke-width="1.5"/>')
        a = a1
    parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r * 0.56:.1f}" fill="{BG}"/>')
    center = spec.get("center") or ""
    words = [str(w) for w in center] if isinstance(center, (list, tuple)) else []
    if not words:
        sub = str(center).strip()
        words = [w for w in sub.replace("，", " ").split(" ") if w]
        words = words[:1] + [" ".join(words[1:])] if len(words) > 2 else words
    if words:
        y0 = cy + (0 if len(words) == 1 else -3)
        for k, w in enumerate(words):
            parts.append(f'<text x="{cx:.1f}" y="{y0 + 4 + k * 13:.1f}" font-size="10.5" fill="{MUTED}" '
                         f'text-anchor="middle">{esc(fit(w, 10.5, r * 1.1))}</text>')

    # 图例（右侧一列）
    lx, ly = 196.0, 96.0
    for i, it in enumerate(items):
        color = it.get("color") or SERIES_COLORS[i % len(SERIES_COLORS)]
        share = float(it["value"]) / total
        parts.append(f'<rect x="{lx}" y="{ly - 9:.1f}" width="9" height="9" rx="2" fill="{color}"/>')
        lab = fit(it["label"], 11.5, 84)
        parts.append(f'<text x="{lx + 14:.1f}" y="{ly:.1f}" font-size="11.5" fill="{INK}">{esc(lab)}</text>')
        parts.append(f'<text x="{lx + 14:.1f}" y="{ly + 14:.1f}" font-size="11" fill="{MUTED}">'
                     f'{share * 100:.1f}%</text>')
        ly += 34
    height = max(240.0, ly + 6)
    height = _caption(spec, height, parts)
    return _head(title, int(height + 12), spec.get("subtitle") or "") + "".join(parts) + "</g></svg>"


def _render_bar(spec: dict) -> str:
    """横向条形：items=[{label,value}]，可选 unit 后缀与 max。"""
    items = spec["items"]
    title = spec.get("title") or "对比"
    unit = spec.get("unit") or ""
    maxv = float(spec.get("max") or max(float(it["value"]) for it in items) or 1.0)
    lab_w = float(spec.get("label_width") or 86)
    bx, bw = M + lab_w, CW - lab_w - 34
    parts: list[str] = []
    y = 62.0
    for i, it in enumerate(items):
        v = float(it["value"])
        w = max(2.0, bw * v / maxv)
        color = it.get("color") or SERIES_COLORS[i % len(SERIES_COLORS)]
        parts.append(_lines(M, y + 15, wrap(it["label"], 11.5, lab_w - 8)[:2], 11.5, 14, INK, "700"))
        parts.append(f'<rect x="{bx:.1f}" y="{y + 4:.1f}" width="{w:.1f}" height="14" rx="3" fill="{color}" opacity="0.85"/>')
        parts.append(f'<text x="{bx + w + 6:.1f}" y="{y + 15:.1f}" font-size="11" fill="{BODY}">'
                     f'{_n(v)}{unit}</text>')
        if it.get("note"):
            parts.append(f'<text x="{bx:.1f}" y="{y + 30:.1f}" font-size="10.5" fill="{MUTED}">'
                         f'{esc(fit(it["note"], 10.5, bw))}</text>')
        y += 40 if it.get("note") else 30
    height = _caption(spec, y + 4, parts)
    return _head(title, int(height + 12), spec.get("subtitle") or "") + "".join(parts) + "</g></svg>"


def validate(spec) -> None:
    if not isinstance(spec, dict):
        raise ValueError("diagram 必须是对象")
    t = spec.get("type")
    if t not in SUPPORTED:
        raise ValueError(f"不支持的 diagram.type: {t!r}，可用: {', '.join(SUPPORTED)}")
    if not (spec.get("title") or "").strip():
        raise ValueError("diagram 缺少 title")
    if t == "flow":
        nodes = spec.get("nodes") or []
        if not (2 <= len(nodes) <= 6):
            raise ValueError("flow 需要 2–6 个 nodes")
    elif t == "cycle":
        nodes = spec.get("nodes") or []
        if not (2 <= len(nodes) <= 6):
            raise ValueError("cycle 需要 2–6 个 nodes")
    elif t == "compare":
        cols = spec.get("columns") or []
        if len(cols) not in (2, 3):
            raise ValueError("compare 需要 2 或 3 列")
        for c in cols:
            if not isinstance(c, dict) or not c.get("title"):
                raise ValueError("compare 每列需要 title")
    elif t == "tree":
        if not spec.get("root") or not spec.get("groups"):
            raise ValueError("tree 需要 root 与 groups")
        for g in spec["groups"]:
            if not isinstance(g, dict) or not g.get("label"):
                raise ValueError("tree 的每个 group 需要 label")
    elif t == "curve":
        if not spec.get("series"):
            raise ValueError("curve 需要 series")
        for s in spec["series"]:
            pts = s.get("points") or []
            if len(pts) < 2:
                raise ValueError("curve 每条序列至少 2 个点")
            for p in pts:
                if not (isinstance(p, (list, tuple)) and len(p) == 2):
                    raise ValueError("curve 的 points 必须是 [[x,y], ...]")
            if len(pts) > 60:
                raise ValueError("curve 每条序列最多 60 个点")
    elif t == "matrix":
        if len(spec.get("cells") or []) != 4:
            raise ValueError("matrix 需要 4 个 cells")
    elif t == "pie":
        items = spec.get("items") or []
        if not (2 <= len(items) <= 6):
            raise ValueError("pie 需要 2–6 个 items")
        for it in items:
            if not isinstance(it, dict) or not it.get("label"):
                raise ValueError("pie 每个 item 需要 label")
            try:
                if float(it.get("value")) <= 0:
                    raise ValueError
            except (TypeError, ValueError):
                raise ValueError("pie 的 value 必须是正数")
    elif t == "bar":
        items = spec.get("items") or []
        if not (2 <= len(items) <= 6):
            raise ValueError("bar 需要 2–6 个 items")
        for it in items:
            if not isinstance(it, dict) or not it.get("label"):
                raise ValueError("bar 每个 item 需要 label")
            try:
                float(it.get("value"))
            except (TypeError, ValueError):
                raise ValueError("bar 的 value 必须是数字")
    elif t == "mindmap":
        if not (spec.get("root") or "").strip():
            raise ValueError("mindmap 需要 root")
        groups = spec.get("groups") or []
        if not (2 <= len(groups) <= 6):
            raise ValueError("mindmap 需要 2–6 个 groups")
        for g in groups:
            if not isinstance(g, dict) or not g.get("label"):
                raise ValueError("mindmap 每个 group 需要 label")
            if not (g.get("items") or []):
                raise ValueError("mindmap 每个 group 至少 1 个 items")


def render(spec: dict) -> str:
    """把 diagram spec 渲染为 SVG 字符串；非法 spec 抛 ValueError。"""
    validate(spec)
    t = spec["type"]
    if t == "flow":
        return _render_flow(spec, False)
    if t == "cycle":
        return _render_flow(spec, True)
    if t == "compare":
        return _render_compare(spec)
    if t == "tree":
        return _render_tree(spec)
    if t == "curve":
        return _render_curve(spec)
    if t == "matrix":
        return _render_matrix(spec)
    if t == "mindmap":
        return _render_mindmap(spec)
    if t == "pie":
        return _render_pie(spec)
    if t == "bar":
        return _render_bar(spec)
    raise ValueError(t)