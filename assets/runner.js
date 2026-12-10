// Runs the page's Python code in the browser with Pyodide.
// Each page defines PAGE = {key, boxes: [{code, file}], inputs, module} before loading this file.
// A box with a "file" (such as calculator.py) is not run; it is saved under that name before the other box runs.
(function () {
  "use strict";
  var PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";
  var boxes = [];

  // ---------- one editor box ----------
  function setupBox(el, index) {
    var original = PAGE.boxes[index].code;
    var storeKey = "pp-code:" + PAGE.key + (index ? "#" + index : "");
    var b = {
      el: el, original: original, file: PAGE.boxes[index].file,
      editor: el.querySelector("textarea.code"),
      gutter: el.querySelector(".gutter"),
      output: el.querySelector(".output"),
      runBtn: el.querySelector('[data-act="run"]'),
      status: el.querySelector(".status"),
      saved: el.querySelector(".saved")
    };
    function store(v) {
      try {
        if (v === original) localStorage.removeItem(storeKey);
        else localStorage.setItem(storeKey, v);
      } catch (e) { /* private mode: ignore */ }
      showSaved();
    }
    function showSaved() {
      b.saved.textContent = b.editor.value === original ? "" :
        "You have changed this program. Your version is kept on this device only. Press Reset to get the original back.";
    }
    function updateGutter() {
      var n = b.editor.value.split("\n").length, s = "";
      for (var i = 1; i <= n; i++) s += i + "\n";
      b.gutter.textContent = s;
      b.gutter.scrollTop = b.editor.scrollTop;
    }
    function fitHeight() {
      var lines = b.editor.value.split("\n").length;
      var lh = parseFloat(getComputedStyle(b.editor).lineHeight) || 22;
      b.editor.style.height = Math.max(160, Math.min(lines * lh + 40, 640)) + "px";
    }
    b.setCode = function (v) { b.editor.value = v; updateGutter(); fitHeight(); showSaved(); };
    var stored = null;
    try { stored = localStorage.getItem(storeKey); } catch (e) {}
    b.setCode(stored !== null ? stored : original);

    var saveTimer = null;
    b.editor.addEventListener("input", function () {
      updateGutter();
      clearTimeout(saveTimer);
      saveTimer = setTimeout(function () { store(b.editor.value); }, 400);
    });
    b.editor.addEventListener("scroll", function () { b.gutter.scrollTop = b.editor.scrollTop; });
    function insertText(text) {
      b.editor.setRangeText(text, b.editor.selectionStart, b.editor.selectionEnd, "end");
      b.editor.dispatchEvent(new Event("input"));
    }
    b.editor.addEventListener("keydown", function (e) {
      var plain = !e.shiftKey && !e.ctrlKey && !e.altKey && !e.metaKey;
      if (e.key === "Tab" && plain) {
        e.preventDefault();
        insertText("    ");
      } else if (e.key === "Enter" && plain) {
        var pos = b.editor.selectionStart;
        var lineStart = b.editor.value.lastIndexOf("\n", pos - 1) + 1;
        var line = b.editor.value.slice(lineStart, pos);
        var indent = line.match(/^[ \t]*/)[0];
        if (/:\s*(#.*)?$/.test(line)) indent += "    ";
        e.preventDefault();
        insertText("\n" + indent);
      } else if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && b.runBtn) {
        e.preventDefault();
        run(b);
      }
    });
    el.querySelector('[data-act="reset"]').addEventListener("click", function () {
      if (b.editor.value !== original && !window.confirm("Remove your changes and get the original program back?")) return;
      b.setCode(original);
      store(original);
      if (b.output) b.output.textContent = "";
    });
    var copyBtn = el.querySelector('[data-act="copy"]');
    copyBtn.addEventListener("click", function () {
      function done() { copyBtn.textContent = "Copied"; setTimeout(function () { copyBtn.textContent = "Copy"; }, 1500); }
      function fallback() { b.editor.select(); document.execCommand("copy"); done(); }
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(b.editor.value).then(done, fallback);
      else fallback();
    });
    if (b.runBtn) b.runBtn.addEventListener("click", function () { run(b); });
    return b;
  }

  // ---------- output ----------
  var current = null;                       // box whose program is running
  var decoder = new TextDecoder();
  function write(text, cls) {
    var out = current ? current.output : null;
    if (!out) return;
    if (cls) {
      var span = document.createElement("span");
      span.className = cls;
      span.textContent = text;
      out.appendChild(span);
    } else {
      out.appendChild(document.createTextNode(text));
    }
  }
  window.ppShowImage = function (b64) {
    if (!current || !current.output) return;
    var img = document.createElement("img");
    img.src = "data:image/png;base64," + b64;
    img.alt = "Chart drawn by the program";
    img.className = "chart";
    current.output.appendChild(img);
    current.output.appendChild(document.createTextNode("\n"));
  };
  // sample inputs are offered as the default answer in the input box
  var sampleInputs = [];
  window.ppNextSample = function () { return sampleInputs.length ? sampleInputs.shift() : ""; };

  // ---------- Python ----------
  var SETUP = [
    "import builtins, sys, os, js",
    "def _pp_input(prompt=''):",
    "    prompt = str(prompt)",
    "    sys.stdout.write(prompt)",
    "    sys.stdout.flush()",
    "    answer = js.prompt(prompt if prompt.strip() else 'Input:', js.ppNextSample())",
    "    if answer is None:",
    "        answer = ''",
    "    sys.stdout.write(answer + '\\n')",
    "    return answer",
    "builtins.input = _pp_input",
    "os.makedirs('/home/pyodide/work', exist_ok=True)"
  ].join("\n");
  // plt.show() draws the chart as a picture inside the output box
  var MPL_SETUP = [
    "import os, io, base64, js, warnings",
    "os.environ['MPLBACKEND'] = 'Agg'",
    "import matplotlib",
    "matplotlib.use('Agg')",
    "import matplotlib.pyplot as _pp_plt",
    "from matplotlib import MatplotlibDeprecationWarning as _pp_mdw",
    "warnings.filterwarnings('ignore', category=_pp_mdw)",
    "def _pp_show(*args, **kwargs):",
    "    for num in _pp_plt.get_fignums():",
    "        buf = io.BytesIO()",
    "        _pp_plt.figure(num).savefig(buf, format='png', dpi=100, bbox_inches='tight')",
    "        js.ppShowImage(base64.b64encode(buf.getvalue()).decode())",
    "    _pp_plt.close('all')",
    "_pp_plt.show = _pp_show"
  ].join("\n");
  var mplReady = false;

  var pyPromise = null;
  function loadPython() {
    if (pyPromise) return pyPromise;
    pyPromise = new Promise(function (resolve, reject) {
      var s = document.createElement("script");
      s.src = PYODIDE_URL + "pyodide.js";
      s.onload = function () {
        window.loadPyodide({ indexURL: PYODIDE_URL }).then(function (py) {
          py.setStdout({ write: function (buf) { write(decoder.decode(buf, { stream: true })); return buf.length; } });
          py.setStderr({ write: function (buf) { write(decoder.decode(buf, { stream: true }), "err"); return buf.length; } });
          py.runPython(SETUP);
          resolve(py);
        }, reject);
      };
      s.onerror = function () { reject(new Error("Could not load Python. Check your internet connection and reload the page.")); };
      document.head.appendChild(s);
    });
    pyPromise.catch(function () { pyPromise = null; });
    return pyPromise;
  }

  function cleanError(msg) {
    var lines = String(msg).split("\n");
    var first = -1;
    for (var i = 0; i < lines.length; i++) {
      if (/File "(<exec>|main\.py)"/.test(lines[i])) { first = i; break; }
    }
    if (first < 0) return lines.filter(function (l) { return l.trim() !== ""; }).slice(-3).join("\n");
    return "Traceback (most recent call last):\n" +
      lines.slice(first).join("\n").replace(/<exec>/g, "main.py").replace(/\s+$/, "");
  }

  function setButtons(disabled) {
    boxes.forEach(function (b) { if (b.runBtn) b.runBtn.disabled = disabled; });
  }

  var running = false;
  var runCount = 0;
  function run(b) {
    if (running) return;
    running = true;
    setButtons(true);
    current = b;
    b.output.textContent = "";
    b.status.textContent = "Running…";
    sampleInputs = (PAGE.inputs || []).slice();
    var code = b.editor.value;
    var allCode = boxes.map(function (x) { return x.editor.value; }).join("\n");
    loadPython().then(function (py) {
      if (/matplotlib|numpy|scipy|sklearn|pandas/.test(allCode)) b.status.textContent = "Loading libraries… (first time can take a minute)";
      return py.loadPackagesFromImports(allCode, { messageCallback: function () {}, errorCallback: function (m) { write(m + "\n", "err"); } }).then(function () {
        b.status.textContent = "Running…";
        if (!mplReady && /matplotlib/.test(allCode)) { py.runPython(MPL_SETUP); mplReady = true; }
        // each run starts in a fresh, empty folder (so database files start empty)
        runCount += 1;
        var dir = "/home/pyodide/work/run" + runCount;
        py.FS.mkdirTree(dir);
        boxes.forEach(function (x) { if (x.file) py.FS.writeFile(dir + "/" + x.file, x.editor.value); });
        py.runPython("import os, sys, importlib\nos.chdir(" + JSON.stringify(dir) + ")\n" +
          "sys.path.insert(0, " + JSON.stringify(dir) + ")\nimportlib.invalidate_caches()\n" +
          boxes.filter(function (x) { return x.file; }).map(function (x) {
            return "sys.modules.pop(" + JSON.stringify(x.file.replace(/\.py$/, "")) + ", None)\n";
          }).join(""));
        var ns = py.globals.get("dict")();
        ns.set("__name__", "__main__");
        return py.runPythonAsync(code, { globals: ns, filename: "main.py" }).then(function () {
          ns.destroy();
        }, function (err) {
          ns.destroy();
          write(cleanError(err.message) + "\n", "err");
        });
      });
    }).catch(function (err) {
      write(String(err.message || err) + "\n", "err");
    }).then(function () {
      if (!b.output.childNodes.length) write("(The program printed nothing.)\n");
      b.status.textContent = "";
      current = null;
      running = false;
      setButtons(false);
    });
  }

  // ---------- start ----------
  var els = document.querySelectorAll("section.box");
  for (var i = 0; i < els.length; i++) boxes.push(setupBox(els[i], i));
  var firstRunnable = boxes.filter(function (b) { return b.runBtn; })[0];
  if (firstRunnable) firstRunnable.status.textContent = "Loading Python…";
  loadPython().then(function () {
    setButtons(false);
    if (firstRunnable) {
      firstRunnable.status.textContent = "Python is ready";
      setTimeout(function () { if (firstRunnable.status.textContent === "Python is ready") firstRunnable.status.textContent = ""; }, 2500);
    }
  }, function (err) {
    setButtons(false);
    if (firstRunnable) {
      firstRunnable.status.textContent = "";
      current = firstRunnable;
      write(String(err.message || err) + "\n", "err");
      current = null;
    }
  });
})();
