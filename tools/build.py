"""Build the Python Practice site.

Sources (in tools/):
  notebook.txt        copy of the notebook's programs-v5.txt; file order = experiment number
  additional.txt      copy of v5/additional-programs.txt (website-only Additional Questions)
  additional-list.txt copy of v5/additional.txt (order and titles of the Additional Questions)
  reading.txt         extra reading pages without Python (networking)
  important.txt       ids shown on the Important Programs page (/important/)
  legacy-v4.txt, programs.txt   older programs, kept online as "Extra practice"

Usage (from the repository root):
    python tools/build.py            # build the HTML pages
    python tools/build.py --check    # also run every program with CPython to catch mistakes
    python tools/build.py --qr DIR   # also make one QR code PNG per notebook page in DIR

All links inside the site are relative, so the site works on any domain.
Page addresses (g11/ch02/p05/) are printed in QR codes: never rename or reuse them.
"""
import html
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import explain  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = lambda name: os.path.join(ROOT, "tools", name)
SITE_URL = "https://ictok-ai.github.io/Python-Practice/"  # used only for QR codes and the sitemap
SITE_NAME = "Python Practice"
SITE_TAGLINE = "ICS Computer Science · Grade 11 & 12 · Python practicals"
GRADES = {"g11": "Grade 11", "g12": "Grade 12"}


def counter_code():
    """GoatCounter site code from tools/counter.txt (empty = no visitor counting)."""
    try:
        with open(T("counter.txt")) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    return line
    except OSError:
        pass
    return ""


def counter_script():
    code = counter_code()
    if not code:
        return ""
    # Counts unique visitors per page with GoatCounter (no cookies, no IP addresses stored).
    # The path is sent without the /Python-Practice prefix, so the counts continue after a move to an own domain.
    return ('<script>window.goatcounter = {path: function (p) { return location.pathname.replace(/^\\/Python-Practice(?=\\/)/, "") || "/"; }};</script>\n'
            f'<script data-goatcounter="https://{code}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>\n')


# ---------------------------------------------------------------- parsing
def parse_blocks(path):
    """@@ <grade> <ch> <p> blocks (notebook format). Other @@ blocks are skipped."""
    programs = []
    cur = None
    mode = None
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("@@ "):
                parts = line[3:].split()
                if len(parts) == 3 and parts[0] in GRADES:
                    g, c, p = parts
                    cur = {"grade": g, "ch": c, "p": p, "boxes": [], "viva": [], "variants": [], "module": "",
                           "paras": []}
                    programs.append(cur)
                else:
                    cur = None
                mode = None
                continue
            if cur is None:
                continue
            m = re.match(r"^(code|codeL|codeR):\s*(.*)$", line)
            if m:
                cur["boxes"].append({"label": m.group(2).strip(), "code": "", "file": ""})
                mode = "code"
                continue
            if mode == "code":
                cur["boxes"][-1]["code"] += line + "\n"
                continue
            if line in ("viva:", "variants:", "body:"):
                mode = line[:-1]
                continue
            if mode == "viva" and line.startswith("Q:"):
                q, _, a = line[2:].partition("||")
                a = a.strip()
                cur["viva"].append((q.strip(), a[2:].strip() if a.startswith("A:") else a))
                continue
            if mode == "variants" and line.startswith("- "):
                parts = [x.strip() for x in line[2:].split("||")]
                if len(parts) >= 3:
                    cur["variants"].append({"head": parts[0], "text": parts[1],
                                            "code": "||".join(parts[2:]).replace("\\n", "\n")})
                else:
                    cur["variants"].append({"head": "", "text": parts[0], "code": ""})
                continue
            if mode == "body":
                if line.strip():
                    cur["paras"].append(line)
                continue
            if re.match(r"^[a-z]+:", line):
                k, v = line.split(":", 1)
                cur[k.strip()] = v.strip()
                mode = None
    for pr in programs:
        for bx in pr["boxes"]:
            bx["code"] = bx["code"].rstrip() + "\n"
        if pr.get("module") and pr["boxes"]:
            pr["boxes"][0]["file"] = pr["module"]
        pr["inputs"] = [x.strip() for x in pr["inputs"].split(";;")] if pr.get("inputs") else []
        pr["path"] = f'{pr["grade"]}/{pr["ch"]}/{pr["p"]}/'
    return programs


