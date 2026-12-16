"""Diagnose learner code WITHOUT executing it.

Layer 1: ast.parse() reports real SyntaxError / IndentationError from CPython's
parser (certain).  Layer 2: small static-analysis rules predict NameError,
TypeError and IndexError for common beginner patterns (heuristic).  No exec(),
eval() or compile-and-run is used anywhere.
"""
from __future__ import annotations

import ast
import builtins
import difflib
import re
import warnings
from dataclasses import dataclass, field

MAX_CHARS = 5000
MAX_LINES = 200
BLOCK_KEYWORDS = ("if", "elif", "else", "for", "while", "def", "class", "try", "except", "finally", "with")
BUILTIN_NAMES = set(dir(builtins)) | {"__name__", "__file__", "__doc__", "__package__", "__spec__", "__loader__"}
NUMERIC = {"int", "float", "bool"}
SEQ = {"str", "list", "tuple"}


@dataclass
class Finding:
    error_type: str
    misconception_id: str | None
    line: int | None
    python_message: str
    evidence: str
    source: str  # "parser" (certain) or "static-analysis" (heuristic)


@dataclass
class Diagnosis:
    status: str  # ok | error_found | invalid_input
    findings: list[Finding] = field(default_factory=list)
    note: str = ""

    @property
    def primary(self) -> Finding | None:
        return self.findings[0] if self.findings else None


# --------------------------------------------------------------------- parser layer
def _classify_parse_error(e: SyntaxError) -> tuple[str, str | None, str]:
    msg = (e.msg or "").lower()
    text = (e.text or "").strip()
    if isinstance(e, IndentationError):
        if "expected an indented block" in msg:
            return "IndentationError", "M_BlockIndentOptional", "The block under the header has no indented body."
        return "IndentationError", "M_IndentIsCosmetic", "A line is indented inconsistently with its block."
    if any(k in msg for k in ("never closed", "unmatched", "unterminated", "does not match opening",
                              "unexpected eof", "eol while", "unexpected end")):
        return "SyntaxError", "M_DelimitersAutoClose", "A bracket or quotation mark is not closed (or has no partner)."
    if "expected ':'" in msg:
        return "SyntaxError", "M_ColonOptional", "A block header is missing its colon."
    if re.match(r"^\s*(?:if|elif|while)\b[^#]*?(?<![=!<>:])=(?!=)", text) and (
            "maybe you meant" in msg or "invalid syntax" in msg or "cannot assign" in msg):
        return "SyntaxError", "M_AssignmentIsComparison", "A single = is used inside a condition."
    first = text.split(" ")[0].rstrip(":") if text else ""
    code_part = text.split("#")[0].rstrip()
    if "invalid syntax" in msg and first in BLOCK_KEYWORDS and not code_part.endswith(":"):
        return "SyntaxError", "M_ColonOptional", "A block header is missing its colon."
    return "SyntaxError", None, "The code does not follow Python's grammar here."


