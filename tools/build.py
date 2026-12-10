"""Build the Python Practice site from tools/notebook.txt (the notebook's programs-v4.txt) and tools/programs.txt (extra pages).

Usage (from the repository root):
    python tools/build.py            # build the HTML pages
    python tools/build.py --check    # also run every program with CPython to catch mistakes
    python tools/build.py --qr DIR   # also make one QR code PNG per program in DIR

All links inside the site are relative, so the site works on any domain.
"""
import html
import re
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE_URL = "https://ictok-ai.github.io/Python-Practice/"  # used only for QR codes and the sitemap
SITE_NAME = "Python Practice"
SITE_TAGLINE = "ICS Computer Science · Grade 11 & 12 · Punjab textbooks, session 2026-27"

GRADES = {"g11": "Grade 11", "g12": "Grade 12"}
CHAPTERS = {
    ("g11", "ch01"): "Introduction to Software Development",
    ("g11", "ch02"): "Python Programming",
    ("g11", "ch03"): "Algorithms and Problem Solving",
    ("g11", "ch04"): "Computational Structures",
    ("g11", "ch05"): "Data Analytics",
    ("g12", "ch03"): "Object-Oriented Programming using Python",
    ("g12", "ch04"): "GUI and Databases",
    ("g12", "ch06"): "Data and Analytics",
    ("g12", "ch07"): "Hypothesis Testing",
}


def parse_old(path):
    """Old format (tools/programs.txt): one code box per program."""
    programs = []
    cur = None
    in_code = False
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("@@ g"):
                g, c, p = line[3:].split()
                cur = {"grade": g, "ch": c, "p": p, "code": []}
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
    return programs


def parse_notebook(path):
    """Notebook source (tools/notebook.txt, a copy of notebook/programs-v4.txt).
    Only "@@ g.. ch.. p.." blocks are pages; file order = experiment number."""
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
                    cur = {"grade": g, "ch": c, "p": p, "boxes": [], "viva": [], "variants": [], "module": ""}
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
            if line in ("viva:", "variants:"):
                mode = line[:-1]
                continue
            if mode == "viva" and line.startswith("Q:"):
                q, _, a = line[2:].partition("||")
                cur["viva"].append((q.strip(), a.strip()[2:].strip() if a.strip().startswith("A:") else a.strip()))
                continue
            if mode == "variants" and line.startswith("- "):
                cur["variants"].append(line[2:].strip())
                continue
            if ":" in line and re.match(r"^[a-z]+:", line):
                k, v = line.split(":", 1)
                cur[k.strip()] = v.strip()
                mode = None
    for pr in programs:
        for bx in pr["boxes"]:
            bx["code"] = bx["code"].rstrip() + "\n"
        if pr.get("module"):
            pr["boxes"][0]["file"] = pr["module"]
        pr["inputs"] = [x.strip() for x in pr["inputs"].split(";;")] if pr.get("inputs") else []
        if pr.get("ap") == "yes":
            pr["type"] = "Additional Practice"
        elif pr.get("kind") == "basic":
            pr["type"] = "Basic"
        else:
            pr["type"] = "Experiment"
    return programs


def parse():
    nb = parse_notebook(os.path.join(ROOT, "tools", "notebook.txt"))
    old = {f'{p["grade"]}/{p["ch"]}/{p["p"]}/': p for p in parse_old(os.path.join(ROOT, "tools", "programs.txt"))}
    programs = []
    for n, pr in enumerate(nb, 1):
        pr["exp"] = n
        pr["path"] = f'{pr["grade"]}/{pr["ch"]}/{pr["p"]}/'
        if pr["path"] in old and old[pr["path"]].get("page"):
            pr["page"] = old[pr["path"]]["page"]
        programs.append(pr)
    in_nb = {p["path"] for p in programs}
    for path, pr in old.items():
        if path not in in_nb:          # kept online as extra practice, not in the notebook
            pr["exp"] = None
            pr["path"] = path
            pr.setdefault("viva", []); pr.setdefault("variants", []); pr.setdefault("inputs", [])
            programs.append(pr)
    for pr in programs:
        for k in ("title", "type"):
            assert pr.get(k), f"{pr['path']} has no {k}"
        assert pr["boxes"], f"{pr['path']} has no code"
    paths = [p["path"] for p in programs]
    assert len(paths) == len(set(paths)), "duplicate program ids"
    programs.sort(key=lambda pr: (pr["exp"] is None, pr["exp"] or 0, pr["path"]))
    return programs