def parse_old(path):
    """Oldest format (tools/programs.txt): one code box per program."""
    programs = []
    cur = None
    in_code = False
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("@@ g"):
                g, c, p = line[3:].split()
                cur = {"grade": g, "ch": c, "p": p, "code": [], "viva": [], "variants": [], "inputs": [], "paras": []}
                programs.append(cur)
                in_code = False
            elif cur is None:
                continue
            elif in_code:
                cur["code"].append(line)
            elif line == "code:":
                in_code = True
            elif ":" in line:
                k, v = line.split(":", 1)
                cur[k.strip()] = v.strip()
    for pr in programs:
        pr["boxes"] = [{"label": "", "code": "\n".join(pr.pop("code")).rstrip() + "\n", "file": ""}]
        pr["path"] = f'{pr["grade"]}/{pr["ch"]}/{pr["p"]}/'
        if pr.get("try"):
            pr["variants"] = [{"head": "", "text": pr["try"], "code": ""}]
    return programs


def parse():
    programs = []
    for n, pr in enumerate(parse_blocks(T("notebook.txt")), 1):
        pr["kind_label"] = f"Experiment {n}"
        pr["section"] = "exp"
        pr["num"] = n
        programs.append(pr)
    # Additional Questions (website only), in the order of additional-list.txt
    add_code = {p["path"]: p for p in parse_blocks(T("additional.txt"))}
    reading = {p["path"]: p for p in parse_blocks(T("reading.txt"))}
    n = 0
    with open(T("additional-list.txt"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or "|" not in line:
                continue
            pid, grade, title = [x.strip() for x in line.split("|", 2)]
            path = pid.strip("/") + "/"
            pr = add_code.get(path) or reading.get(path)
            assert pr, f"no program or reading page for {path}"
            n += 1
            pr["title"] = title
            pr["kind_label"] = f"Additional Question {n}"
            pr["section"] = "add"
            pr["num"] = n
            programs.append(pr)
    used = {p["path"] for p in programs}
    # older programs stay online as extra practice (their QR codes may be printed in older copies)
    for pr in parse_blocks(T("legacy-v4.txt")) + parse_old(T("programs.txt")):
        if pr["path"] in used:
            continue
        used.add(pr["path"])
        pr["kind_label"] = "Extra practice"
        pr["section"] = "extra"
        pr["num"] = None
        programs.append(pr)
    for pr in programs:
        assert pr.get("title"), f"{pr['path']} has no title"
        pr["is_reading"] = not pr["boxes"]
    return programs


# ---------------------------------------------------------------- html
def esc(s):
    return html.escape(str(s), quote=True)


def page(title, body, depth, description=""):
    base = "../" * depth
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description or SITE_TAGLINE)}">
<link rel="stylesheet" href="{base}assets/style.css">
<link rel="icon" href="{base}assets/icon.svg" type="image/svg+xml">
</head>
<body>
<header class="top"><a href="{base}index.html" class="brand"><span class="logo">&gt;_</span> {esc(SITE_NAME)}</a>
<a class="toplink" href="{base}important/">Important programs</a></header>
<main>
{body}
</main>
<footer>Free practice site for students. Programs run in your own browser; your changes stay on your device.</footer>
{counter_script()}</body>
</html>
"""


def pager(pr, prev, nxt, base, suffix=""):
    nav = [f'<a href="{base}{prev["path"]}{suffix}">&larr; Previous</a>' if prev else "<span></span>",
           f'<a href="{base}index.html">All programs</a>',
           f'<a href="{base}{nxt["path"]}{suffix}">Next &rarr;</a>' if nxt else "<span></span>"]
    return f'<nav class="pager">{"".join(nav)}</nav>'


def variants_html(pr):
    if not pr["variants"]:
        return ""
    items = []
    for v in pr["variants"]:
        head = f"<b>{esc(v['head'])}</b><br>" if v["head"] else ""
        code = f'<pre class="vcode">{esc(v["code"])}</pre>' if v["code"] else ""
        items.append(f"<li>{head}{esc(v['text'])}{code}</li>")
    return ('<section class="variants"><h2>Other Variants of this Program</h2><ol>' + "".join(items)
            + '</ol><p class="small">Change the code above in the same way and press Run to try a variant.</p></section>')


def viva_html(pr):
    if not pr["viva"]:
        return ""
    return ('<details class="viva"><summary>Viva voce questions</summary><ol>'
            + "".join(f"<li><b>{esc(q)}</b><br>{esc(a)}</li>" for q, a in pr["viva"]) + "</ol></details>")


def reading_html(pr):
    out = []
    in_list = False
    for line in pr["paras"]:
        tag, _, text = line.partition(":")
        text = text.strip()
        if tag == "B":
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{esc(text)}</li>")
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        if tag == "H":
            out.append(f"<h2>{esc(text)}</h2>")
        elif tag == "N":
            out.append(f'<p class="note">{esc(text)}</p>')
        elif tag == "C":
            out.append(f'<pre class="vcode">{esc(text)}</pre>')
        else:
            out.append(f"<p>{esc(text)}</p>")
    if in_list:
        out.append("</ul>")
    return '<div class="reading">' + "\n".join(out) + "</div>"


def program_page(pr, prev, nxt):
    depth = 3
    base = "../" * depth
    statement = f'<p class="statement">{esc(pr["statement"])}</p>' if pr.get("statement") else ""
    task = f'<p class="task">{esc(pr["task"])}</p>' if pr.get("task") and not pr.get("statement") else ""
    note = f'<p class="note">{esc(pr["note"])}</p>' if pr.get("note") else ""
    head = f"""<nav class="crumbs"><a href="{base}index.html">Home</a> › {GRADES[pr['grade']]}</nav>