# ------------------------------------------------------------------- name analysis
def _bound_names(nodes) -> set[str]:
    """Names bound in this scope (not descending into nested scopes)."""
    out: set[str] = set()

    def visit(n):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
            for d in n.decorator_list:
                visit(d)
            return
        if isinstance(n, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            return
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            out.add(n.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                out.add((a.asname or a.name).split(".")[0])
        elif isinstance(n, ast.ExceptHandler) and n.name:
            out.add(n.name)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            out.update(n.names)
        for c in ast.iter_child_nodes(n):
            visit(c)

    for n in nodes:
        visit(n)
    return out


def _params(fn) -> set[str]:
    a = fn.args
    names = [x.arg for x in a.posonlyargs + a.args + a.kwonlyargs]
    if a.vararg:
        names.append(a.vararg.arg)
    if a.kwarg:
        names.append(a.kwarg.arg)
    return set(names)


class _NameChecker:
    def __init__(self, tree: ast.Module):
        self.tree = tree
        self.findings: list[Finding] = []
        self.reported: set[str] = set()
        self.module_bound = _bound_names(tree.body)
        self.func_locals: set[str] = set()
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.func_locals |= _bound_names(n.body) | _params(n)
                for g in ast.walk(n):  # 'global x' makes x module-level
                    if isinstance(g, ast.Global):
                        self.module_bound |= set(g.names)
        self.defined: set[str] = set()

    def run(self) -> list[Finding]:
        for n in ast.walk(self.tree):
            if isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names):
                return []
        self._block(self.tree.body, "module", set())
        return self.findings

    # -- helpers
    def _report(self, name: str, line: int, scope_names: set[str], at_module: bool):
        if name in self.reported:
            return
        self.reported.add(name)
        candidates = (self.module_bound | scope_names | BUILTIN_NAMES) - {name}
        lower = {c.lower(): c for c in candidates}
        if name in self.func_locals and name not in self.module_bound and at_module:
            mid, ev = "M_ScopeLeak", f"'{name}' is created inside a function, so it does not exist outside it."
        elif name.lower() in lower or difflib.get_close_matches(name, list(candidates), n=1, cutoff=0.8):
            match = lower.get(name.lower()) or difflib.get_close_matches(name, list(candidates), n=1, cutoff=0.8)[0]
            mid, ev = "M_SpellingCaseTolerated", f"'{name}' was never defined; did you mean '{match}'?"
        else:
            mid, ev = "M_UseBeforeDefinition", f"'{name}' is used at line {line} before any assignment has run."
        self.findings.append(Finding("NameError", mid, line, f"NameError: name '{name}' is not defined", ev, "static-analysis"))

    def _load(self, name: str, line: int, scope):
        kind, local = scope
        if name in BUILTIN_NAMES:
            return
        if kind == "module":
            if name in self.defined:
                return
            self._report(name, line, set(), True)
        else:
            if name in local or name in self.module_bound:
                return
            self._report(name, line, local, False)

    def _expr(self, node, scope):
        if node is None:
            return
        if isinstance(node, ast.Name):
            if isinstance(node.ctx, ast.Load):
                self._load(node.id, node.lineno, scope)
            return
        if isinstance(node, ast.Lambda):
            inner = (scope[0] if scope[0] != "module" else "func", set(scope[1]) | {a.arg for a in node.args.args})
            self._expr(node.body, ("func", inner[1]))
            return
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            local = set(scope[1])
            for g in node.generators:
                self._expr(g.iter, scope if scope[0] == "module" else ("func", local))
                local |= _bound_names([ast.Expr(g.target)]) | {n.id for n in ast.walk(g.target) if isinstance(n, ast.Name)}
            sc = ("func", local | (self.defined if scope[0] == "module" else set()))
            for g in node.generators:
                for c in g.ifs:
                    self._expr(c, sc)
            for part in ([node.key, node.value] if isinstance(node, ast.DictComp) else [node.elt]):
                self._expr(part, sc)
            return
        for c in ast.iter_child_nodes(node):
            self._expr(c, scope)

    def _bind(self, names, scope):
        if scope[0] == "module":
            self.defined |= set(names)
        else:
            scope[1].update(names)

    def _block(self, stmts, kind, local):
        scope = (kind, local)
        for s in stmts:
            self._stmt(s, scope)

    def _stmt(self, s, scope):
        kind, local = scope
        if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in s.decorator_list:
                self._expr(d, scope)
            for d in s.args.defaults + [x for x in s.args.kw_defaults if x]:
                self._expr(d, scope)
            self._bind({s.name}, scope)
            fl = _bound_names(s.body) | _params(s)
            self._block(s.body, "func", fl)
            return
        if isinstance(s, ast.ClassDef):
            for b in s.bases:
                self._expr(b, scope)
            self._bind({s.name}, scope)
            inner_defined = set(self.defined)
            saved = self.defined
            self.defined = inner_defined
            self._block(s.body, kind, local)
            self.defined = saved
            return
        if isinstance(s, ast.Assign):
            self._expr(s.value, scope)
            for t in s.targets:
                self._targets(t, scope)
            return
        if isinstance(s, ast.AnnAssign):
            self._expr(s.value, scope)
            self._targets(s.target, scope)
            return
        if isinstance(s, ast.AugAssign):
            self._expr(ast.Name(id=s.target.id, ctx=ast.Load(), lineno=s.lineno) if isinstance(s.target, ast.Name) else s.target, scope)
            self._expr(s.value, scope)
            return
        if isinstance(s, (ast.For, ast.AsyncFor)):
            self._expr(s.iter, scope)
            self._targets(s.target, scope)
            self._block(s.body, kind, local)
            self._block(s.orelse, kind, local)
            return
        if isinstance(s, (ast.With, ast.AsyncWith)):
            for it in s.items:
                self._expr(it.context_expr, scope)
                if it.optional_vars is not None:
                    self._targets(it.optional_vars, scope)
            self._block(s.body, kind, local)
            return
        if isinstance(s, (ast.If, ast.While)):
            self._expr(s.test, scope)
            self._block(s.body, kind, local)
            self._block(s.orelse, kind, local)
            return
        if isinstance(s, ast.Try):
            self._block(s.body, kind, local)
            for h in s.handlers:
                if h.type:
                    self._expr(h.type, scope)
                if h.name:
                    self._bind({h.name}, scope)
                self._block(h.body, kind, local)
            self._block(s.orelse, kind, local)
            self._block(s.finalbody, kind, local)
            return
        if isinstance(s, (ast.Import, ast.ImportFrom)):
            self._bind({(a.asname or a.name).split(".")[0] for a in s.names}, scope)
            return
        if isinstance(s, (ast.Global, ast.Nonlocal, ast.Pass, ast.Break, ast.Continue)):
            return
        for c in ast.iter_child_nodes(s):
            self._expr(c, scope)

    def _targets(self, t, scope):
        for n in ast.walk(t):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                self._bind({n.id}, scope)
            elif isinstance(n, (ast.Attribute, ast.Subscript)):
                pass
        # evaluate sub-expressions of attribute/subscript targets (e.g. data[i] = 1)
        for n in ast.walk(t):
            if isinstance(n, (ast.Subscript, ast.Attribute)):
                self._expr(n.value, scope)
                if isinstance(n, ast.Subscript):
                    self._expr(n.slice, scope)
                break


# ------------------------------------------------------ type and index analysis
def _t(info):
    return info[0] if info else None


def _tbase(t):
    return "str" if t == "input_str" else t


def _group(t):
    return "num" if t in NUMERIC else t


class _FlowChecker:
    """Straight-line abstract interpretation: tracks simple types and list lengths."""

    def __init__(self):
        self.findings: list[Finding] = []

    # env: name -> (type, length|None)
    def _add(self, et, mid, line, msg, ev):
        self.findings.append(Finding(et, mid, line, f"{et}: {msg}", ev, "static-analysis"))

    @staticmethod
    def _merge(a, b):
        return {k: v for k, v in a.items() if k in b and b[k] == v}

    def run(self, tree):
        self._block(tree.body, {})
        return self.findings

    def _block(self, stmts, env):
        for s in stmts:
            self._stmt(s, env)

    def _stmt(self, s, env):
        if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
            env[s.name] = ("function", None)
            self._block(s.body, {})
        elif isinstance(s, ast.ClassDef):
            env[s.name] = ("function", None)
        elif isinstance(s, ast.Assign):
            info = self._expr(s.value, env)
            for t in s.targets:
                if isinstance(t, ast.Name):
                    if info:
                        env[t.id] = info
                    else:
                        env.pop(t.id, None)
                else:
                    for n in ast.walk(t):
                        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                            env.pop(n.id, None)
                    self._expr_target(t, env)
        elif isinstance(s, ast.AnnAssign):
            info = self._expr(s.value, env) if s.value else None
            if isinstance(s.target, ast.Name):
                env[s.target.id] = info if info else env.pop(s.target.id, None)
                if not info:
                    env.pop(s.target.id, None)
        elif isinstance(s, ast.AugAssign):
            self._expr(s.value, env)
            if isinstance(s.target, ast.Name):
                cur = env.get(s.target.id)
                right = self._expr(s.value, env, quiet=True)
                self._binop(s.op, cur, right, s.lineno, s.value, quiet_dupes=True)
                env.pop(s.target.id, None)
        elif isinstance(s, (ast.If,)):
            self._expr(s.test, env)
            a, b = dict(env), dict(env)
            for n in ast.walk(s.test):  # a guard such as 'if items:' makes the length unknown inside
                if isinstance(n, ast.Name) and n.id in a:
                    a[n.id] = (a[n.id][0], None)
                    b[n.id] = (b[n.id][0], None)
            self._block(s.body, a)
            self._block(s.orelse, b)
            merged = self._merge(a, b)
            env.clear(); env.update(merged)
        elif isinstance(s, (ast.For, ast.AsyncFor)):
            self._for(s, env)
        elif isinstance(s, ast.While):
            self._expr(s.test, env)
            self._while_pattern(s, env)
            body = dict(env)
            self._block(s.body, body)
            merged = self._merge(env, body)
            env.clear(); env.update(merged)
        elif isinstance(s, ast.Try):
            for part in ([s.body] + [h.body for h in s.handlers] + [s.orelse, s.finalbody]):
                sub = dict(env)
                self._block(part, sub)
            for n in ast.walk(s):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                    env.pop(n.id, None)
        elif isinstance(s, (ast.With, ast.AsyncWith)):
            for it in s.items:
                self._expr(it.context_expr, env)
            self._block(s.body, env)
            for n in ast.walk(s):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                    env.pop(n.id, None)
        elif isinstance(s, (ast.Import, ast.ImportFrom)):
            for a in s.names:
                env.pop((a.asname or a.name).split(".")[0], None)
        elif isinstance(s, ast.Delete):
            for t in s.targets:
                base = t.value if isinstance(t, ast.Subscript) else t
                if isinstance(base, ast.Name):
                    env.pop(base.id, None)
        else:
            for c in ast.iter_child_nodes(s):
                if isinstance(c, ast.expr):
                    self._expr(c, env)

    def _expr_target(self, t, env):
        if isinstance(t, ast.Subscript):
            self._expr(t, env)

    # -- loops
    def _for(self, s, env):
        it = s.iter
        itinfo = self._expr(it, env)
        if _tbase(_t(itinfo)) in ("int", "float", "bool", "none"):
            self._add("TypeError", "M_OperationUnsupportedByType", s.lineno,
                      f"'{_t(itinfo)}' object is not iterable",
                      f"A for loop needs a sequence, but this value is a {_t(itinfo)}.")
        self._range_pattern(s, env)
        body = dict(env)
        for n in ast.walk(s.target):
            if isinstance(n, ast.Name):
                body.pop(n.id, None)
        self._block(s.body, body)
        self._block(s.orelse, dict(env))
        for n in ast.walk(s):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                env.pop(n.id, None)

    @staticmethod
    def _len_of(node):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "len" \
                and len(node.args) == 1 and isinstance(node.args[0], ast.Name):
            return node.args[0].id
        return None

    def _range_pattern(self, s, env):
        if not (isinstance(s.iter, ast.Call) and isinstance(s.iter.func, ast.Name) and s.iter.func.id == "range"
                and s.iter.args and isinstance(s.target, ast.Name)):
            return
        upper = s.iter.args[-1] if len(s.iter.args) > 1 else s.iter.args[0]
        if isinstance(upper, ast.BinOp) and isinstance(upper.op, ast.Add) and isinstance(upper.right, ast.Constant) \
                and isinstance(upper.right.value, int) and upper.right.value >= 1:
            seq = self._len_of(upper.left)
            if seq:
                for n in ast.walk(ast.Module(body=s.body, type_ignores=[])):
                    if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) and n.value.id == seq \
                            and isinstance(n.slice, ast.Name) and n.slice.id == s.target.id:
                        self._add("IndexError", "M_OffByOneIndex", n.lineno, "list index out of range",
                                  f"The loop reaches i = len({seq}), but the last valid index is len({seq}) - 1.")
                        return

    def _while_pattern(self, s, env):
        t = s.test
        if isinstance(t, ast.Compare) and len(t.ops) == 1 and isinstance(t.ops[0], ast.LtE) \
                and isinstance(t.left, ast.Name) and self._len_of(t.comparators[0]):
            seq, idx = self._len_of(t.comparators[0]), t.left.id
            for n in ast.walk(ast.Module(body=s.body, type_ignores=[])):
                if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) and n.value.id == seq \
                        and isinstance(n.slice, ast.Name) and n.slice.id == idx:
                    self._add("IndexError", "M_OffByOneIndex", n.lineno, "list index out of range",
                              f"'while {idx} <= len({seq})' lets {idx} reach len({seq}), one past the last index.")
                    return

    # -- expressions
    def _expr(self, node, env, quiet=False):
        if node is None:
            return None
        if isinstance(node, ast.Constant):
            v = node.value
            if isinstance(v, bool): return ("bool", None)
            if isinstance(v, int): return ("int", None)
            if isinstance(v, float): return ("float", None)
            if isinstance(v, str): return ("str", len(v))
            if v is None: return ("none", None)
            return None
        if isinstance(node, ast.JoinedStr):
            return ("str", None)
        if isinstance(node, ast.List):
            for e in node.elts: self._expr(e, env, quiet)
            return ("list", None if any(isinstance(e, ast.Starred) for e in node.elts) else len(node.elts))
        if isinstance(node, ast.Tuple):
            for e in node.elts: self._expr(e, env, quiet)
            return ("tuple", None if any(isinstance(e, ast.Starred) for e in node.elts) else len(node.elts))
        if isinstance(node, ast.Dict):
            for e in list(node.keys) + list(node.values):
                if e is not None: self._expr(e, env, quiet)
            return ("dict", None)
        if isinstance(node, ast.Name):
            return env.get(node.id)
        if isinstance(node, ast.BinOp):
            l = self._expr(node.left, env, quiet)
            r = self._expr(node.right, env, quiet)
            return self._binop(node.op, l, r, node.lineno, node, quiet)
        if isinstance(node, ast.Compare):
            return self._compare(node, env, quiet)
        if isinstance(node, ast.Call):
            return self._call(node, env, quiet)
        if isinstance(node, ast.Subscript):
            return self._subscript(node, env, quiet)
        if isinstance(node, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            return None
        for c in ast.iter_child_nodes(node):
            if isinstance(c, ast.expr):
                self._expr(c, env, quiet)
        return None

    def _call(self, node, env, quiet):
        arg_infos = [self._expr(a, env, quiet) for a in node.args]
        for k in node.keywords:
            self._expr(k.value, env, quiet)
        f = node.func
        if isinstance(f, ast.Name):
            name = f.id
            cur = env.get(name)
            if cur and _tbase(cur[0]) in ("int", "float", "bool", "str", "list", "dict", "tuple", "none") and not quiet:
                self._add("TypeError", "M_OperationUnsupportedByType", node.lineno,
                          f"'{_tbase(cur[0])}' object is not callable",
                          f"'{name}' holds a {_tbase(cur[0])}, so name(...) cannot call it.")
            if cur is None or cur[0] == "function":
                if name == "input": return ("input_str", None)
                if name in ("int", "len"): self._len_arg(name, arg_infos, node, quiet); return ("int", None)
                if name == "float": return ("float", None)
                if name == "str": return ("str", None)
                if name == "list": return ("list", None)
                if name == "bool": return ("bool", None)
            if name not in ("len", "print"):
                for a in node.args:
                    if isinstance(a, ast.Name):
                        env[a.id] = (env[a.id][0], None) if a.id in env else None
                        if env[a.id] is None:
                            env.pop(a.id)
        elif isinstance(f, ast.Attribute):
            if isinstance(f.value, ast.Name) and f.value.id in env:
                env[f.value.id] = (env[f.value.id][0], None)  # method may change length
            else:
                self._expr(f.value, env, quiet)
        return None

    def _len_arg(self, name, infos, node, quiet):
        if name == "len" and infos and infos[0] and _tbase(infos[0][0]) in ("int", "float", "bool") and not quiet:
            self._add("TypeError", "M_OperationUnsupportedByType", node.lineno,
                      f"object of type '{infos[0][0]}' has no len()", "len() needs a sequence, not a number.")

    def _subscript(self, node, env, quiet):
        self._expr(node.slice, env, quiet)
        base = None
        if isinstance(node.value, ast.Name):
            base = env.get(node.value.id)
        else:
            self._expr(node.value, env, quiet)
        if not base or quiet:
            return None
        t, n = _tbase(base[0]), base[1]
        name = node.value.id
        if t in ("int", "float", "bool", "none"):
            self._add("TypeError", "M_OperationUnsupportedByType", node.lineno, f"'{t}' object is not subscriptable",
                      f"'{name}' holds a {t}; only sequences such as lists and strings can be indexed.")
            return None
        idx = node.slice
        c = None
        if isinstance(idx, ast.Constant) and isinstance(idx.value, int) and not isinstance(idx.value, bool):
            c = idx.value
        elif isinstance(idx, ast.UnaryOp) and isinstance(idx.op, ast.USub) and isinstance(idx.operand, ast.Constant) \
                and isinstance(idx.operand.value, int):
            c = -idx.operand.value
        kind = {"list": "list", "tuple": "tuple", "str": "string"}.get(t)
        if kind is None:
            return None
        if self._len_of(idx) == name:
            self._add("IndexError", "M_OffByOneIndex", node.lineno, f"{kind} index out of range",
                      f"{name}[len({name})] is one past the last valid index.")
        elif c is not None and n is not None and (c >= n or c < -n):
            if n == 0:
                mid, ev = "M_UncheckedIndexRange", f"{name} is empty here, so index {c} does not exist."
            elif c == n or c == -(n + 1):
                mid, ev = "M_OffByOneIndex", f"{name} has {n} item(s), so valid indexes are 0 to {n - 1}; index {c} is just outside."
            else:
                mid, ev = "M_UncheckedIndexRange", f"{name} has only {n} item(s) here, so index {c} does not exist."
            self._add("IndexError", mid, node.lineno, f"{kind} index out of range", ev)
        return ("str", None) if t == "str" and c is not None else None

    def _compare(self, node, env, quiet):
        left = self._expr(node.left, env, quiet)
        for op, comp in zip(node.ops, node.comparators):
            right = self._expr(comp, env, quiet)
            if isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) and left and right and not quiet:
                a, b = _tbase(left[0]), _tbase(right[0])
                if (a == "str" and b in NUMERIC) or (b == "str" and a in NUMERIC):
                    sym = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}[type(op)]
                    mid = "M_InputIsNumber" if "input_str" in (left[0], right[0]) else "M_MixedTypeOperands"
                    self._add("TypeError", mid, node.lineno, f"'{sym}' not supported between instances of '{a}' and '{b}'",
                              "Text and numbers cannot be ordered with < or >; convert one side first.")
            left = right
        return ("bool", None)

    def _binop(self, op, l, r, line, node, quiet=False, quiet_dupes=False):
        if not l or not r:
            return None
        a, b = _tbase(l[0]), _tbase(r[0])
        sym = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.FloorDiv: "//", ast.Pow: "**", ast.Mod: "%"}.get(type(op))
        if sym is None or "function" in (a, b) or quiet:
            return None
        known = NUMERIC | SEQ | {"dict", "none"}
        if a not in known or b not in known:
            return None
        from_input = "input_str" in (l[0], r[0])
        mid = "M_InputIsNumber" if from_input else "M_MixedTypeOperands"
        ev = ("input() gives text, so this arithmetic mixes text and a number." if from_input
              else f"This line combines a {a} with a {b}; Python does not convert between them automatically.")
        if sym == "+":
            if _group(a) == _group(b) and a in (NUMERIC | SEQ):
                return ("float" if "float" in (a, b) else (a if a in SEQ else "int"), None)
            msg = (f'can only concatenate {a} (not "{b}") to {a}' if a in ("str", "list", "tuple")
                   else f"unsupported operand type(s) for +: '{a}' and '{b}'")
            self._add("TypeError", mid, line, msg, ev)
            return None
        if sym == "*":
            if a in NUMERIC and b in NUMERIC:
                return ("float" if "float" in (a, b) else "int", None)
            if (a in SEQ and b in ("int", "bool")) or (b in SEQ and a in ("int", "bool")):
                return (a if a in SEQ else b, None)
            msg = (f"can't multiply sequence by non-int of type '{b}'" if a in SEQ and b not in SEQ
                   else f"can't multiply sequence by non-int of type '{b}'" if a in SEQ
                   else f"unsupported operand type(s) for *: '{a}' and '{b}'")
            self._add("TypeError", mid, line, msg, ev)
            return None
        if sym == "%":
            if a == "str":
                return ("str", None)
            if a in NUMERIC and b in NUMERIC:
                return ("float" if "float" in (a, b) else "int", None)
        elif a in NUMERIC and b in NUMERIC:
            return ("float" if sym == "/" or "float" in (a, b) else "int", None)
        self._add("TypeError", mid, line, f"unsupported operand type(s) for {sym}: '{a}' and '{b}'", ev)
        return None


