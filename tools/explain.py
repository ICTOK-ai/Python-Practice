"""Make the "Explanation" page parts for a program: line-by-line notes, a glossary of
functions, a dry run table and a simple flow diagram. Written for total beginners."""
import ast
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys

esc = lambda s: html.escape(str(s), quote=True)

# ---------------------------------------------------------------- glossary
GLOSSARY = {
    "print": "print() shows text or values on the screen. Items separated by commas are shown with a space between them.",
    "input": "input() shows a message, waits for the user to type something and press Enter, and gives back what was typed. The value is always text.",
    "int": "int() changes a value into a whole number, for example the text \"17\" becomes the number 17.",
    "float": "float() changes a value into a decimal number, for example \"1.7\" becomes 1.7.",
    "str": "str() changes a value into text, so it can be joined with other text using +.",
    "range": "range() makes a series of numbers. range(1, 11) gives 1, 2, 3 ... 10 (the last number is not included). range(1, 11, 2) jumps by 2.",
    "len": "len() tells how many items are in a list, tuple or string.",
    "round": "round(x, 2) rounds a number to 2 decimal places.",
    "sum": "sum() adds all the numbers in a list.",
    "max": "max() gives the largest value.",
    "min": "min() gives the smallest value.",
    "abs": "abs() gives the value without a minus sign.",
    "sorted": "sorted() gives a new list with the items in order.",
    "list": "list() makes a list from other items.",
    "type": "type() tells what kind of value something is (int, float, str ...).",
    "append": "append(x) adds x to the end of a list.",
    "insert": "insert(i, x) puts x into the list at position i. The items after it move one place.",
    "remove": "remove(x) deletes the first item equal to x from the list.",
    "pop": "pop() removes the last item of a list and gives it back. pop(0) removes the first item.",
    "sort": "sort() arranges the items of the list in order (small to large, or A to Z).",
    "reverse": "reverse() turns the list back to front.",
    "index": "index(x) tells the position of x in the list.",
    "count": "count(x) tells how many times x is in the list.",
    "lower": "lower() gives the text in small letters.",
    "upper": "upper() gives the text in capital letters.",
    "split": "split() cuts text into pieces and gives a list of the pieces.",
    "isdigit": "isdigit() is True when the text has only digits 0 to 9.",
    "put": "put(x) adds x to the back of the queue (enqueue).",
    "get": "get() removes the item at the front of the queue and gives it back (dequeue).",
    "empty": "empty() is True when the queue has no items.",
    "qsize": "qsize() tells how many items are in the queue.",
    "Queue": "Queue() makes a new empty queue (First In, First Out).",
    "mean": "statistics.mean() gives the average: add all values and divide by how many there are.",
    "median": "statistics.median() gives the middle value after the values are put in order.",
    "mode": "statistics.mode() gives the value that comes most often.",
    "pvariance": "statistics.pvariance() gives the variance: how far the values are spread from the mean.",
    "pstdev": "statistics.pstdev() gives the standard deviation: the square root of the variance.",
    "variance": "statistics.variance() gives the variance of a sample.",
    "stdev": "statistics.stdev() gives the standard deviation of a sample.",
    "randint": "random.randint(a, b) gives a random whole number from a to b.",
    "sample": "random.sample(list, k) picks k different items at random from the list.",
    "sqrt": "math.sqrt() gives the square root of a number.",
    "connect": "sqlite3.connect() opens (or makes) a database file and gives a connection to it.",
    "cursor": "cursor() gives a cursor. The cursor sends SQL commands to the database.",
    "execute": "execute() sends one SQL command to the database.",
    "commit": "commit() saves the changes in the database file.",
    "fetchall": "fetchall() gives all the rows that a SELECT command found, as a list.",
    "fetchone": "fetchone() gives the next row that a SELECT command found.",
    "close": "close() closes the connection to the database.",
    "rollback": "rollback() cancels the changes that were not saved yet.",
    "__init__": "__init__() is the constructor. It runs by itself when a new object is made, and gives the object its first values.",
    "self": "self means \"this object\". self.name is the name stored in this object.",
    "super": "super() lets a child class use the methods of its parent class.",
    "bar": "plt.bar() draws a bar chart.",
    "plot": "plt.plot() draws a line chart.",
    "xlabel": "plt.xlabel() writes the name under the x-axis.",
    "ylabel": "plt.ylabel() writes the name beside the y-axis.",
    "title": "plt.title() writes a heading on the chart.",
    "show": "plt.show() shows the chart on the screen.",
    "array": "np.array() makes a NumPy array (a fast list of numbers).",
    "fit": "fit() trains the model with the example data.",
    "predict": "predict() uses the trained model to guess new answers.",
    "LinearRegression": "LinearRegression() makes a model that draws the best straight line through the data.",
}
KEYWORDS = {
    "if": "if runs the indented lines below it only when its condition is True.",
    "elif": "elif means \"else if\": it checks another condition when the ones above were False.",
    "else": "else runs its lines when none of the conditions above were True.",
    "while": "while repeats its indented lines again and again as long as its condition is True.",
    "for": "for repeats its indented lines once for each item (or number) in a series.",
    "def": "def makes (defines) a function: a named block of code we can use again and again by calling its name.",
    "return": "return sends a value back from a function to the line that called it.",
    "class": "class is a blueprint (design) for making objects. Objects made from it have the same attributes and methods.",
    "import": "import brings in a module (a file of ready-made functions) so that we can use it.",
    "break": "break stops the loop at once.",
    "try": "try runs lines that may cause an error; if an error happens, the except part runs instead of the program stopping.",
    "and": "and is True only when both conditions are True.",
    "or": "or is True when at least one of the conditions is True.",
    "not": "not turns True into False and False into True.",
    "in": "in checks whether an item is inside a list or text.",
    "%": "% gives the remainder after dividing. 7 % 2 is 1, 8 % 2 is 0.",
    "//": "// divides and drops the decimal part. 7 // 2 is 3.",
    "**": "** means power. 2 ** 3 is 2 x 2 x 2 = 8.",
}

