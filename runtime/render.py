"""把 lesson.json 渲染成单文件 HTML 学习页（离线、无外链、手机优先）。"""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diagrams  # noqa: E402

CSS = """
:root{
--serif:"Source Han Serif SC","Noto Serif CJK SC","Songti SC","STSong","SimSun","Times New Roman",Georgia,serif;
--sans:"PingFang SC","Hiragino Sans GB","Microsoft YaHei","Heiti SC",sans-serif;
--mono:"SF Mono",Menlo,Consolas,"Courier New",monospace;
--bg:#fbfaf6;--card:#fffefb;--ink:#141a16;--body:#323a34;--muted:#6d766f;
--line:#dad5c7;--rule:#c3bdab;--accent:#2f5a44;--accent-soft:#eef2ee;
--warn:#8a4a24;--warn-soft:#f8f0e4;--hot:#9a2c22;--hot-soft:#f8ebe7;
--ext:#3d4b68;--ext-soft:#edf0f5;--shadow:none}
:root[data-theme="amber"]{--bg:#f3e9d1;--card:#f9f1dd;--ink:#392b19;--body:#4a3a25;--muted:#7a6644;--line:#dccba6;--rule:#c8b486;--accent:#7a5222;--accent-soft:#efe1c3;--warn:#8a4a24;--warn-soft:#efdfc4;--hot:#93331f;--hot-soft:#f2ddcc;--ext:#4a4a63;--ext-soft:#e9e4d4}
:root[data-theme="ink"]{--bg:#11150f;--card:#171c16;--ink:#edf2ea;--body:#c6d0c5;--muted:#8b978d;--line:#2b332b;--rule:#3a453a;--accent:#8bc3a1;--accent-soft:#1c2a21;--warn:#dda473;--warn-soft:#2a2119;--hot:#e79c84;--hot-soft:#2f211b;--ext:#a3b5d6;--ext-soft:#1d2430}
@media (prefers-color-scheme:dark){:root:not([data-theme]){--bg:#11150f;--card:#171c16;--ink:#edf2ea;--body:#c6d0c5;--muted:#8b978d;--line:#2b332b;--rule:#3a453a;--accent:#8bc3a1;--accent-soft:#1c2a21;--warn:#dda473;--warn-soft:#2a2119;--hot:#e79c84;--hot-soft:#2f211b;--ext:#a3b5d6;--ext-soft:#1d2430}}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--body);font-family:var(--serif);font-size:16.5px;line-height:1.92;-webkit-font-smoothing:antialiased}
.wrap{max-width:724px;margin:0 auto;padding:18px 18px 84px}
header.hero{padding:4px 0 18px;background:transparent;border:0;border-bottom:2px solid var(--ink);border-radius:0;box-shadow:none}
.hero-top{display:flex;flex-wrap:wrap;gap:10px;justify-content:space-between;align-items:baseline}
.kicker{font-family:var(--sans);font-size:11px;font-weight:600;letter-spacing:.18em;color:var(--muted);margin:0 0 8px;text-transform:uppercase}
h1{margin:0 0 10px;font-family:var(--sans);font-size:27px;font-weight:700;line-height:1.34;color:var(--ink);letter-spacing:.01em}
.hero p.lead{margin:0;color:var(--muted);font-size:13.8px;line-height:1.85}
.stats{display:flex;flex-wrap:wrap;margin-top:10px;font-size:12.5px;color:var(--muted)}
.stat{font-family:var(--sans);font-size:11.5px;font-weight:600;letter-spacing:.04em;background:none;padding:0;color:var(--muted)}
.stat+.stat::before{content:"/";margin:0 8px;color:var(--rule);font-weight:400}
.stat.hot{color:var(--hot)}
.stat.route{color:var(--ext);background:none}
.route-why{margin:8px 0 0;font-size:12.5px;color:var(--muted);line-height:1.8}
nav.toc{position:sticky;top:0;z-index:5;background:var(--bg);margin:0 -18px;padding:8px 18px;border-bottom:1px solid var(--line);display:flex;gap:14px;overflow-x:auto;white-space:nowrap;-webkit-overflow-scrolling:touch}
nav.toc a{flex:0 0 auto;text-decoration:none;color:var(--body);font-family:var(--sans);font-size:12.5px;padding:2px 0;border:0;border-radius:0;background:none}
nav.toc a b{color:var(--accent);font-family:var(--mono);font-size:11px;font-weight:600;margin-right:4px}
section.card{margin:0;padding:26px 0 20px;scroll-margin-top:56px;background:transparent;border:0;border-top:1px solid var(--line);border-radius:0;box-shadow:none}
.tag{display:inline-block;font-family:var(--mono);font-size:11px;font-weight:600;color:var(--muted);background:none;border:1px solid var(--line);border-radius:2px;padding:0 5px;margin-right:0;vertical-align:3px;letter-spacing:.04em}
h2{margin:0 0 8px;font-family:var(--sans);font-size:20px;font-weight:700;line-height:1.45;color:var(--ink);display:flex;flex-wrap:wrap;align-items:baseline;gap:8px}
h3{margin:26px 0 8px;padding-top:9px;border-top:1px solid var(--line);font-family:var(--sans);font-size:12.5px;font-weight:600;letter-spacing:.12em;color:var(--accent);display:block}
h3::before{content:none}
.core{margin:12px 0 0;padding:2px 0 2px 14px;border-left:2px solid var(--accent);background:none;border-radius:0;color:var(--ink);font-size:16px;font-weight:600;line-height:1.88}
.prio{display:inline-block;font-family:var(--sans);font-size:11.5px;font-weight:600;border-radius:2px;padding:0 6px;vertical-align:2px;margin-left:0}
.prio.核心必考{background:var(--hot-soft);color:var(--hot)}
.prio.基础概念{background:var(--accent-soft);color:var(--accent)}
.prio.延伸了解{background:var(--ext-soft);color:var(--ext)}
details.raw{margin-top:12px;border:0;border-top:1px dashed var(--line);border-radius:0;padding:8px 0 0;font-size:13.5px}
details.raw summary{cursor:pointer;color:var(--muted);font-family:var(--sans);font-size:12px;letter-spacing:.04em}
details.raw ul{margin:8px 0 4px;padding-left:20px}
details.raw li{margin:3px 0;line-height:1.8}
.kp{margin-top:14px;padding:10px 0 0;border:0;border-top:1px solid var(--line);border-radius:0}
.kp h5{margin:0 0 4px;font-family:var(--sans);font-size:11px;letter-spacing:.12em;color:var(--muted);font-weight:600}
.kp ul{margin:0;padding-left:20px}
.kp li{margin:2px 0;font-size:15.5px;line-height:1.85}
.kp.fd{border-top-style:dashed;background:transparent}
.kp.fd li{color:var(--muted);font-size:14px}
.term{border:0;border-top:1px solid var(--line);border-radius:0;padding:12px 0 2px;margin-top:0}
.term h4{margin:0 0 4px;font-family:var(--sans);font-size:15.5px;color:var(--ink);font-weight:600}
.term .row{display:flex;gap:10px;margin-top:4px;font-size:14.5px;line-height:1.8}
.term .k{flex:0 0 62px;color:var(--muted);font-family:var(--sans);font-size:11.5px;font-weight:600;letter-spacing:.04em;padding-top:5px}
.layer{margin-top:12px;padding:2px 0 2px 15px;border:0;border-left:2px solid var(--line);border-radius:0;font-size:15.5px;line-height:1.9}
.layer .no{display:block;font-family:var(--sans);font-size:11px;font-weight:600;letter-spacing:.12em;color:var(--muted);margin:0 0 2px}
.layer.l1{border-color:var(--accent);background:none}
.layer.l2{border-color:var(--line)}
.layer.l3{border-left-style:dashed;border-color:var(--rule)}
.diagram{margin:18px 0 0}
.diagram svg{border:1px solid var(--line);border-radius:2px}
:root[data-theme="ink"] .diagram svg{background:#f6f3ea!important}
@media (prefers-color-scheme:dark){:root:not([data-theme]) .diagram svg{background:#f6f3ea!important}}
.diagram figcaption{font-size:12px;color:var(--muted);margin-top:7px;text-align:left;line-height:1.7}
ul.warn{margin:6px 0 0;padding:0;list-style:none}
ul.warn li{margin:6px 0;padding:6px 0 6px 12px;background:none;border-left:2px solid var(--warn);border-radius:0;font-size:14.5px;line-height:1.82}
ol.exam{margin:6px 0 0;padding-left:20px;font-size:14.5px;line-height:1.85}
ol.exam li{margin:3px 0}
.quiz{border:0;border-radius:0;padding:10px 0;margin-top:0;font-size:15px}
.quiz+.quiz{border-top:1px solid var(--line)}
.quiz .q{margin:0 0 6px;color:var(--ink);font-weight:600}
.quiz ol{margin:0 0 4px;padding-left:22px;line-height:1.8}
.quiz details{margin-top:6px}
.quiz summary{cursor:pointer;font-family:var(--sans);font-size:12px;color:var(--accent);font-weight:600}
.quiz .ans{margin-top:6px;padding:8px 0 8px 12px;background:none;border-left:2px solid var(--accent-soft);border-radius:0;font-size:14.5px}
.prob{border:0;border-radius:0;padding:14px 0 4px;margin-top:0;background:none}
.prob+.prob{border-top:1px solid var(--line)}
.prob h5{margin:0 0 6px;font-family:var(--sans);font-size:15px;color:var(--ink);display:flex;flex-wrap:wrap;gap:8px;align-items:baseline;font-weight:600}
.prob .bno{font-family:var(--sans);font-size:11px;font-weight:600;color:var(--hot);background:var(--hot-soft);border-radius:2px;padding:1px 7px}
.prob .bno.basic{color:var(--accent);background:var(--accent-soft)}
.prob .stem{margin:0 0 8px;font-size:14.5px;color:var(--body);line-height:1.85}
.prob dl{margin:0 0 8px;font-size:13.5px}
.prob dl div{display:flex;gap:8px;margin:2px 0;line-height:1.8}
.prob dt{flex:0 0 40px;color:var(--muted);font-family:var(--sans);font-weight:600;font-size:11.5px;padding-top:4px;letter-spacing:.04em}
.prob dd{margin:0}
ol.steps{margin:8px 0 0;padding-left:22px;font-size:14.5px}
ol.steps li{margin:8px 0;line-height:1.8}
.fx{display:block;font-family:var(--mono),var(--serif);font-size:14.5px;color:var(--ink);margin:2px 0 2px;letter-spacing:.01em;font-style:normal}
.step-why{color:var(--muted);font-size:13.5px;display:block}
.prob .ans{background:var(--accent-soft);border-left:2px solid var(--accent);border-radius:0;padding:7px 12px;font-size:14.5px;margin-top:10px;color:var(--ink)}
.prob .note{margin-top:7px;font-size:13.5px;color:var(--muted);line-height:1.8}
.prob .note b{color:var(--warn);font-family:var(--sans);font-size:11.5px;letter-spacing:.06em}
.prob .errata{margin-top:8px;font-size:13.5px;background:var(--warn-soft);border-radius:0;padding:7px 10px;border-left:2px solid var(--warn);line-height:1.8}
.take{margin-top:16px;padding:10px 0 12px;border-radius:0;border-top:2px solid var(--ink);border-bottom:1px solid var(--line);background:none;color:var(--body);font-size:15px}
.take b{color:var(--ink);font-family:var(--sans);font-size:11.5px;letter-spacing:.1em}
.fb-row{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:14px;font-size:12px;color:var(--muted)}
.fb-btn{font-family:var(--sans);font-size:12px;min-height:36px;padding:4px 10px;border-radius:2px;border:1px solid var(--line);background:transparent;color:var(--body);cursor:pointer}
.fb-btn:active{transform:scale(.98)}
.overview-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:0 22px;margin-top:8px}
.mini{border:0;border-top:1px solid var(--line);border-radius:0;padding:10px 0 2px;font-size:14px;line-height:1.8}
.mini h4{margin:0 0 3px;font-family:var(--sans);font-size:11.5px;color:var(--muted);font-weight:600;letter-spacing:.08em}
ul.plain{margin:5px 0 0;padding-left:20px}
ul.plain li{margin:3px 0}
.list-card{border:0;border-left:2px solid var(--line);border-radius:0;padding:2px 0 2px 12px;margin-top:12px}
.list-card h4{margin:0 0 3px;font-family:var(--sans);font-size:11.5px;letter-spacing:.08em}
.list-card.mk{border-left-color:var(--hot)} .list-card.mk h4{color:var(--hot)}
.list-card.bk{border-left-color:var(--accent)} .list-card.bk h4{color:var(--accent)}
.list-card.ex{border-left-color:var(--ext)} .list-card.ex h4{color:var(--ext)}
.list-card ul{margin:3px 0 0;padding-left:20px;font-size:14.5px;line-height:1.82}
.qa{margin-top:0;border:0;border-top:1px solid var(--line);border-radius:0;padding:12px 0 2px}
.qa .q{font-weight:600;color:var(--ink);margin:0 0 6px;font-size:15px}
.qa .a p{margin:5px 0;font-size:15px;line-height:1.88}
.qa .an{font-size:13.5px;color:var(--muted);border-left:2px solid var(--line);padding-left:10px;margin-top:8px;line-height:1.8}
.feedback{margin-top:26px;padding:18px 0 0;border:0;border-top:2px solid var(--ink);border-radius:0;background:none}
.feedback h3{margin-top:0;border-top:0;padding-top:0}
.feedback p{font-size:13px;color:var(--muted);margin:4px 0 8px;line-height:1.8}
#fb-out{width:100%;min-height:76px;font-family:var(--serif);font-size:13.5px;border-radius:2px;border:1px solid var(--line);background:transparent;color:var(--body);padding:8px 10px}
#fb-copy{margin-top:8px;font-family:var(--sans);font-size:13px;min-height:44px;padding:8px 14px;border-radius:2px;border:1px solid var(--accent);background:transparent;color:var(--accent);font-weight:600;cursor:pointer}
footer{margin-top:26px;text-align:left;color:var(--muted);font-size:12px;line-height:1.8;border-top:1px solid var(--line);padding-top:10px}
.g{font-weight:600;color:var(--ink);border-bottom:1px dotted var(--rule)}
.gn{font-size:.86em;color:var(--muted)}
.intro{margin-top:22px;padding-top:18px;border-top:1px solid var(--line)}
.intro dl{display:grid;grid-template-columns:52px 1fr;gap:8px 14px;margin:0;font-size:14.5px;line-height:1.85}
.intro dt{font-family:var(--sans);font-size:11.5px;font-weight:600;letter-spacing:.08em;color:var(--muted);padding-top:4px}
.intro dd{margin:0;color:var(--body)}
.intro dd p{margin:0 0 4px}
.intro dd ul{margin:0;padding-left:18px}
.intro dd li{margin:2px 0}
.theme{display:flex;align-items:center;gap:4px;font-family:var(--sans);font-size:11px;color:var(--muted);letter-spacing:.06em}
.theme button{font-family:var(--sans);font-size:11.5px;min-height:30px;padding:2px 9px;border:1px solid var(--line);border-radius:2px;background:transparent;color:var(--muted);cursor:pointer;letter-spacing:.02em}
.theme button[aria-pressed="true"]{color:var(--ink);border-color:var(--ink);font-weight:600}
code{font-family:var(--mono);font-size:.88em;background:var(--accent-soft);padding:1px 4px;border-radius:2px}
.muted{color:var(--muted);font-size:13.5px}
@media (max-width:520px){
body{font-size:16px;line-height:1.9}
.wrap{padding:14px 14px 76px}
nav.toc{margin:0 -14px;padding:8px 14px}
h1{font-size:23px}
h2{font-size:18.5px}
section.card{padding:22px 0 16px}
.overview-grid{grid-template-columns:1fr;gap:0}
.term .row{display:block}
.term .k{padding-top:0;margin-bottom:1px}
.intro dl{grid-template-columns:1fr;gap:2px 0}
.intro dt{padding-top:6px}
}
@media print{nav.toc,.fb-row,.feedback,.theme{display:none}
:root[data-theme],:root{--bg:#fff;--card:#fff;--ink:#111;--body:#222;--muted:#555;--line:#ccc;--accent:#1b3d2c}
body{background:#fff}section.card,header.hero{box-shadow:none;break-inside:avoid}}
"""