# --------------------------------------------------------------------- public API
def diagnose(code) -> Diagnosis:
    if not isinstance(code, str):
        return Diagnosis("invalid_input", note="Code must be text.")
    if not code.strip():
        return Diagnosis("invalid_input", note="Please enter or select some Python code first.")
    if "\x00" in code:
        return Diagnosis("invalid_input", note="The code contains an invalid null character.")
    if len(code) > MAX_CHARS or code.count("\n") + 1 > MAX_LINES:
        return Diagnosis("invalid_input", note=f"Please keep examples under {MAX_LINES} lines / {MAX_CHARS} characters.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(code, filename="<learner>", mode="exec")
    except SyntaxError as e:  # includes IndentationError and TabError
        et, mid, ev = _classify_parse_error(e)
        name = type(e).__name__
        finding = Finding(et, mid, e.lineno, f"{name}: {e.msg}", ev, "parser")
        return Diagnosis("error_found", [finding])
    except (RecursionError, MemoryError, ValueError, OverflowError):
        return Diagnosis("invalid_input", note="That code is too complex to analyse safely.")

    findings = _NameChecker(tree).run() + _FlowChecker().run(tree)
    findings.sort(key=lambda f: (f.line or 0))
    if not findings:
        return Diagnosis("ok", note="No supported error category was detected. The code parses, and none of the "
                                    "static checks for NameError, TypeError or IndexError fired (nothing was run).")
    return Diagnosis("error_found", findings[:5])