OPS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.FloorDiv: "//", ast.Mod: "%", ast.Pow: "**"}
OPWORDS = {ast.Add: "plus", ast.Sub: "minus", ast.Mult: "times", ast.Div: "divided by", ast.FloorDiv: "divided by (whole part only)",
           ast.Mod: "remainder after dividing by", ast.Pow: "to the power"}
CMPWORDS = {ast.Gt: "is greater than", ast.Lt: "is less than", ast.GtE: "is greater than or equal to",
            ast.LtE: "is less than or equal to", ast.Eq: "is equal to", ast.NotEq: "is not equal to",
            ast.In: "is in", ast.NotIn: "is not in"}


def src(node):
    return ast.unparse(node)


def words(node):
    """A condition in simple words."""
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        left = node.left
        right = node.comparators[0]
        op = type(node.ops[0])
        if isinstance(left, ast.BinOp) and isinstance(left.op, ast.Mod) and isinstance(right, ast.Constant) and right.value == 0 and op is ast.Eq:
            return f"{src(left.left)} divides exactly by {src(left.right)} (the remainder of {src(left.left)} ÷ {src(left.right)} is 0)"
        if isinstance(left, ast.BinOp) and isinstance(left.op, ast.Mod) and isinstance(right, ast.Constant) and right.value == 0 and op is ast.NotEq:
            return f"{src(left.left)} does not divide exactly by {src(left.right)} (the remainder is not 0)"
        return f"{src(left)} {CMPWORDS.get(op, src(node))} {src(right)}"
    if isinstance(node, ast.BoolOp):
        j = " and " if isinstance(node.op, ast.And) else " or "
        return j.join(words(v) for v in node.values)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return f"{src(node.operand)} is not True"
    return f"{src(node)} is True"


def describe_value(node):
    if isinstance(node, ast.Constant):
        return f"the text \"{node.value}\"" if isinstance(node.value, str) else f"the value {node.value!r}"
    if isinstance(node, ast.List):
        return f"a list of {len(node.elts)} items"
    if isinstance(node, ast.Tuple):
        return f"a tuple of {len(node.elts)} items"
    if isinstance(node, ast.Dict):
        return "a dictionary"
    if isinstance(node, ast.Call):
        return call_words(node, as_value=True)
    if isinstance(node, ast.BinOp):
        return f"the answer of {src(node)}"
    if isinstance(node, ast.Name):
        return f"the value of {node.id}"
    return f"the value of {src(node)}"


def input_call(node):
    """Return (prompt, conversion) when node is input(...), int(input(...)) or float(input(...))."""
    conv = None
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("int", "float") and node.args:
        conv = node.func.id
        node = node.args[0]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "input":
        prompt = node.args[0].value if node.args and isinstance(node.args[0], ast.Constant) else ""
        return prompt, conv
    return None


