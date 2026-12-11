# Python Practice

Free practice website for ICS Computer Science students (Punjab textbooks, Grade 11 and 12, session 2026-27).
Each program has its own page: edit the code and press **Run**. Python runs in the browser with [Pyodide](https://pyodide.org), so it works on phones. Changes stay in the student's own browser.

Live site: https://ictok-ai.github.io/Python-Practice/

## Editing

- Sources are listed at the top of `tools/build.py` (notebook.txt = the notebook's programs-v5.txt, additional.txt, reading.txt, important.txt). Run `python tools/build.py --check` to rebuild the pages and test every program. Explanation pages (line by line, dry run, flow diagram) are made by `tools/explain.py`.
- Page addresses look like `g11/ch02/p05/` (grade, chapter, program number from the notebook's program list). **Do not change or reuse an existing address**: printed QR codes point to them.
- `python tools/build.py --qr qr-codes` makes one QR code image per program (needs `pip install qrcode pillow`).
- All links inside the site are relative, so the site keeps working after a move to a custom domain.

## Publishing

GitHub Pages serves the `gh-pages` branch. After a change on `main`, publish it with `git push origin main:gh-pages`.