def esc(s):
    return html.escape(s, quote=True)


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
<header class="top"><a href="{base}index.html" class="brand"><span class="logo">&gt;_</span> {esc(SITE_NAME)}</a></header>
<main>
{body}
</main>
<footer>Free practice site for students. Programs run in your own browser; your changes stay on your device.</footer>
</body>
</html>
"""


def program_page(pr, prev, nxt):
    depth = 3
    base = "../" * depth
    ch_name = CHAPTERS[(pr["grade"], pr["ch"])]
    book_tag = (f'<span class="tag book">See {GRADES[pr["grade"]]} textbook, p. {esc(pr["page"])}</span>'
                if pr.get("page") else "")
    exp_label = f"Experiment {pr['exp']}" if pr["exp"] else "Extra practice"
    type_tag = f'<span class="tag">{esc(pr["type"])}</span>' if pr["type"] != "Experiment" else ""
    task = f'<p class="task">{esc(pr["task"])}</p>' if pr.get("task") else ""
    statement = f'<p class="statement">{esc(pr["statement"])}</p>' if pr.get("statement") else ""
    note = f'<p class="note">{esc(pr["note"])}</p>' if pr.get("note") else ""
    tryit = f'<p class="try"><b>Try this:</b> {esc(pr["try"])}</p>' if pr.get("try") else ""
    variants = ""
    if pr["variants"]:
        variants = ('<div class="try"><b>Examiner may change it (variants):</b><ul>'
                    + "".join(f"<li>{esc(v)}</li>" for v in pr["variants"]) + "</ul>"
                    + "<span class=\"small\">Try these changes in the code above and run it again.</span></div>")
    viva = ""
    if pr["viva"]:
        viva = ('<details class="viva"><summary>Viva voce questions</summary><ol>'
                + "".join(f"<li><b>{esc(q)}</b><br>{esc(a)}</li>" for q, a in pr["viva"]) + "</ol></details>")
    nav = []
    nav.append(f'<a href="{base}{prev["path"]}">&larr; Previous</a>' if prev else "<span></span>")
    nav.append(f'<a href="{base}index.html">All experiments</a>')
    nav.append(f'<a href="{base}{nxt["path"]}">Next &rarr;</a>' if nxt else "<span></span>")
    module_file = pr["boxes"][0]["file"] if pr["boxes"][0]["file"] else ""
    boxes_html = []
    for i, bx in enumerate(pr["boxes"]):
        runnable = not bx["file"]
        head = f'<h2 class="box-h">{esc(bx["label"])}</h2>' if bx["label"] else ""
        if bx["file"]:
            head += f'<p class="hint">This file is saved as <b>{esc(bx["file"])}</b> when you run the next program.</p>'
        run_btn = f'<button class="run" data-act="run" disabled>&#9654; Run</button>' if runnable else ""
        out = (f'<h3 class="out-h">Output</h3><pre class="output" aria-live="polite"></pre>' if runnable else "")
        boxes_html.append(f"""<section class="box" data-box="{i}">{head}
<div class="editor-wrap"><div class="gutter" aria-hidden="true"></div>
<textarea class="code" spellcheck="false" autocapitalize="off" autocomplete="off" autocorrect="off" aria-label="Python code"></textarea></div>
<div class="buttons">{run_btn}<button data-act="reset">Reset</button><button data-act="copy">Copy</button><span class="status"></span></div>
<p class="saved"></p>{out}</section>""")
    uses_input = any("input(" in bx["code"] for bx in pr["boxes"])
    input_hint = ""
    if uses_input:
        sample = f' Sample input: <b>{esc(", ".join(pr["inputs"]))}</b>.' if pr["inputs"] else ""
        input_hint = ('<p class="hint">This program asks for input. A small box will pop up: type your answer and press OK.'
                      + sample + '</p>')
    data = {"key": pr["path"], "boxes": [{"code": b["code"], "file": b["file"]} for b in pr["boxes"]],
            "inputs": pr["inputs"], "module": module_file}
    data_json = json.dumps(data).replace("</", "<\\/")
    body = f"""<nav class="crumbs"><a href="{base}index.html">Home</a> › <a href="{base}{pr['grade']}/{pr['ch']}/">{GRADES[pr['grade']]}, Ch {int(pr['ch'][2:])}: {esc(ch_name)}</a></nav>