CTX = {"classes": {}, "funcs": {}}


def user_call(node, as_value):
    """Calls of classes and functions defined in the program itself."""
    f = node.func
    args = [src(a) for a in node.args]
    if isinstance(f, ast.Name) and f.id in CTX["classes"]:
        params = CTX["classes"][f.id]
        t = f"Makes a new object of the class {f.id}"
        if args:
            pairs = ", ".join(f"{p} = {a}" for p, a in zip(params, args))
            t += f". __init__ runs by itself and receives {pairs}"
        return t
    if isinstance(f, ast.Name) and f.id in CTX["funcs"]:
        params = CTX["funcs"][f.id]
        t = f"Calls (runs) the function {f.id}()"
        if args:
            t += ", sending " + ", ".join(f"{a} as {p}" if p else a for p, a in zip(params + [""] * len(args), args))
        return t + (". The value it returns" if as_value else ". The lines inside the function run now.")
    if isinstance(f, ast.Attribute) and f.attr in CTX["methods"] and f.attr not in GLOSSARY:
        t = f"Calls the method {f.attr}() of the object {src(f.value)}"
        if args:
            t += " with " + ", ".join(args)
        return t + ". The lines inside that method run now."
    return None


def call_words(node, as_value=False):
    uc = user_call(node, as_value)
    if uc and not as_value:
        return uc
    f = node.func
    name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else src(f)
    obj = src(f.value) if isinstance(f, ast.Attribute) else ""
    args = ", ".join(src(a) for a in node.args)
    if name == "print":
        if not node.args:
            return "Prints an empty line."
        parts = []
        for a in node.args:
            if isinstance(a, ast.Constant) and isinstance(a.value, str):
                parts.append(f"the text \"{a.value}\"")
            elif isinstance(a, ast.JoinedStr):
                parts.append("the text with the values put in")
            else:
                parts.append(f"the value of {src(a)}")
        end = ""
        for k in node.keywords:
            if k.arg == "end":
                end = " The next print continues on the same line (end=...)."
        return "Shows " + ", then ".join(parts) + " on the screen." + end
    if name == "append":
        return f"Adds {src(node.args[0])} to the end of the list {obj}." if node.args else ""
    if name == "insert" and len(node.args) == 2:
        return f"Puts {src(node.args[1])} into the list {obj} at position {src(node.args[0])}."
    if name == "remove":
        return f"Deletes {args} from the list {obj}."
    if name == "pop":
        return f"Removes {'the last item' if not node.args else 'the item at position ' + args} from {obj}" + (" and gives it back." if as_value else ".")
    if name == "sort":
        return f"Arranges the items of {obj} in order."
    if name == "put":
        return f"Adds {args} to the back of the queue {obj}."
    if name == "get" and obj:
        return f"Removes the item at the front of the queue {obj}" + (" and gives it back." if as_value else ".")
    if name == "execute" and node.args:
        sql = node.args[0].value if isinstance(node.args[0], ast.Constant) else src(node.args[0])
        sql = " ".join(str(sql).split())
        return f"Sends this SQL command to the database: {sql}"
    if name == "connect":
        return f"Opens the database file {args} (it is made if it does not exist)."
    if name == "commit":
        return "Saves the changes in the database."
    if name == "close":
        return "Closes the connection to the database."
    if name in GLOSSARY and not as_value:
        return f"Runs {src(node)}. ({GLOSSARY[name]})"
    if name in GLOSSARY and as_value:
        return f"the result of {src(node)}"
    if as_value:
        return f"the result of {src(node)}"
    if isinstance(f, ast.Attribute):
        return f"Calls the method {name}() of {obj}" + (f" with {args}." if args else ".")
    return f"Calls the function {name}()" + (f" with {args}." if args else ".")


