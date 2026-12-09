// Runs the page's Python code in the browser with Pyodide.
// Each page defines ORIGINAL_CODE and PAGE_KEY before loading this file.
(function () {
  "use strict";
  var PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";
  var STORE_KEY = "pp-code:" + PAGE_KEY;

  var editor = document.getElementById("code");
  var gutter = document.getElementById("gutter");
  var output = document.getElementById("output");
  var runBtn = document.getElementById("run");
  var resetBtn = document.getElementById("reset");
  var copyBtn = document.getElementById("copy");
  var statusEl = document.getElementById("status");
  var savedEl = document.getElementById("saved");

  // ---------- editor ----------
  function getStored() {
    try { return localStorage.getItem(STORE_KEY); } catch (e) { return null; }
  }
  function store(v) {
    try {
      if (v === ORIGINAL_CODE) localStorage.removeItem(STORE_KEY);
      else localStorage.setItem(STORE_KEY, v);
    } catch (e) { /* private mode: ignore */ }
    showSaved();
  }
  function showSaved() {
    savedEl.textContent = editor.value === ORIGINAL_CODE ? "" :
      "You have changed this program. Your version is kept on this device only. Press Reset to get the original back.";
  }
  function updateGutter() {
    var n = editor.value.split("\n").length;
    var s = "";
    for (var i = 1; i <= n; i++) s += i + "\n";
    gutter.textContent = s;
    gutter.scrollTop = editor.scrollTop;
  }
  function fitHeight() {
    var lines = editor.value.split("\n").length;
    var lh = parseFloat(getComputedStyle(editor).lineHeight) || 22;
    editor.style.height = Math.max(220, Math.min(lines * lh + 40, 640)) + "px";
  }
  function setCode(v) {
    editor.value = v;
    updateGutter();
    fitHeight();
    showSaved();
  }

  var stored = getStored();
  setCode(stored !== null ? stored : ORIGINAL_CODE);

  var saveTimer = null;
  editor.addEventListener("input", function () {
    updateGutter();
    clearTimeout(saveTimer);
    saveTimer = setTimeout(function () { store(editor.value); }, 400);
  });
  editor.addEventListener("scroll", function () { gutter.scrollTop = editor.scrollTop; });

  function insertText(text) {
    var start = editor.selectionStart, end = editor.selectionEnd;
    editor.setRangeText(text, start, end, "end");
    editor.dispatchEvent(new Event("input"));
  }
  editor.addEventListener("keydown", function (e) {
    if (e.key === "Tab" && !e.shiftKey && !e.ctrlKey && !e.altKey && !e.metaKey) {
      e.preventDefault();
      insertText("    ");
    } else if (e.key === "Enter" && !e.shiftKey && !e.ctrlKey && !e.altKey && !e.metaKey) {
      // keep the indentation of the current line; add 4 spaces after a colon
      var pos = editor.selectionStart;
      var lineStart = editor.value.lastIndexOf("\n", pos - 1) + 1;
      var line = editor.value.slice(lineStart, pos);
      var indent = line.match(/^[ \t]*/)[0];
      if (/:\s*(#.*)?$/.test(line)) indent += "    ";
      e.preventDefault();
      insertText("\n" + indent);
    } else if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      run();
    }
  });

  resetBtn.addEventListener("click", function () {
    if (editor.value !== ORIGINAL_CODE && !window.confirm("Remove your changes and get the original program back?")) return;
    setCode(ORIGINAL_CODE);
    store(ORIGINAL_CODE);
    output.textContent = "";
  });

  copyBtn.addEventListener("click", function () {
    function done() { copyBtn.textContent = "Copied"; setTimeout(function () { copyBtn.textContent = "Copy"; }, 1500); }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(editor.value).then(done, function () { editor.select(); document.execCommand("copy"); done(); });
    } else { editor.select(); document.execCommand("copy"); done(); }
  });

  // ---------- output ----------
  var decoder = new TextDecoder();
  function write(text, cls) {
    if (cls) {
      var span = document.createElement("span");
      span.className = cls;
      span.textContent = text;
      output.appendChild(span);
    } else {
      output.appendChild(document.createTextNode(text));
    }
  }

  // ---------- Python ----------
  var SETUP = [
    "import builtins, sys, os, js",
    "def _pp_input(prompt=''):",
    "    prompt = str(prompt)",
    "    sys.stdout.write(prompt)",
    "    sys.stdout.flush()",
    "    answer = js.prompt(prompt if prompt.strip() else 'Input:')",
    "    if answer is None:",
    "        answer = ''",
    "    sys.stdout.write(answer + '\\n')",
    "    return answer",
    "builtins.input = _pp_input",
    "os.makedirs('/home/pyodide/work', exist_ok=True)"
  ].join("\n");

  // plt.show() draws the chart as a picture inside the output box
  var MPL_SETUP = [
    "import os, io, base64, js",
    "os.environ['MPLBACKEND'] = 'Agg'",
    "import matplotlib",
    "matplotlib.use('Agg')",
    "import matplotlib.pyplot as _pp_plt",
    "def _pp_show(*args, **kwargs):",
    "    for num in _pp_plt.get_fignums():",
    "        buf = io.BytesIO()",
    "        _pp_plt.figure(num).savefig(buf, format='png', dpi=100, bbox_inches='tight')",
    "        js.ppShowImage(base64.b64encode(buf.getvalue()).decode())",
    "    _pp_plt.close('all')",
    "_pp_plt.show = _pp_show",
    "import warnings",
    "from matplotlib import MatplotlibDeprecationWarning as _pp_mdw",
    "warnings.filterwarnings('ignore', category=_pp_mdw)"
  ].join("\n");
  var mplReady = false;
  window.ppShowImage = function (b64) {
    var img = document.createElement("img");
    img.src = "data:image/png;base64," + b64;
    img.alt = "Chart drawn by the program";
    img.className = "chart";
    output.appendChild(img);
    output.appendChild(document.createTextNode("\n"));
  };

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

  var running = false;
  var runCount = 0;
  function run() {
    if (running) return;
    running = true;
    runBtn.disabled = true;
    output.textContent = "";
    statusEl.textContent = "Running…";
    var code = editor.value;
    loadPython().then(function (py) {
      if (/matplotlib|numpy|scipy|sklearn|pandas/.test(code)) statusEl.textContent = "Loading libraries… (first time can take a minute)";
      return py.loadPackagesFromImports(code, { messageCallback: function () {}, errorCallback: function (m) { write(m + "\n", "err"); } }).then(function () {
        statusEl.textContent = "Running…";
        if (!mplReady && /matplotlib/.test(code)) { py.runPython(MPL_SETUP); mplReady = true; }
        // each run starts in a fresh, empty folder (so database files start empty)
        runCount += 1;
        py.runPython("import os\nd = '/home/pyodide/work/run" + runCount + "'\nos.makedirs(d, exist_ok=True)\nos.chdir(d)");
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
      if (!output.childNodes.length) write("(The program printed nothing.)\n");
      statusEl.textContent = "";
      running = false;
      runBtn.disabled = false;
    });
  }
  runBtn.addEventListener("click", run);

  // start loading Python straight away so Run is quick
  loadPython().then(function () {
    statusEl.textContent = "Python is ready";
    runBtn.disabled = false;
    setTimeout(function () { if (statusEl.textContent === "Python is ready") statusEl.textContent = ""; }, 2500);
  }, function (err) {
    statusEl.textContent = "";
    write(String(err.message || err) + "\n", "err");
    runBtn.disabled = false;
  });
})();