<p class="label">{esc(pr['kind_label'])} · {GRADES[pr['grade']]}</p>
<h1>{esc(pr['title'])}</h1>
{statement}{task}
{note}"""
    if pr["is_reading"]:
        body = head + reading_html(pr) + viva_html(pr) + pager(pr, prev, nxt, base)
        return page(f"{pr['title']} | {SITE_NAME}", body, depth, pr.get("statement", ""))
    boxes_html = []
    for i, bx in enumerate(pr["boxes"]):
        runnable = not bx["file"]
        h = f'<h2 class="box-h">{esc(bx["label"])}</h2>' if bx["label"] else ""
        if bx["file"]:
            h += f'<p class="hint">This file is saved as <b>{esc(bx["file"])}</b> when you run the next program.</p>'
        run_btn = '<button class="run" data-act="run" disabled>&#9654; Run</button>' if runnable else ""
        out = '<h3 class="out-h">Output</h3><pre class="output" aria-live="polite"></pre>' if runnable else ""
        boxes_html.append(f"""<section class="box" data-box="{i}">{h}
<div class="editor-wrap"><div class="gutter" aria-hidden="true"></div>
<textarea class="code" spellcheck="false" autocapitalize="off" autocomplete="off" autocorrect="off" aria-label="Python code"></textarea></div>
<div class="buttons">{run_btn}<button data-act="reset">Reset</button><button data-act="copy">Copy</button><span class="status"></span></div>
<p class="saved"></p>{out}</section>""")
    input_hint = ""
    if any("input(" in bx["code"] for bx in pr["boxes"]):
        sample = f' Sample input: <b>{esc(", ".join(pr["inputs"]))}</b>.' if pr["inputs"] else ""
        input_hint = ('<p class="hint">This program asks for input. A small box will pop up: type your answer and press OK.'
                      + sample + '</p>')
    explain_link = ('<p class="explain-link"><a href="explain/">📖 Explanation: every line explained, '
                    'dry run and flow diagram</a></p>')
    data = {"key": pr["path"], "boxes": [{"code": b["code"], "file": b["file"]} for b in pr["boxes"]],
            "inputs": pr["inputs"]}
    data_json = json.dumps(data).replace("</", "<\\/")
    body = f"""{head}
{explain_link}
{input_hint}
{''.join(boxes_html)}
{variants_html(pr)}{viva_html(pr)}
{pager(pr, prev, nxt, base)}
<script>const PAGE = {data_json};</script>
<script src="{base}assets/runner.js"></script>"""
    return page(f"{pr['title']} | {SITE_NAME}", body, depth, pr.get("statement") or pr.get("task", ""))


def explain_page(pr, prev, nxt):
    depth = 4
    base = "../" * depth
    parts = [f"""<nav class="crumbs"><a href="{base}index.html">Home</a> › <a href="../">{esc(pr['title'])}</a> › Explanation</nav>