def stmt_words(node):
    """Explanation of one statement (its first line)."""
    if isinstance(node, ast.Assign):
        target = ", ".join(src(t) for t in node.targets)
        v = node.value
        ic = input_call(v)
        if ic:
            prompt, conv = ic
            t = f"Shows the message \"{prompt}\" and waits for the user to type a value." if prompt else "Waits for the user to type a value."
            if conv == "int":
                t += f" int() changes it into a whole number. The number is stored in {target}."
            elif conv == "float":
                t += f" float() changes it into a decimal number. The number is stored in {target}."
            else:
                t += f" The text is stored in {target}."
            return t
        if isinstance(v, ast.BinOp) and isinstance(v.left, ast.Name) and len(node.targets) == 1 and src(node.targets[0]) == v.left.id:
            return f"Works out {src(v)} and stores the answer back in {target}, so {target} changes. (For example {target} = {target} + 1 makes it one more.)"
        if isinstance(v, ast.IfExp):
            return f"Short-hand if-else: if {words(v.test)}, {target} gets {src(v.body)}, otherwise {target} gets {src(v.orelse)}."
        if isinstance(v, ast.Call):
            uc = user_call(v, True)
            if uc and uc.startswith("Makes a new object"):
                return uc + f". The new object is stored in {target}."
            if uc:
                return uc + f" is stored in {target}."
            fn = v.func.id if isinstance(v.func, ast.Name) else v.func.attr if isinstance(v.func, ast.Attribute) else ""
            if fn in GLOSSARY:
                return f"Stores the result of {src(v)} in {target}. ({GLOSSARY[fn]})"
            return f"Stores {call_words(v, as_value=True)} in {target}."
        if isinstance(v, ast.Tuple) and isinstance(node.targets[0], ast.Tuple):
            return f"Stores {src(v)} in {target} (one value for each name)."
        if isinstance(v, (ast.BinOp, ast.BoolOp, ast.Compare, ast.Subscript)):
            return f"Works out {src(v)} and stores the answer in {target}."
        if target.startswith("self."):
            return f"Stores {describe_value(v)} inside this object as {target}, so the object remembers it."
        return f"Stores {describe_value(v)} in the variable {target}."
    if isinstance(node, ast.AugAssign):
        op = OPS.get(type(node.op), "?")
        return f"Short form of {src(node.target)} = {src(node.target)} {op} {src(node.value)}: changes {src(node.target)}."
    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
        return call_words(node.value)
    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
        return "A text written on its own lines (here used as a comment). Python does not use it."
    if isinstance(node, ast.If):
        return f"Checks whether {words(node.test)}. If this is True, the indented lines below run."
    if isinstance(node, ast.While):
        return f"Loop: checks whether {words(node.test)}. While this is True, the indented lines below run again and again."
    if isinstance(node, ast.For):
        it = node.iter
        if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "range":
            a = [src(x) for x in it.args]
            if len(a) == 1:
                rng = f"0 up to {a[0]} - 1"
            elif len(a) == 2:
                rng = f"{a[0]} up to {a[1]} - 1"
            else:
                rng = f"{a[0]} up to {a[1]} - 1, jumping by {a[2]}"
            return f"Loop: {src(node.target)} takes each number from {rng}, one by one. The indented lines run once for each number."
        return f"Loop: takes each item of {src(it)} one by one and stores it in {src(node.target)}. The indented lines run once for each item."
    if isinstance(node, ast.FunctionDef):
        params = ", ".join(a.arg for a in node.args.args)
        if node.name == "__init__":
            return f"Defines the constructor __init__. It runs by itself when a new object is made. It receives {params}."
        if params.startswith("self"):
            return f"Defines a method named {node.name}() that every object of the class can use" + (f". It receives {params}." if params != "self" else ".")
        return f"Defines a function named {node.name}" + (f" that receives {params}." if params else " with no inputs.") + " The indented lines are its body; they run only when the function is called."
    if isinstance(node, ast.ClassDef):
        base = f" It is a child of {', '.join(src(b) for b in node.bases)} and gets all its methods." if node.bases else ""
        return f"Defines a class (a blueprint for objects) named {node.name}.{base}"
    if isinstance(node, ast.Return):
        return f"Sends the value of {src(node.value)} back to the line that called the function." if node.value else "Leaves the function."
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        names = ", ".join(a.name for a in node.names)
        mod = node.module if isinstance(node, ast.ImportFrom) else names
        if isinstance(node, ast.ImportFrom):
            return f"Brings in {names} from the module {mod}, so we can use it."
        al = [a.asname for a in node.names if a.asname]
        return f"Brings in the module {mod}, so we can use its functions." + (f" We will call it by the short name {al[0]}." if al else "")
    if isinstance(node, ast.Break):
        return "Stops the loop at once."
    if isinstance(node, ast.Pass):
        return "Does nothing (a place holder)."
    if isinstance(node, ast.Try):
        return "Tries the indented lines. If an error happens, the except part runs instead of the program stopping."
    return ""