<p class="label">{exp_label} · {GRADES[pr['grade']]}</p>
<h1>{esc(pr['title'])}</h1>
<p class="tags">{type_tag}{book_tag}</p>
{statement}{task}
{note}
{input_hint}
{''.join(boxes_html)}
{tryit}{variants}{viva}
<nav class="pager">{''.join(nav)}</nav>
<script>const PAGE = {data_json};</script>
<script src="{base}assets/runner.js"></script>"""
    return page(f"{pr['title']} | {SITE_NAME}", body, depth, pr.get("statement") or pr.get("task", ""))


def chapter_list(progs, base):
    items = []
    for pr in progs:
        items.append(f'<li><a href="{base}{pr["path"]}">{esc(pr["title"])}</a>'
                     f' <span class="small">{("Experiment " + str(pr["exp"])) if pr["exp"] else "Extra practice"}' + (f' · textbook p. {esc(pr["page"])}' if pr.get("page") else "") + '</span></li>')
    return '<ol class="plist">' + "\n".join(items) + "</ol>"


def experiment_list(progs, base):
    items = []
    for pr in progs:
        items.append(f'<li><span class="num">{pr["exp"]}</span><a href="{base}{pr["path"]}">{esc(pr["title"])}</a></li>')
    return '<ol class="plist">' + "\n".join(items) + "</ol>"


def build(programs):
    # remove old generated folders
    for g in GRADES:
        shutil.rmtree(os.path.join(ROOT, g), ignore_errors=True)
    for i, pr in enumerate(programs):
        prev = programs[i - 1] if i > 0 else None
        nxt = programs[i + 1] if i + 1 < len(programs) else None
        out = os.path.join(ROOT, pr["path"], "index.html")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            f.write(program_page(pr, prev, nxt))

    # home page (experiment order), chapter pages and grade pages
    home = [f'<h1>{esc(SITE_NAME)}</h1><p class="lead">{esc(SITE_TAGLINE)}</p>',
            '<p>Pick an experiment, change the code and press <b>Run</b>. Python runs inside your browser, '
            'so it works on phones too. The first run needs internet to load Python (about 10 MB, then it is saved by the browser).</p>']
    chapters_html = []
    for g, gname in GRADES.items():
        gprogs = [p for p in programs if p["grade"] == g]
        home.append(f'<h2>{gname}</h2>' + experiment_list([p for p in gprogs if p["exp"]], ""))
        for (gg, ch), cname in CHAPTERS.items():
            if gg != g:
                continue
            progs = sorted([p for p in gprogs if p["ch"] == ch], key=lambda p: p["p"])
            if not progs:
                continue
            chapters_html.append(f'<details class="chapter"><summary>{gname}, Chapter {int(ch[2:])}: {esc(cname)} '
                                 f'<span class="small">({len(progs)} program{"s" if len(progs) != 1 else ""})</span></summary>'
                                 f'{chapter_list(progs, "")}</details>')
            body = (f'<nav class="crumbs"><a href="../../index.html">Home</a></nav>'
                    f'<p class="label">{gname}</p><h1>Chapter {int(ch[2:])}: {esc(cname)}</h1>'
                    f'{chapter_list(progs, "../../")}')
            with open(os.path.join(ROOT, g, ch, "index.html"), "w", encoding="utf-8") as f:
                f.write(page(f"{gname} Chapter {int(ch[2:])}: {cname} | {SITE_NAME}", body, 2))
        with open(os.path.join(ROOT, g, "index.html"), "w", encoding="utf-8") as f:
            f.write(page(f"{gname} | {SITE_NAME}",
                         f'<nav class="crumbs"><a href="../index.html">Home</a></nav><h1>{gname}</h1>'
                         + experiment_list([p for p in gprogs if p["exp"]], "../"), 1))
    extras = [p for p in programs if not p["exp"]]
    if extras:
        home.append('<h2>More practice programs</h2><p class="small">Extra programs that are not in the practical notebook.</p>'
                    + chapter_list(extras, ""))
    home.append('<h2>Browse by textbook chapter</h2>' + "".join(chapters_html))
    home.append('<p class="small">Programs are written for practice and follow the topics of the Punjab Computer Science textbooks. '
                'Topics removed by the 2026-27 smart syllabus (ALP) are not included. Page numbers point to the textbook.</p>')
    with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8") as f:
        f.write(page(f"{SITE_NAME}: ICS Computer Science Grade 11 & 12", "\n".join(home), 0))

    with open(os.path.join(ROOT, "404.html"), "w", encoding="utf-8") as f:
        f.write(page(f"Page not found | {SITE_NAME}",
                     '<h1>Page not found</h1><p>This program page does not exist. '
                     f'<a href="{SITE_URL}">Go to the list of all programs</a>.</p>', 0))
    with open(os.path.join(ROOT, "sitemap.txt"), "w") as f:
        f.write(SITE_URL + "\n" + "".join(SITE_URL + p["path"] + "\n" for p in programs))
    print(f"Built {len(programs)} program pages")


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
    import qrcode
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(outdir, exist_ok=True)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    rows = ["experiment,id,title,textbook_page,url,file"]
    for pr in [p for p in programs if p["exp"]]:
        url = SITE_URL + pr["path"]
        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=12, border=4)
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
        w, h = img.size
        canvas = Image.new("RGB", (w, h + 36), "white")
        canvas.paste(img, (0, 0))
        d = ImageDraw.Draw(canvas)
        cap = f'{pr["grade"].upper()} {pr["ch"].capitalize()} {pr["p"].upper()}'
        tw = d.textlength(cap, font=font)
        d.text(((w - tw) / 2, h - 6), cap, fill="black", font=font)
        name = f'{pr["grade"]}-{pr["ch"]}-{pr["p"]}.png'
        canvas.save(os.path.join(outdir, name), dpi=(300, 300))
        rows.append(f'{pr["exp"]},{pr["grade"]}/{pr["ch"]}/{pr["p"]},"{pr["title"]}",{pr.get("page", "")},{url},{name}')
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
