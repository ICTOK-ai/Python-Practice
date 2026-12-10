"""Build the Python Practice site from tools/programs.txt.

Usage (from the repository root):
    python tools/build.py            # build the HTML pages
    python tools/build.py --check    # also run every program with CPython to catch mistakes
    python tools/build.py --qr DIR   # also make one QR code PNG per program in DIR

All links inside the site are relative, so the site works on any domain.
"""
import html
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


def parse(path):
    programs = []
    cur = None
    in_code = False
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("@@ "):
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
        pr["code"] = "\n".join(pr["code"]).rstrip() + "\n"
        pr["path"] = f'{pr["grade"]}/{pr["ch"]}/{pr["p"]}/'
        pr["label"] = None
        for k in ("title", "type"):
            assert pr.get(k), f"{pr['path']} has no {k}"
    exp = {}
    with open(os.path.join(ROOT, "tools", "experiments.txt")) as f:
        n = 0
        for line in f:
            if line.strip():
                n += 1
                exp[line.split()[-1].strip("/") + "/"] = n
    for pr in programs:
        pr["exp"] = exp.get(pr["path"])   # None = extra practice page, not in the notebook
    programs.sort(key=lambda pr: (pr["exp"] is None, pr["exp"] or 0, pr["path"]))
    stmt_file = os.path.join(ROOT, "tools", "statements.txt")
    if os.path.exists(stmt_file):
        with open(stmt_file, encoding="utf-8") as f:
            for line in f:
                if "|" in line and not line.startswith("#"):
                    pid, st = line.split("|", 1)
                    for pr in programs:
                        if pr["path"] == pid.strip().strip("/") + "/":
                            pr["statement"] = st.strip()
    paths = [p["path"] for p in programs]
    assert len(paths) == len(set(paths)), "duplicate program ids"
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
    task = f'<p class="task">{esc(pr["task"])}</p>' if pr.get("task") else ""
    statement = f'<p class="statement">{esc(pr["statement"])}</p>' if pr.get("statement") else ""
    note = f'<p class="note">{esc(pr["note"])}</p>' if pr.get("note") else ""
    tryit = f'<p class="try"><b>Try this:</b> {esc(pr["try"])}</p>' if pr.get("try") else ""
    nav = []
    nav.append(f'<a href="{base}{prev["path"]}">&larr; Previous</a>' if prev else "<span></span>")
    nav.append(f'<a href="{base}index.html">All experiments</a>')
    nav.append(f'<a href="{base}{nxt["path"]}">Next &rarr;</a>' if nxt else "<span></span>")
    code_json = json.dumps(pr["code"]).replace("</", "<\\/")
    uses_input = "input(" in pr["code"]
    input_hint = ('<p class="hint">This program asks for input. A small box will pop up: type your answer and press OK.</p>'
                  if uses_input else "")
    body = f"""<nav class="crumbs"><a href="{base}index.html">Home</a> › <a href="{base}{pr['grade']}/{pr['ch']}/">{GRADES[pr['grade']]}, Ch {int(pr['ch'][2:])}: {esc(ch_name)}</a></nav>
<p class="label">{exp_label} · {GRADES[pr['grade']]}</p>
<h1>{esc(pr['title'])}</h1>
<p class="tags"><span class="tag">{esc(pr['type'])}</span>{book_tag}</p>
{statement}{task}
{note}
<div class="editor-wrap">
  <div class="gutter" id="gutter" aria-hidden="true"></div>
  <textarea id="code" spellcheck="false" autocapitalize="off" autocomplete="off" autocorrect="off" aria-label="Python code"></textarea>
</div>
<div class="buttons">
  <button id="run" class="run" disabled>&#9654; Run</button>
  <button id="reset">Reset</button>
  <button id="copy">Copy</button>
  <span id="status" class="status">Loading Python…</span>
</div>
{input_hint}
<p class="saved" id="saved"></p>
<h2 class="out-h">Output</h2>
<pre id="output" class="output" aria-live="polite"></pre>
{tryit}
<nav class="pager">{''.join(nav)}</nav>
<script>const ORIGINAL_CODE = {code_json}; const PAGE_KEY = {json.dumps(pr['path'])};</script>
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
    """Run every program with CPython, answering 7 to every input()."""
    failed = 0
    tmp = "/tmp/pp-check"
    for pr in programs:
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        src = "import os\nos.environ['MPLBACKEND']='Agg'\nimport builtins\nbuiltins.input = lambda m='': (print(m, end=''), print('7'), '7')[2]\n" + pr["code"]
        r = subprocess.run([sys.executable, "-I", "-c", src], cwd=tmp, capture_output=True, text=True, timeout=20)
        status = "OK " if r.returncode == 0 else "ERR"
        if r.returncode:
            failed += 1
        print(f"--- {status} {pr['path']} {pr['title']}")
        print((r.stdout + r.stderr).rstrip()[:1500])
    print(f"\n{len(programs) - failed} ran OK, {failed} failed")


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
    progs = parse(os.path.join(ROOT, "tools", "programs.txt"))
    build(progs)
    if "--check" in sys.argv:
        check(progs)
    if "--qr" in sys.argv:
        make_qr(progs, sys.argv[sys.argv.index("--qr") + 1])