def explain_lines(code):
    """List of (line number, line text, explanation)."""
    lines = code.rstrip("\n").split("\n")
    notes = {}
    try:
        tree = ast.parse(code)
    except SyntaxError:
        tree = None
    CTX["classes"], CTX["funcs"], CTX["methods"] = {}, {}, set()
    if tree:
        for n in ast.walk(tree):
            if isinstance(n, ast.ClassDef):
                init = [m for m in n.body if isinstance(m, ast.FunctionDef) and m.name == "__init__"]
                CTX["classes"][n.name] = [a.arg for a in init[0].args.args[1:]] if init else []
                for m in n.body:
                    if isinstance(m, ast.FunctionDef):
                        CTX["methods"].add(m.name)
        for n in tree.body:
            if isinstance(n, ast.FunctionDef):
                CTX["funcs"][n.name] = [a.arg for a in n.args.args]
        # classes whose __init__ is inherited from a parent
        for n in ast.walk(tree):
            if isinstance(n, ast.ClassDef) and not CTX["classes"][n.name] and n.bases:
                b = src(n.bases[0])
                CTX["classes"][n.name] = CTX["classes"].get(b, [])
    if tree:
        for node in ast.walk(tree):
            if isinstance(node, ast.stmt):
                w = stmt_words(node)
                if w and node.lineno not in notes:
                    notes[node.lineno] = w
                # else / elif lines
                if isinstance(node, ast.If) and node.orelse:
                    first = node.orelse[0]
                    for i in range(node.body[-1].end_lineno, first.lineno):
                        t = lines[i].strip() if i < len(lines) else ""
                        if t.startswith("else"):
                            notes[i + 1] = "else: runs the indented lines below when the condition(s) above were False."
                        elif t.startswith("elif") and isinstance(first, ast.If):
                            notes[i + 1] = f"elif (else if): when the condition above was False, checks whether {words(first.test)}."
                    if isinstance(first, ast.If) and lines[first.lineno - 1].strip().startswith("elif"):
                        notes[first.lineno] = f"elif (else if): when the condition above was False, checks whether {words(first.test)}."
                if isinstance(node, ast.Try):
                    for h in node.handlers:
                        notes[h.lineno] = f"except: runs only if an error happened in the try part" + (f"; the error message is stored in {h.name}." if h.name else ".")
                    if node.finalbody:
                        for i in range(len(lines)):
                            if lines[i].strip().startswith("finally") and i + 1 < node.finalbody[0].lineno:
                                notes[i + 1] = "finally: these lines run at the end in every case, error or no error."
    out = []
    for i, ln in enumerate(lines, 1):
        t = ln.strip()
        if not t:
            continue
        note = notes.get(i, "")
        if t.startswith("#"):
            note = "A comment: a note for people. Python does not run it."
        elif "#" in t and note and not t.startswith(("'", '"')):
            pass
        if not note:
            # a continuation of the line above (long statement)
            note = "(this line is part of the statement above)" if out else ""
        out.append((i, ln, note))
    return out


def glossary(code):
    """Functions, methods and keywords used in the code, explained."""
    found = []
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return found
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            n = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
            if n:
                names.add(n)
        if isinstance(node, ast.FunctionDef) and node.name == "__init__":
            names.add("__init__")
        if isinstance(node, ast.arg) and node.arg == "self":
            names.add("self")
    kw = []
    for node in ast.walk(tree):
        if isinstance(node, ast.If):
            kw.append("if")
        elif isinstance(node, ast.While):
            kw.append("while")
        elif isinstance(node, ast.For):
            kw.append("for")
        elif isinstance(node, ast.FunctionDef):
            kw.append("def")
        elif isinstance(node, ast.Return):
            kw.append("return")
        elif isinstance(node, ast.ClassDef):
            kw.append("class")
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            kw.append("import")
        elif isinstance(node, ast.Break):
            kw.append("break")
        elif isinstance(node, ast.Try):
            kw.append("try")
        elif isinstance(node, ast.BoolOp):
            kw.append("and" if isinstance(node.op, ast.And) else "or")
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            kw.append("not")
        elif isinstance(node, ast.Compare) and any(isinstance(o, (ast.In, ast.NotIn)) for o in node.ops):
            kw.append("in")
        elif isinstance(node, ast.BinOp) and type(node.op) in (ast.Mod, ast.FloorDiv, ast.Pow):
            kw.append(OPS[type(node.op)])
    if any(isinstance(n, ast.If) for n in ast.walk(tree)):
        if "elif" in code:
            kw.append("elif")
        if re.search(r"^\s*else\s*:", code, re.M):
            kw.append("else")
    seen = set()
    for k in kw:
        if k in KEYWORDS and k not in seen:
            seen.add(k)
            found.append((k, KEYWORDS[k]))
    order = ["print", "input", "int", "float", "str"]
    for n in order + sorted(names - set(order)):
        if n in names and n in GLOSSARY and n not in seen:
            seen.add(n)
            found.append((n + ("()" if n not in ("self",) else ""), GLOSSARY[n]))
    return found


