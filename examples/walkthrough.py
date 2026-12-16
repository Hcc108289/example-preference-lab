"""Format the executed teaching example, with Python's standard library only."""
from html import escape
from urllib.parse import quote

CSS = """
:root{color-scheme:light;--ink:#172927;--dim:#445955;--paper:#f9f6ed;--line:#ccd4c5;
--card:#fffdf7;--hot:#a04b21;--teal:#126659;--tint:#e9f3ec}
*{box-sizing:border-box}html{scroll-behavior:auto}body{margin:0;color:var(--ink);background:var(--paper);
font:16px/1.7 system-ui,"Microsoft YaHei","PingFang SC",sans-serif}
main{max-width:1010px;padding:23px 24px 48px;margin:auto}
p{margin:.42rem 0 .75rem}h1,h2,h3{line-height:1.19;letter-spacing:-.02em}
h1{font-size:clamp(29px,5vw,55px);margin:.45rem 0 .65rem}
h2{font-size:clamp(24px,3.8vw,34px);margin:0 0 .65rem}h3{font-size:18px;margin:.45rem 0}
header{border-top:5px solid var(--ink);padding:14px 0 15px}
.eyebrow,.step,.label{font-size:.79rem;letter-spacing:.09em;font-weight:800;margin:0;color:var(--dim)}
.eyebrow,.step{font-family:ui-monospace,Consolas,monospace}.step{display:block;color:var(--teal);margin-bottom:.5rem}
.lead{max-width:38rem;color:var(--dim);line-height:1.6}
.result{border:1px solid #8aa69a;background:var(--tint);border-left:5px solid var(--teal);
padding:12px 17px;border-radius:5px;margin:0 0 13px}.result b{display:block;font-size:1.22rem;line-height:1.45}
.result p,.tiny{line-height:1.58;color:var(--dim);margin:.4rem 0 0}
nav{display:flex;flex-wrap:wrap;gap:8px 16px;margin:11px 0 1.5rem;font-size:.88rem;font-weight:700}
a{color:var(--teal);text-decoration:underline;text-underline-offset:.2em}
a:hover{text-decoration-thickness:2px}a:focus-visible,summary:focus-visible{outline:3px solid #a04b21;outline-offset:4px;border-radius:2px}
section{margin:1.15rem 0 1.65rem;padding-top:1.05rem;border-top:1px solid var(--line)}
.duo,.trio{display:grid;gap:12px;grid-template-columns:repeat(2,minmax(0,1fr));margin:.8rem 0}
.trio{grid-template-columns:repeat(3,minmax(0,1fr));gap:9px}
article{background:var(--card);border:1px solid var(--line);border-radius:5px;
padding:12px 15px;overflow-wrap:anywhere}
.notice{border-top:3px solid var(--ink)}.notice .label{color:var(--hot)}
.notice pre{color:var(--ink);font:inherit;margin:.4rem 0 .65rem;white-space:pre-wrap;line-height:1.55}
.pills{display:flex;gap:7px;flex-wrap:wrap}.pill{font-size:.76rem;padding:1px 8px;color:var(--dim);
border:1px solid var(--line);border-radius:100px;font-weight:700;background:#fff}
.note{font-size:.91rem;color:var(--dim);margin:.38rem 0}.aside{padding:8px 13px;border-left:3px solid var(--hot);background:#f6e9d9}
ul{padding-left:1.45rem;margin:.35rem 0}li{margin:.28rem 0}
details{border:1px solid var(--line);background:var(--card);border-radius:5px;margin:1rem 0;padding:9px 14px}
summary{cursor:pointer;font-weight:700;min-height:36px;padding:5px 0}code{font-family:ui-monospace,Consolas,monospace;overflow-wrap:anywhere}
footer{border-top:1px solid var(--line);padding-top:.7rem;font-size:.9rem;color:var(--dim)}
@media(max-width:620px){main{padding:15px 17px 30px}.duo,.trio{grid-template-columns:1fr;gap:8px}.notice pre{margin:.2rem 0 .35rem}nav{margin-bottom:.85rem}}
@media print{body{background:white}main{max-width:none;padding:0}section,article{break-inside:avoid}nav{display:none}}
"""


def e(x):
    return escape(str(x), quote=True)


def box(step, title, note):
    return f'<article><p class="label">{e(step)}</p><h3>{e(title)}</h3><p>{e(note)}</p></article>'


def style_tags(p):
    when, numbering = p["tags"]
    tags = ("时间地点在前" if when else "时间地点在后",
            "编号" if numbering else "不编号")
    return "".join(f'<span class="pill">{e(x)}</span>' for x in tags)


def notice(label, p):
    return (f'<article class="notice"><p class="label">{e(label)}</p>'
            f'<h3>{e(p["title"])}</h3><pre>{e(p["body"])}</pre>'
            f'<div class="pills">{style_tags(p)}</div></article>')


def link(label, rel):
    # Constructed only from constants for generated files or hashes.
    return f'<a href="{e(quote(rel))}">{e(label)}</a>'


def html(d):
    """The demo passed explicit assertions before exposing any result to render."""
    cards = "".join(notice(label, p) for label, p in zip(("稿 A", "稿 B"), d["options"]))
    sources = "".join(f'<li>{link(label, rel)}</li>' for label, rel in d["sources"])
    alternatives = "".join(box(*row) for row in d["alternatives"])
    changed = "".join(box(*row) for row in d["boundaries"])
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>从一次选择到下一份公告 | Example Preference Lab</title>
<style>{CSS}</style></head><body><main>
<header><p class="eyebrow">EXAMPLE PREFERENCE LAB · 离线作者走查</p>
<h1>下一份公告，要先让人看到什么？</h1>
<p class="lead">两次示范里，时间地点都提前了，正文也刚好改成编号。只数选票，分不清哪一处改动值得沿用。</p></header>
<div class="result"><b>{e(d["result"])}</b><p>{e(d["result_note"])}</p></div>
<nav aria-label="本页目录"><a href="#contrast">对照两稿</a><a href="#limits">看何时交还人工</a><a href="#sources">对照原件</a></nav>
<section id="contrast"><span class="step">01 / 一次澄清</span><h2>把两个特征拆开，再请人选</h2>
<p>{e(d["question"])}</p><div class="duo">{cards}</div>
<p class="note">{e(d["choice_note"])}</p>
</section>
<section id="next"><span class="step">02 / 用在下一份公告</span><h2>{e(d["next_heading"])}</h2>
{notice("引擎选出的已备选稿", d["selected"])}
<p class="note">{e(d["next_note"])}</p>
</section>
<section id="limits"><span class="step">03 / 不乱套的边界</span><h2>有些选择不该替人做</h2>
<div class="trio">{changed}</div><p class="aside">{e(d["withdraw_note"])}</p>
<details><summary>查看其他回答的独立分支</summary><div class="trio">{alternatives}</div></details>
</section>
<section id="sources"><span class="step">04 / 查出处与复跑</span><h2>下一位看得见决定根据</h2><ul>{sources}</ul>
<p class="note">{e(d["receipts_note"])}</p>
<details><summary>打开、重跑和取走什么</summary><p>在可信源码目录运行 <code>python -B examples/demo.py CHIRON_DEMO</code>，
打开新目录中的 <code>00-start.html</code>。本页只是复盘；要做自己的判断，请在本地使用命令行并把实际材料放在仓库外私有目录。</p>
<p>{e(d["privacy_note"])}</p></details></section>
<footer>关于证据：全是原创虚构公告和脚本选项，经实际本地程序执行。没有真人盲选、返工时间或模型进步证据，不会对外发送公告。</footer>
</main></body></html>"""