<p class="label">{esc(pr['kind_label'])} · {GRADES[pr['grade']]} · Explanation</p>
<h1>{esc(pr['title'])}: explained</h1>""",
             f'<p class="statement">{esc(pr["statement"])}</p>' if pr.get("statement") else "",
             '<p><a class="back-btn" href="../">&larr; Back to the program (Run it there)</a></p>']
    files = {b["file"]: b["code"] for b in pr["boxes"] if b["file"]}
    for bx in pr["boxes"]:
        code = bx["code"]
        title = f" ({esc(bx['label'])})" if bx["label"] else ""
        if len(pr["boxes"]) > 1:
            parts.append(f'<h2 class="part-h">{esc(bx["label"] or "Program")}</h2>')
        # line by line
        rows = "".join(f'<li><div class="lc"><span class="ln">{n}</span><code>{esc(line.rstrip())}</code></div>'
                       f'<div class="le">{esc(note)}</div></li>' for n, line, note in explain.explain_lines(code))
        parts.append(f'<h2>1. The program line by line{title}</h2><ol class="lines">{rows}</ol>')
        # words used
        gl = explain.glossary(code)
        if gl:
            parts.append(f'<h2>2. New words in this program{title}</h2><dl class="gloss">'
                         + "".join(f"<dt><code>{esc(k)}</code></dt><dd>{esc(v)}</dd>" for k, v in gl) + "</dl>")
        # flow diagram
        fl = explain.flow_html(code)
        if fl:
            parts.append(f'<h2>3. Flow diagram{title}</h2><p class="small">Follow the arrows from Start. '
                         'A diamond asks a question: go down the True or False side.</p>' + fl)
        # dry run
        if bx["file"]:
            parts.append('<p class="small">This file only defines functions. It runs when main.py imports it.</p>')
            continue
        heavy = re.search(r"\b(matplotlib|numpy|sklearn|scipy|sqlite3)\b", code)
        if heavy:
            parts.append(f'<h2>4. Dry run{title}</h2><p>This program uses a library (such as a database or chart). '
                         'Read the table above line by line, then press Run on the program page to see the result.</p>')
            continue
        r = explain.dry_run(code, pr["inputs"], files)
        if r and r["steps"]:
            lines = code.split("\n")
            inp = f' with the sample input <b>{esc(", ".join(pr["inputs"]))}</b>' if pr["inputs"] else ""
            trs = []
            for s in r["steps"]:
                ch = ", ".join(f"{k} = {v}" for k, v in s["changes"].items())
                chk = esc(s.get("check", ""))
                outp = esc(s["output"].rstrip("\n")).replace("\n", "<br>")
                what = "<br>".join(x for x in (f"<b>{chk}</b>" if chk else "", f"<code>{esc(ch)}</code>" if ch else "") if x)
                trs.append(f'<tr><td><span class="ln">{s["line"]}</span> <code>{esc(lines[s["line"] - 1].strip())}</code></td>'
                           f'<td>{what}</td><td><samp>{outp}</samp></td></tr>')
            more = ('<p class="small">The table shows the first 40 steps. The loop goes on in the same way.</p>'
                    if r["truncated"] else "")
            parts.append(f'<h2>4. Dry run{title}</h2><p>A dry run follows the program step by step{inp}, '
                         'like the computer does. "Check" shows the answer of a condition. "Variables" shows what changed.</p>'
                         f'<div class="tablewrap"><table class="dry"><tr><th>Line and code</th><th>Check / variables</th><th>Output</th></tr>'
                         + "".join(trs) + f"</table></div>{more}"
                         f'<h3>Final output</h3><pre class="output">{esc(r["full_output"])}</pre>')
    parts.append(pager(pr, prev, nxt, base, "explain/"))
    return page(f"{pr['title']}: explanation | {SITE_NAME}", "\n".join(parts), depth, pr.get("statement", ""))


def plist(progs, base, numbered=True):
    items = []
    for pr in progs:
        num = f'<span class="num">{pr["num"]}</span>' if numbered and pr["num"] else ""
        items.append(f'<li>{num}<a href="{base}{pr["path"]}">{esc(pr["title"])}</a></li>')
    return '<ol class="plist">' + "\n".join(items) + "</ol>"


def build(programs):
    for g in GRADES:
        shutil.rmtree(os.path.join(ROOT, g), ignore_errors=True)
    shutil.rmtree(os.path.join(ROOT, "important"), ignore_errors=True)
    order = [p for p in programs if p["section"] == "exp"] + [p for p in programs if p["section"] == "add"] + \
            [p for p in programs if p["section"] == "extra"]
    with_code = [p for p in order if not p["is_reading"]]
    for i, pr in enumerate(order):
        prev = order[i - 1] if i > 0 else None
        nxt = order[i + 1] if i + 1 < len(order) else None
        d = os.path.join(ROOT, pr["path"])
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(program_page(pr, prev, nxt))
    for i, pr in enumerate(with_code):
        prev = with_code[i - 1] if i > 0 else None
        nxt = with_code[i + 1] if i + 1 < len(with_code) else None
        d = os.path.join(ROOT, pr["path"], "explain")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(explain_page(pr, prev, nxt))

    home = [f'<h1>{esc(SITE_NAME)}</h1><p class="lead">{esc(SITE_TAGLINE)}</p>',
            '<p>Pick a program, change the code and press <b>Run</b>. Python runs inside your browser, '
            'so it works on phones too. The first run needs internet to load Python (about 10 MB, then it is saved by the browser). '
            'Every program has an <b>Explanation</b> page with a dry run.</p>',
            '<p><a class="back-btn" href="important/">⭐ Important programs</a></p>']
    for g, gname in GRADES.items():
        home.append(f'<h2>{gname}: Practicals</h2>' + plist([p for p in order if p["section"] == "exp" and p["grade"] == g], ""))
    adds = [p for p in order if p["section"] == "add"]
    if adds:
        home.append('<h2>Additional Questions</h2>' + plist(adds, ""))
    extras = [p for p in order if p["section"] == "extra"]
    if extras:
        home.append('<details class="chapter"><summary>More practice programs '
                    f'<span class="small">({len(extras)})</span></summary>' + plist(extras, "", numbered=False) + '</details>')
    with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8") as f:
        f.write(page(f"{SITE_NAME}: ICS Computer Science Grade 11 & 12", "\n".join(home), 0))
    for g, gname in GRADES.items():
        with open(os.path.join(ROOT, g, "index.html"), "w", encoding="utf-8") as f:
            f.write(page(f"{gname} | {SITE_NAME}", f'<nav class="crumbs"><a href="../index.html">Home</a></nav><h1>{gname}</h1>'
                         + plist([p for p in order if p["section"] == "exp" and p["grade"] == g], "../"), 1))
    # important programs
    by_path = {p["path"]: p for p in programs}
    imp = []
    with open(T("important.txt"), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                imp.append(by_path[line.strip("/") + "/"])
    os.makedirs(os.path.join(ROOT, "important"), exist_ok=True)
    items = "".join(f'<li><a href="../{p["path"]}">{esc(p["title"])}</a> <span class="small">· '
                    f'<a href="../{p["path"]}explain/">Explanation</a></span></li>' for p in imp)
    with open(os.path.join(ROOT, "important", "index.html"), "w", encoding="utf-8") as f:
        f.write(page(f"Important programs | {SITE_NAME}",
                     '<nav class="crumbs"><a href="../index.html">Home</a></nav><h1>Important programs</h1>'
                     '<p>Practise these programs first. Open one, press Run, then read its Explanation.</p>'
                     f'<ol class="plist imp">{items}</ol>', 1))
    with open(os.path.join(ROOT, "404.html"), "w", encoding="utf-8") as f:
        f.write(page(f"Page not found | {SITE_NAME}",
                     '<h1>Page not found</h1><p>This page does not exist. '
                     f'<a href="{SITE_URL}">Go to the list of all programs</a>.</p>', 0))
    with open(os.path.join(ROOT, "sitemap.txt"), "w") as f:
        f.write(SITE_URL + "\n" + SITE_URL + "important/\n" + "".join(SITE_URL + p["path"] + "\n" for p in order)
                + "".join(SITE_URL + p["path"] + "explain/\n" for p in with_code))
    print(f"Built {len(order)} program pages and {len(with_code)} explanation pages")


def check(programs):
    """Run every program with CPython, answering input() with the sample inputs (then 7)."""
    failed = 0
    tmp = "/tmp/pp-check"
    for pr in programs:
        for bx in pr["boxes"]:
            if bx["file"]:
                continue
            shutil.rmtree(tmp, ignore_errors=True)
            os.makedirs(tmp)
            for other in pr["boxes"]:
                if other["file"]:
                    with open(os.path.join(tmp, other["file"]), "w") as f:
                        f.write(other["code"])
            src = ("import os, sys\nos.environ['MPLBACKEND']='Agg'\nsys.path.insert(0, os.getcwd())\nimport builtins\n"
                   f"_pp_inputs = {pr['inputs']!r}\n"
                   "def _pp_input(m=''):\n    v = _pp_inputs.pop(0) if _pp_inputs else '7'\n    print(m + v)\n    return v\n"
                   "builtins.input = _pp_input\n" + bx["code"])
            r = subprocess.run([sys.executable, "-I", "-c", src], cwd=tmp, capture_output=True, text=True, timeout=60)
            status = "OK " if r.returncode == 0 else "ERR"
            if r.returncode:
                failed += 1
            print(f"--- {status} {pr['path']} {pr['title']} {bx['label']}")
            print((r.stdout + r.stderr).rstrip()[:1500])
    print(f"\n{failed} failed")


def make_qr(programs, outdir):
    """QR codes (no text under them) for the notebook's practicals and Additional Questions."""
    import qrcode
    os.makedirs(outdir, exist_ok=True)
    rows = ["section,number,id,title,url,file"]
    for pr in [p for p in programs if p["section"] in ("exp", "add")]:
        url = SITE_URL + pr["path"]
        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=12, border=4)
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
        name = f'{pr["grade"]}-{pr["ch"]}-{pr["p"]}.png'
        img.save(os.path.join(outdir, name), dpi=(300, 300))
        title = pr["title"].replace('"', "'")
        rows.append(f'{"Experiment" if pr["section"] == "exp" else "Additional Question"},{pr["num"]},'
                    f'{pr["path"].rstrip("/")},"{title}",{url},{name}')
    for extra, url in (("important.png", SITE_URL + "important/"), ("home.png", SITE_URL)):
        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=12, border=4)
        qr.add_data(url)
        qr.make(fit=True)
        qr.make_image(fill_color="black", back_color="white").convert("RGB").save(os.path.join(outdir, extra), dpi=(300, 300))
        rows.append(f'Page,,{extra[:-4]},"{extra[:-4].capitalize()} page",{url},{extra}')
    with open(os.path.join(outdir, "qr-index.csv"), "w", encoding="utf-8") as f:
        f.write("\n".join(rows) + "\n")
    print(f"Made {len(rows) - 1} QR codes in {outdir}")


if __name__ == "__main__":
    progs = parse()
    build(progs)
    if "--check" in sys.argv:
        check(progs)
    if "--qr" in sys.argv:
        make_qr(progs, sys.argv[sys.argv.index("--qr") + 1])