# ---------------------------------------------------------------- dry run
TRACER = r'''
import sys, json, io, builtins, os
os.environ["MPLBACKEND"] = "Agg"
CODE = open("main.py").read()
INPUTS = json.loads(sys.argv[1])
CONDS = {int(k): v for k, v in json.loads(sys.argv[2]).items()}
CLASSES = set(json.loads(sys.argv[3]))
steps = []
out = io.StringIO()
real_stdout = sys.stdout
sys.stdout = out
def _input(m=""):
    v = INPUTS.pop(0) if INPUTS else "7"
    print(str(m) + v)
    return v
builtins.input = _input
SIMPLE = (int, float, str, bool, type(None))
def show(v, depth=0):
    if isinstance(v, SIMPLE):
        return repr(v)
    if isinstance(v, (list, tuple)) and depth < 2 and len(v) <= 12:
        inner = ", ".join(show(x, depth + 1) for x in v)
        return "[" + inner + "]" if isinstance(v, list) else "(" + inner + ("," if len(v) == 1 else "") + ")"
    return None
last = {}
last_step = {}
MAX = 40
def snapshot(frame):
    d = {}
    for k, v in frame.f_locals.items():
        if k.startswith("__") or k in ("builtins",):
            continue
        sv = show(v)
        if sv is not None:
            d[k] = sv
        elif hasattr(v, "__dict__") and not callable(v) and type(v).__module__ == "__main__":
            if k == "self":
                for ak, av in vars(v).items():
                    s2 = show(av)
                    d["self." + ak] = s2 if s2 is not None else "object"
            else:
                d[k] = "object of " + type(v).__name__
    return d
def tracer(frame, event, arg):
    if frame.f_code.co_filename != "main.py":
        return tracer
    if frame.f_code.co_name in CLASSES:
        return tracer          # class body: skip
    if event == "call":
        last.pop(id(frame), None)
        last_step.pop(id(frame), None)
        return tracer
    if event in ("line", "return"):
        key = id(frame)
        cur = snapshot(frame)
        new_frame = key not in last and frame.f_code.co_name != "<module>"
        prev = last.get(key, {})
        if key in last_step:
            st = last_step.pop(key)
            st["changes"].update({k: v for k, v in cur.items() if prev.get(k) != v})
        last[key] = cur
        if event == "line" and len(steps) < MAX:
            st = {"line": frame.f_lineno, "func": frame.f_code.co_name, "_o": len(out.getvalue()),
                  "changes": ({k: v for k, v in cur.items() if not k.startswith("self.")} if new_frame else {})}
            if steps:
                steps[-1]["output"] = out.getvalue()[steps[-1].pop("_o"):] if "_o" in steps[-1] else steps[-1].get("output", "")
            if frame.f_lineno in CONDS:
                try:
                    st["check"] = CONDS[frame.f_lineno] + "  →  " + str(bool(eval(CONDS[frame.f_lineno], frame.f_globals, frame.f_locals)))
                except Exception:
                    pass
            steps.append(st)
            last_step[key] = st
        elif event == "line" and steps and "_o" in steps[-1]:
            steps[-1]["output"] = out.getvalue()[steps[-1].pop("_o"):]
    return tracer
err = None
sys.settrace(tracer)
try:
    exec(compile(CODE, "main.py", "exec"), {"__name__": "__main__"})
except Exception as e:
    err = type(e).__name__ + ": " + str(e)
sys.settrace(None)
for st in steps:
    if "_o" in st:
        st["output"] = out.getvalue()[st.pop("_o"):]
    st.setdefault("output", "")
sys.stdout = real_stdout
print(json.dumps({"steps": steps, "full_output": out.getvalue(), "error": err, "truncated": len(steps) >= MAX}))
'''