FB_TAGS = [("太浅了，请讲深一点", "太浅"), ("太多了，请精简", "太多"),
           ("偏离原页了，请扣回 PPT", "偏题"), ("图看不懂，请换简单点", "图看不懂"),
           ("想要例子 / 算例", "想要例子"), ("想要更多练习", "题太少")]


GLOSS_RE = re.compile(r"\{\{(.+?)\|(.+?)\}\}")


def _inline(text: str) -> str:
    """转义 + 迷你 markdown + 即用即释标记 {{术语|解释}}。"""
    s = html.escape(str(text or "").strip())
    s = GLOSS_RE.sub(lambda m: f'<span class="g">{m.group(1)}</span>'
                               f'<span class="gn">（{m.group(2)}）</span>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    return s


def _md(text: str) -> str:
    """迷你 markdown 段落版：段落、**粗体**、`代码`、换行、{{术语|解释}}。"""
    s = _inline(text)
    blocks = [b.strip() for b in re.split(r"\n\s*\n", s) if b.strip()]
    return "".join(f'<p>{b.replace(chr(10), "<br>")}</p>' for b in blocks)


def _li(items) -> str:
    return "".join(f"<li>{_md(x).replace('<p>', '').replace('</p>', '')}</li>"
                   for x in (items or []) if str(x).strip())


def _problems_html(problems) -> str:
    """课件里的例题/习题逐题精解：题干→已知→求→分步→答→验算→易错。"""
    if not problems:
        return ""
    out = ["<h3>例题与习题精解</h3>"]
    for p in problems:
        no = str(p.get("no") or "练习")
        kind = "basic" if p.get("kind") == "basic" else ""
        head = f'<h5><span class="bno {kind}">{html.escape(no)}</span>{html.escape(str(p.get("title") or ""))}</h5>'
        body = [f'<div class="prob">{head}<p class="stem">{_md(p.get("prompt", "")).replace("<p>", "").replace("</p>", "")}</p>']

        given, ask = p.get("given") or [], p.get("ask") or []
        if given or ask:
            body.append("<dl>")
            if given:
                body.append('<div><dt>已知</dt><dd>' + "<br>".join(
                    _inline(g) for g in given) + "</div>")
            if ask:
                body.append('<div><dt>求</dt><dd>' + "；".join(
                    _inline(a) for a in ask) + "</div>")
            body.append("</dl>")

        body.append('<ol class="steps">')
        for st in p.get("steps") or []:
            body.append(
                f'<li><span class="fx">{_inline(st.get("expr", ""))}</span>'
                f'<span class="step-why">{_inline(st.get("why", ""))}</span></li>')
        body.append("</ol>")

        body.append(f'<div class="ans"><b>答：</b>{_md(p.get("answer", "")).replace("<p>", "").replace("</p>", "")}</div>')
        if p.get("check"):
            body.append(f'<div class="note"><b>验算</b>：{_inline(p["check"])}</div>')
        if p.get("trap"):
            body.append(f'<div class="note"><b>易错</b>：{_inline(p["trap"])}</div>')
        if p.get("errata"):
            body.append(f'<div class="errata"><b>与教材原解不一致处</b>：{_inline(p["errata"])}</div>')
        body.append("</div>")
        out.append("".join(body))
    return "".join(out)


def _slide_html(s: dict) -> str:
    idx = s.get("index", "")
    pr = s.get("priority") or ""
    out = [f'<section class="card" id="s{idx}">']
    title = f'<h2><span class="tag">第 {idx} 页</span>{html.escape(str(s.get("page_title", "")))}'
    if pr:
        title += f'<span class="prio {html.escape(pr)}">{html.escape(pr)}</span>'
    title += "</h2>"
    out.append(title)
    if s.get("source"):
        out.append(f'<div class="route-why">来源：{html.escape(str(s["source"]))}</div>')
    out.append(f'<p class="core">{_md(s.get("core_sentence", ""))}</p>')

    raw = s.get("raw_points") or []
    if raw:
        out.append('<details class="raw"><summary>对照原页文字（哪里没看懂，展开再对一遍）</summary>'
                   f'<ul>{"".join(f"<li>{html.escape(str(r))}</li>" for r in raw)}</ul></details>')

    if s.get("key_points"):
        out.append('<div class="kp"><h5>这一页必须会背</h5>'
                   f'<ul>{_li(s["key_points"])}</ul></div>')
    if s.get("foundations"):
        out.append('<div class="kp fd"><h5>读它之前应先会（不熟就回头补）</h5>'
                   f'<ul>{_li(s["foundations"])}</ul></div>')

    terms = s.get("terms") or []
    if terms:
        out.append("<h3>先把词看懂</h3>")
        for t in terms:
            why = (f'<div class="row"><div class="k">在这里</div><div>{_md(t.get("why", ""))}</div></div>'
                   if t.get("why") else "")
            out.append(
                '<div class="term">'
                f'<h4>{html.escape(str(t.get("term", "")))}</h4>'
                f'<div class="row"><div class="k">白话</div><div>{_md(t.get("plain", ""))}</div></div>'
                f'<div class="row"><div class="k">规范说法</div><div>{_md(t.get("formal", ""))}</div></div>'
                f"{why}</div>"
            )

    layers = s.get("layers") or {}
    out.append("<h3>三层讲透</h3>")
    out.append(f'<div class="layer l1"><span class="no">① 概念层</span>{_md(layers.get("concept", ""))}</div>')
    out.append(f'<div class="layer l2"><span class="no">② 关系层</span>{_md(layers.get("relation", ""))}</div>')
    out.append(f'<div class="layer l3"><span class="no">③ 深入层</span>{_md(layers.get("deep", ""))}</div>')

    dg = s.get("diagram")
    if dg:
        try:
            svg = diagrams.render(dg)
        except ValueError as e:  # 模型给了坏 spec：降级成提示，不让整页崩
            svg = f'<p class="muted">（本页配图未能渲染：{html.escape(str(e))}）</p>'
        # diagrams 已把 caption 画进 SVG，这里只在没有 caption 时补一行图注，避免重复
        figcap = "" if dg.get("caption") else html.escape(str(dg.get("title") or ""))
        cap_html = f"<figcaption>图：{figcap}</figcaption>" if figcap else ""
        out.append(f'<figure class="diagram">{svg}{cap_html}</figure>')

    dg2 = s.get("diagram_b")
    if dg2:
        try:
            svg2 = diagrams.render(dg2)
        except ValueError as e:
            svg2 = f'<p class="muted">（本页第二张图未能渲染：{html.escape(str(e))}）</p>'
        figcap2 = "" if dg2.get("caption") else html.escape(str(dg2.get("title") or ""))
        cap2 = f"<figcaption>图：{figcap2}</figcaption>" if figcap2 else ""
        out.append(f'<figure class="diagram">{svg2}{cap2}</figure>')

    if s.get("problems"):
        out.append(_problems_html(s["problems"]))

    misc = s.get("misconceptions") or []
    if misc:
        out.append("<h3>最容易踩的坑</h3>")
        out.append(f'<ul class="warn">{_li(misc)}</ul>')

    exam = s.get("exam") or []
    if exam:
        out.append("<h3>会怎么考</h3>")
        out.append(f'<ol class="exam">{_li(exam)}</ol>')

    quiz = s.get("quiz") or []
    if quiz:
        out.append("<h3>合上书自测</h3>")
        for i, q in enumerate(quiz, 1):
            opts = q.get("options") or []
            q_html = f'<p class="q">{i}. {_inline(q.get("q", ""))}</p>'
            if opts:
                q_html += '<ol type="A">' + "".join(f"<li>{_inline(o)}</li>" for o in opts) + "</ol>"
            q_html += (f'<details><summary>看答案与解析</summary><div class="ans"><b>答案：</b>'
                       f'{_inline(q.get("answer", ""))}<br><b>解析：</b>{_md(q.get("explain", ""))}</div></details>')
            out.append(f'<div class="quiz">{q_html}</div>')

    out.append(f'<div class="take"><b>带走三句话：</b>'
               f'{_md(s.get("summary", "")).replace("<p>", "").replace("</p>", "")}</div>')

    btns = "".join(
        f'<button class="fb-btn" type="button" data-idx="{idx}" data-tag="{html.escape(tag)}">{label}</button>'
        for tag, label in FB_TAGS
    )
    out.append(f'<div class="fb-row"><span>这页讲得怎么样：</span>{btns}</div>')
    out.append("</section>")
    return "".join(out)


def _overview_html(ov: dict, route: dict) -> str:
    if not ov:
        return ""
    cards = ""
    if ov.get("big_picture"):
        cards += f'<div class="mini"><h4>整体逻辑</h4>{_md(ov["big_picture"])}</div>'
    if ov.get("prerequisites"):
        cards += f'<div class="mini"><h4>先修知识（不熟就先补）</h4><ul class="plain">{_li(ov["prerequisites"])}</ul></div>'
    if ov.get("roadmap"):
        cards += f'<div class="mini"><h4>学习顺序</h4><ol class="exam">{_li(ov["roadmap"])}</ol></div>'
    mm = ""
    if ov.get("mindmap"):
        try:
            svg = diagrams.render(ov["mindmap"])
            cap = "" if ov["mindmap"].get("caption") else html.escape(str(ov["mindmap"].get("title") or ""))
            cap_html = f"<figcaption>图：{cap}</figcaption>" if cap else ""
            mm = f'<figure class="diagram">{svg}{cap_html}</figure>'
        except ValueError as e:
            mm = f'<p class="muted">（思维导图未能渲染：{html.escape(str(e))}）</p>'
    lists = ""
    if ov.get("must_know"):
        lists += f'<div class="list-card mk"><h4>必背重点</h4><ul>{_li(ov["must_know"])}</ul></div>'
    if ov.get("basic_knowledge"):
        lists += f'<div class="list-card bk"><h4>基础知识</h4><ul>{_li(ov["basic_knowledge"])}</ul></div>'
    if ov.get("extend"):
        lists += f'<div class="list-card ex"><h4>延伸了解</h4><ul>{_li(ov["extend"])}</ul></div>'
    if not (cards or mm or lists):
        return ""
    route_note = ""
    if route.get("label"):
        route_note = f'<p class="route-why">本次路线：{html.escape(route["label"])}（{html.escape(str(route.get("focus", "")))}）</p>'
    return (f'<section class="card" id="overview"><h2>总览</h2>{route_note}'
            f'<div class="overview-grid">{cards}</div>{mm}{lists}</section>')


def _qa_html(qa: list) -> str:
    if not qa:
        return ""
    out = ['<section class="card" id="qa"><h2>答疑记录</h2>']
    for item in qa:
        out.append('<div class="qa">')
        out.append(f'<p class="q">问：{html.escape(str(item.get("q", "")))}</p>')
        out.append(f'<div class="a">{_md(item.get("answer", ""))}</div>')
        if item.get("analogy"):
            out.append(f'<div class="an">打个比方：{_md(item["analogy"]).replace("<p>", "").replace("</p>", "")}</div>')
        if item.get("diagram"):
            try:
                out.append(f'<figure class="diagram">{diagrams.render(item["diagram"])}</figure>')
            except ValueError:
                pass
        if item.get("followup"):
            out.append(f'<div class="an">可以接着问：{html.escape(str(item["followup"]))}</div>')
        out.append("</div>")
    out.append("</section>")
    return "".join(out)


FEEDBACK_JS = """<script>
(function(){try{
  var out=document.getElementById('fb-out');
  if(!out){return;}
  document.querySelectorAll('.fb-btn').forEach(function(b){b.addEventListener('click',function(){
    out.value='第 '+b.getAttribute('data-idx')+' 页：'+b.getAttribute('data-tag')+'。';
    out.scrollIntoView({behavior:'smooth',block:'center'});out.focus();
  });});
  var cp=document.getElementById('fb-copy');
  if(cp){cp.addEventListener('click',function(){
    if(!out.value.trim()){out.focus();return;}
    try{navigator.clipboard.writeText(out.value).then(function(){cp.textContent='已复制';setTimeout(function(){cp.textContent='复制反馈';},1500);});}
    catch(e){out.select();}
  });}
}catch(e){}})();
</script>"""


def _intro_html(lesson: dict) -> str:
    """开篇导读：学什么 / 与前序材料的承接 / 先修 / 学完能做什么。"""
    it = lesson.get("intro") or {}
    if not isinstance(it, dict):
        return ""
    rows = []

    def row(label, val):
        if not val:
            return
        if isinstance(val, (list, tuple)):
            items = "".join(f"<li>{_inline(x)}</li>" for x in val if str(x).strip())
            if not items:
                return
            body = f"<ul>{items}</ul>"
        else:
            body = _inline(val)
        rows.append(f"<dt>{label}</dt><dd>{body}</dd>")

    row("学什么", it.get("topic"))
    row("承接", it.get("bridge"))
    row("先修", it.get("prerequisites"))
    row("目标", it.get("outcomes"))
    if not rows:
        return ""
    return ('<section class="card intro" id="intro"><h2>导读</h2>'
            f'<dl>{"".join(rows)}</dl></section>')


THEME_BAR = """<div class="theme" role="group" aria-label="页面配色">
<span>配色</span>
<button type="button" data-set-theme="paper" aria-pressed="true">纸白</button>
<button type="button" data-set-theme="ink" aria-pressed="false">墨黑</button>
<button type="button" data-set-theme="amber" aria-pressed="false">米黄</button></div>"""

THEME_JS = """<script>
(function(){try{
  var root=document.documentElement,KEY='pdt-theme';
  var saved=localStorage.getItem(KEY);
  if(saved){root.setAttribute('data-theme',saved);}
  var btns=document.querySelectorAll('[data-set-theme]');
  function sync(){var cur=root.getAttribute('data-theme')||'paper';
    btns.forEach(function(b){b.setAttribute('aria-pressed',String(b.getAttribute('data-set-theme')===cur));});}
  btns.forEach(function(b){b.addEventListener('click',function(){
    var t=b.getAttribute('data-set-theme');
    if(t==='paper'){root.removeAttribute('data-theme');}else{root.setAttribute('data-theme',t);}
    try{localStorage.setItem(KEY,t==='paper'?'':t);}catch(e){}
    sync();});});
  sync();
}catch(e){}})();
</script>"""


def render_lesson_html(lesson: dict) -> str:
    deck = lesson.get("deck") or {}
    slides = lesson.get("slides") or []
    route = lesson.get("route") or {}
    title = deck.get("title") or "课件精读"
    ov = lesson.get("overview") or {}

    n_terms = sum(len(s.get("terms") or []) for s in slides)
    n_quiz = sum(len(s.get("quiz") or []) for s in slides)
    n_prob = sum(len(s.get("problems") or []) for s in slides)
    n_hot = sum(1 for s in slides if s.get("priority") == "核心必考")
    stats = (f'<span class="stat">{len(slides)} 个单元</span>'
             f'<span class="stat">{n_terms} 个概念</span>'
             f'<span class="stat">{n_quiz} 道自测</span>'
             + (f'<span class="stat hot">{n_prob} 道题精解</span>' if n_prob else "")
             + (f'<span class="stat hot">{n_hot} 个核心必考</span>' if n_hot else "")
             + (f'<span class="stat route">{html.escape(str(route.get("label", "")))}</span>' if route.get("label") else "")
             + (f'<span class="stat">{html.escape(str(deck.get("course")))}</span>' if deck.get("course") else ""))

    srcs = deck.get("sources") or ([deck["source"]] if deck.get("source") else [])
    src_line = ('<p class="route-why">来源：' + "、".join(html.escape(str(x)) for x in srcs) + "</p>") if srcs else ""
    why = route.get("reasons") or []

    nav = "".join(
        f'<a href="#s{s.get("index")}"><b>{s.get("index")}</b>{html.escape(str(s.get("page_title", ""))[:14])}</a>'
        for s in slides
    ) + ('<a href="#qa"><b>?</b>答疑</a>' if lesson.get("qa") else "")

    body = "".join(_slide_html(s) for s in slides)
    fb_block = (
        '<section class="feedback" id="feedback"><h3>讲得怎么样？直接告诉我</h3>'
        '<p>点每一页下面的按钮，或在上面的页面里选一页；改好的意见会出现在下面，复制后贴回对话，'
        '或命令行执行 <code>python runtime/tutor.py revise out/lesson.json --slide N --feedback "…"</code>，我会只改你点名的地方。</p>'
        '<textarea id="fb-out" placeholder="例：第 2 页太多了，请精简到 1200 字以内；图里两条曲线看不懂"></textarea>'
        '<button id="fb-copy" type="button">复制反馈</button></section>'
    )
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{html.escape(title)} · 精读</title>
<script>try{{var t=localStorage.getItem('pdt-theme');if(t){{document.documentElement.setAttribute('data-theme',t);}}}}catch(e){{}}</script>
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
<header class="hero">
  <div class="hero-top"><p class="kicker">PPT Deep Tutor · 逐页精读</p>{THEME_BAR}</div>
  <h1>{html.escape(title)}</h1>
  <p class="lead">每页按「概念层／关系层／深入层」展开；术语与英文缩写就近解释。读法：先读导读，再按单元顺序读，合上材料做自测。</p>
  <div class="stats">{stats}</div>
  {src_line}
  {('<p class="route-why">' + html.escape('；'.join(str(x) for x in why)) + '</p>') if why else ''}
</header>
<nav class="toc"><a href="#intro"><b>00</b>导读</a>{nav}<a href="#overview"><b>总览</b>导图与重点</a></nav>
{_intro_html(lesson)}
{_overview_html(ov, route)}
{body}
{_qa_html(lesson.get("qa"))}
{fb_block}
<footer>由 ppt-tutor-skill 生成 · 讲解与配图由模型产出，公式与数据请对照教材复核</footer>
</div>
{THEME_JS}
{FEEDBACK_JS}
</body>
</html>"""


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print("用法: python render.py lesson.json [-o out.html]")
        return 0
    src = Path(argv[0])
    out = Path(argv[argv.index("-o") + 1]) if "-o" in argv else src.with_suffix(".html")
    lesson = json.loads(src.read_text(encoding="utf-8"))
    out.write_text(render_lesson_html(lesson), encoding="utf-8")
    print(f"已生成 {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())