def dry_run(code, inputs, files=None):
    tmp = "/tmp/pp-dry"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    with open(os.path.join(tmp, "main.py"), "w") as f:
        f.write(code)
    for name, text in (files or {}).items():
        with open(os.path.join(tmp, name), "w") as f:
            f.write(text)
    with open("/tmp/pp-tracer.py", "w") as f:
        f.write(TRACER)
    conds = {}
    classes = []
    try:
        for n in ast.walk(ast.parse(code)):
            if isinstance(n, (ast.If, ast.While)):
                conds[n.test.lineno] = src(n.test)
            if isinstance(n, ast.ClassDef):
                classes.append(n.name)
    except SyntaxError:
        pass
    r = subprocess.run([sys.executable, "/tmp/pp-tracer.py", json.dumps(list(inputs)), json.dumps(conds), json.dumps(classes)], cwd=tmp,
                       capture_output=True, text=True, timeout=60)
    try:
        return json.loads(r.stdout.strip().split("\n")[-1])
    except Exception:
        return None


# ---------------------------------------------------------------- flow diagram
def short(t, n=46):
    t = " ".join(t.split())
    return t if len(t) <= n else t[: n - 1] + "…"


def node_label(node):
    if isinstance(node, ast.Assign):
        ic = input_call(node.value)
        if ic:
            return "io", f"Input {', '.join(src(t) for t in node.targets)}"
        return "box", short(src(node))
    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
        c = node.value
        if isinstance(c.func, ast.Name) and c.func.id == "print":
            return "io", short("Print " + ", ".join(src(a) for a in c.args))
        return "box", short(src(node))
    return "box", short(src(node))


def flow_items(body):
    """Turn statements into flow items, merging simple runs into one box."""
    items = []
    for node in body:
        if isinstance(node, ast.If):
            items.append(("if", node))
        elif isinstance(node, (ast.While, ast.For)):
            items.append(("loop", node))
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue
        else:
            kind, label = node_label(node)
            if items and items[-1][0] == kind and kind in ("box", "io") and len(items[-1][1]) < 3:
                items[-1][1].append(label)
            else:
                items.append((kind, [label]))
    return items


def if_html(node):
    test = short(src(node.test), 40)
    if len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If):
        no = if_html(node.orelse[0])
    elif node.orelse:
        no = flow_html_body(node.orelse, arrows=False)
    else:
        no = '<div class="fl-skip">(nothing)</div>'
    return (f'<div class="fl-dia"><span>{esc(test)} ?</span></div><div class="fl-split">'
            f'<div class="fl-col"><div class="fl-yes">True ↓</div>{flow_html_body(node.body, arrows=False)}</div>'
            f'<div class="fl-col"><div class="fl-no">False ↓</div>{no}</div></div>')


def flow_html_body(body, arrows=True):
    h = []
    for kind, data in flow_items(body):
        if kind in ("box", "io"):
            h.append(f'<div class="fl-{kind}">' + "<br>".join(esc(x) for x in data) + '</div>')
            h.append('<div class="fl-arrow">↓</div>')
        elif kind == "if":
            h.append(if_html(data) + '<div class="fl-arrow">↓</div>')
        elif kind == "loop":
            node = data
            if isinstance(node, ast.While):
                test = short(src(node.test), 40) + " ?"
            else:
                test = f"next {src(node.target)} in {short(src(node.iter), 28)} ?"
            h.append(f'<div class="fl-loop"><div class="fl-dia"><span>{esc(test)}</span></div>'
                     '<div class="fl-yes">True ↓ (repeat)</div>' + flow_html_body(node.body)
                     + '<div class="fl-back">↺ go back to the check</div></div>'
                     '<div class="fl-no">False: leave the loop ↓</div>')
    if not arrows and h and h[-1] == '<div class="fl-arrow">↓</div>':
        h.pop()
    return "".join(h)


def flow_html(code):
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return ""
    has = any(isinstance(n, (ast.If, ast.While, ast.For)) for n in tree.body)
    if not has:
        return ""
    return ('<div class="flow"><div class="fl-oval">Start</div><div class="fl-arrow">↓</div>'
            + flow_html_body(tree.body) + '<div class="fl-oval">End</div></div>')
