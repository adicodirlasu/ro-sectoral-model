"""
Compilator autonom Markdown + LaTeX + Mermaid + PNG 300 DPI -> PDF vectorial
folosind binarul nativ macOS CoreGraphics/CoreText (/tmp/ro_pdf_renderer).
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Tuple


LATEX_SYMBOLS: List[Tuple[str, str]] = [
    (r"\varepsilon", "ε"), (r"\vartheta", "ϑ"), (r"\varphi", "φ"),
    (r"\alpha", "α"), (r"\beta", "β"), (r"\gamma", "γ"), (r"\delta", "δ"),
    (r"\epsilon", "ε"), (r"\zeta", "ζ"), (r"\eta", "η"), (r"\theta", "θ"),
    (r"\iota", "ι"), (r"\kappa", "κ"), (r"\lambda", "λ"), (r"\mu", "μ"),
    (r"\nu", "ν"), (r"\xi", "ξ"), (r"\pi", "π"), (r"\rho", "ρ"),
    (r"\sigma", "σ"), (r"\tau", "τ"), (r"\upsilon", "υ"), (r"\phi", "φ"),
    (r"\chi", "χ"), (r"\psi", "ψ"), (r"\omega", "ω"),
    (r"\Delta", "Δ"), (r"\Gamma", "Γ"), (r"\Lambda", "Λ"), (r"\Omega", "Ω"),
    (r"\Phi", "Φ"), (r"\Pi", "Π"), (r"\Psi", "Ψ"), (r"\Sigma", "Σ"), (r"\Theta", "Θ"),
    (r"\ell", "ℓ"), (r"\mid", " | "), (r"\|", "‖"),
    (r"\mathbb{R}", "ℝ"), (r"\mathbb{E}", "𝔼"), (r"\mathbb{1}", "𝟙"),
    (r"\mathbb{I}", "𝕀"), (r"\mathbb{P}", "ℙ"), (r"\mathbb{V}", "𝕍"),
    (r"\mathcal{N}", "𝒩"), (r"\mathcal{C}", "𝒞"), (r"\mathcal{V}", "𝒱"), (r"\mathcal{M}", "ℳ"),
    (r"\mathcal{D}", "𝒟"), (r"\mathcal{F}", "ℱ"), (r"\mathcal{H}", "ℋ"), (r"\mathcal{L}", "ℒ"),
    (r"\mathcal{X}", "𝒳"), (r"\mathcal{I}", "ℐ"), (r"\mathcal{Y}", "𝒴"),
    (r"\top", "⊤"), (r"\propto", "∝"), (r"\odot", "⊙"), (r"\forall", "∀"),
    (r"\infty", "∞"), (r"\sum", "∑"), (r"\prod", "∏"), (r"\int", "∫"),
    (r"\sqrt", "√"), (r"\cdots", "…"), (r"\ldots", "…"), (r"\dots", "…"),
    (r"\cdot", "·"), (r"\times", "×"), (r"\pm", "±"), (r"\mp", "∓"),
    (r"\le", "≤"), (r"\ge", "≥"), (r"\neq", "≠"), (r"\approx", "≈"), (r"\equiv", "≡"),
    (r"\sim", "~"), (r"\in", "∈"), (r"\notin", "∉"), (r"\subset", "⊂"),
    (r"\Rightarrow", "⇒"), (r"\Leftrightarrow", "⇔"), (r"\rightarrow", "→"),
    (r"\leftarrow", "←"), (r"\to", "→"), (r"\mapsto", "↦"),
    (r"\circ", "°"), (r"\arg\min", "argmin"), (r"\arg\max", "argmax"),
    (r"\operatorname{diag}", "diag"), (r"\operatorname{tr}", "tr"), (r"\operatorname{Tr}", "Tr"),
    (r"\operatorname{Var}", "Var"), (r"\operatorname{Cov}", "Cov"),
    (r"\operatorname{plim}", "plim"), (r"\operatorname{sign}", "sign"),
    (r"\operatorname{Quantile}", "Quantile"), (r"\diag", "diag"), (r"\Tr", "Tr"), (r"\Var", "Var"),
    (r"\log", "log"), (r"\exp", "exp"), (r"\max", "max"), (r"\min", "min"),
    (r"\lceil", "⌈"), (r"\rceil", "⌉"), (r"\lfloor", "⌊"), (r"\rfloor", "⌋"),
    (r"\left", ""), (r"\right", ""), (r"\big", ""), (r"\Big", ""), (r"\!", ""),
    (r"\,", " "), (r"\;", " "), (r"\quad", "   "), (r"\qquad", "     "),
    (r"\ ", " "), (r"\%", "%"), (r"\_", "_"), (r"\{", "{"), (r"\}", "}"),
]


def _extract_braced(s: str, start: int) -> Tuple[str, int]:
    depth, i = 0, start
    while i < len(s):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return s[start + 1 : i], i + 1
        i += 1
    return s[start + 1 :], len(s)


def _replace_macro_1arg(s: str, macro: str, transform) -> str:
    idx, out, pat = 0, [], macro + "{"
    while idx < len(s):
        pos = s.find(pat, idx)
        if pos == -1:
            out.append(s[idx:])
            break
        out.append(s[idx:pos])
        arg, end = _extract_braced(s, pos + len(macro))
        out.append(transform(arg))
        idx = end
    return "".join(out)


def _replace_frac(s: str) -> str:
    for macro in (r"\dfrac", r"\frac"):
        idx, out, pat = 0, [], macro + "{"
        while idx < len(s):
            pos = s.find(pat, idx)
            if pos == -1:
                out.append(s[idx:])
                break
            out.append(s[idx:pos])
            num, end1 = _extract_braced(s, pos + len(macro))
            if end1 < len(s) and s[end1] == "{":
                den, end2 = _extract_braced(s, end1)
                num_c = _replace_frac(num).strip()
                den_c = _replace_frac(den).strip()
                num_f = f"({num_c})" if any(op in num_c for op in "+- ") and not (num_c.startswith("(") and num_c.endswith(")")) else num_c
                den_f = f"({den_c})" if any(op in den_c for op in "+- ") and not (den_c.startswith("(") and den_c.endswith(")")) else den_c
                out.append(f"{num_f} / {den_f}")
                idx = end2
            else:
                out.append(num)
                idx = end1
        s = "".join(out)
    return s


def _replace_accent(s: str, macro: str, comb: str, special: Dict[str, str]) -> str:
    def _tr(arg: str) -> str:
        a = arg.strip()
        if a in special:
            return special[a]
        a_clean = re.sub(r"\\(mathbf|boldsymbol|text|mathrm)\{([^{}]+)\}", r"\2", a)
        if len(a_clean) == 1:
            return a_clean + comb
        return f"({a_clean}){comb}" if comb else a_clean
    return _replace_macro_1arg(s, macro, _tr)


def latex_to_text_preserve_scripts(expr: str) -> str:
    s = expr.strip()
    s = s.replace(r"\{", "⟪LB⟫").replace(r"\}", "⟪RB⟫")
    s = s.replace(r"\%", "%").replace(r"\_", "⟪US⟫")
    s = _replace_frac(s)
    for m in (r"\text", r"\mathrm"):
        s = _replace_macro_1arg(s, m, lambda a: a.replace("_", "⟪US⟫"))
    s = _replace_accent(s, r"\widehat", "\u0302", {"y": "ŷ", "g": "ĝ", "q": "q̂", "r": "r̂", "W": "Ŵ", "Y": "Ŷ", "V": "V̂", "b": "b̂", "β": "β̂", r"\beta": "β̂", r"\mathbf{W}": "Ŵ", r"\mathbf{b}": "b̂", r"\boldsymbol{\phi}": "φ̂", r"\mathbf{c}": "ĉ"})
    s = _replace_accent(s, r"\widetilde", "\u0303", {"y": "ỹ", "b": "b̃", "Y": "Ỹ", "L": "L̃", "x": "x̃", "c": "c̃", "g": "g̃", r"\mathbf{c}": "c̃"})
    s = _replace_macro_1arg(s, r"\overline", lambda a: a.strip() + "\u0304" if len(a.strip()) == 1 else a.strip())
    s = _replace_accent(s, r"\hat", "\u0302", {"y": "ŷ", "g": "ĝ", "q": "q̂", "r": "r̂", "W": "Ŵ", "Y": "Ŷ", "d": "d̄", "γ": "γ̂", r"\gamma": "γ̂", r"\beta": "β̂"})
    s = _replace_accent(s, r"\tilde", "\u0303", {"y": "ỹ", "b": "b̃", "Y": "Ỹ", "c": "c̃", "g": "g̃"})
    s = _replace_accent(s, r"\bar", "\u0304", {"y": "ȳ", "Y": "Ȳ", "d": "d̄"})
    s = _replace_accent(s, r"\mathbf", "", {})
    s = _replace_accent(s, r"\boldsymbol", "", {})
    s = _replace_accent(s, r"\textbf", "", {})
    s = re.sub(r"\\\\\[\d+pt\]", "  ;  ", s)
    for k, v in sorted(LATEX_SYMBOLS, key=lambda kv: -len(kv[0])):
        if k in s:
            s = s.replace(k, v)
    s = re.sub(r"\\([a-zA-Z]+)", r"\1", s)
    s = s.replace("⟪LB⟫", "{").replace("⟪RB⟫", "}").replace("⟪US⟫", "_")
    s = re.sub(r"[ \t]{2,}", "  ", s).strip()
    return s


def latex_to_runs(expr: str, italic: bool = False, bold: bool = False, color: Optional[str] = None) -> List[Dict]:
    s = latex_to_text_preserve_scripts(expr)
    runs: List[Dict] = []
    buf: List[str] = []

    def flush():
        if buf:
            r: Dict = {"text": "".join(buf)}
            if bold:
                r["bold"] = True
            if italic:
                r["italic"] = True
            if color:
                r["color"] = color
            runs.append(r)
            buf.clear()

    i = 0
    while i < len(s):
        ch = s[i]
        if ch in ("_", "^") and i + 1 < len(s):
            sv = -1 if ch == "_" else 1
            if s[i + 1] == "{":
                inner, end = _extract_braced(s, i + 1)
                inner = inner.replace("{", "").replace("}", "")
                flush()
                r = {"text": inner, "script": sv}
                if bold:
                    r["bold"] = True
                if color:
                    r["color"] = color
                runs.append(r)
                i = end
                continue
            elif s[i + 1].isalnum() or s[i + 1] in "*-+ijktmnhpαβγδεζηθλμσ⊤°":
                flush()
                r = {"text": s[i + 1], "script": sv}
                if bold:
                    r["bold"] = True
                if color:
                    r["color"] = color
                runs.append(r)
                i += 2
                continue
        if ch in ("{", "}"):
            if ch == "{" and ("∈" in s or "…" in s or "," in s[i : i + 18]):
                buf.append(ch)
            elif ch == "}" and "{" in "".join(buf[-24:]):
                buf.append(ch)
            i += 1
            continue
        buf.append(ch)
        i += 1
    flush()
    return runs


def format_bmatrix(tex: str) -> Optional[str]:
    if r"\begin{bmatrix}" not in tex:
        return None
    # Handle multiple bmatrix blocks on one line (e.g. KKT system)
    if tex.count(r"\begin{bmatrix}") > 1:
        parts = []
        pos = 0
        while True:
            st = tex.find(r"\begin{bmatrix}", pos)
            if st == -1:
                tail = latex_to_text_preserve_scripts(tex[pos:]).strip()
                if tail:
                    parts.append([tail])
                break
            pre = latex_to_text_preserve_scripts(tex[pos:st]).strip()
            if pre:
                parts.append([pre])
            en = tex.find(r"\end{bmatrix}", st)
            body = tex[st + len(r"\begin{bmatrix}") : en].strip()
            rows_raw = [r.strip() for r in re.split(r"\\\\", body) if r.strip()]
            grid = [[latex_to_text_preserve_scripts(c).replace("{", "").replace("}", "").strip() for c in r.split("&")] for r in rows_raw]
            ncols = max(len(r) for r in grid)
            cw = [max((len(r[j]) if j < len(r) else 1) for r in grid) for j in range(ncols)]
            nr = len(grid)
            block_lines = []
            for ri, r in enumerate(grid):
                lb = "⎡" if ri == 0 else ("⎣" if ri == nr - 1 else "⎢")
                rb = "⎤" if ri == 0 else ("⎦" if ri == nr - 1 else "⎥")
                row_s = "  ".join((r[j] if j < len(r) else "").center(cw[j]) for j in range(ncols))
                block_lines.append(f"{lb} {row_s} {rb}")
            parts.append(block_lines)
            pos = en + len(r"\end{bmatrix}")
        max_h = max(len(p) for p in parts)
        out_lines = []
        for r_i in range(max_h):
            line_chunks = []
            for p in parts:
                pad_top = (max_h - len(p)) // 2
                w = max(len(x) for x in p)
                if pad_top <= r_i < pad_top + len(p):
                    line_chunks.append(p[r_i - pad_top].ljust(w))
                else:
                    line_chunks.append(" " * w)
            out_lines.append("  ".join(line_chunks))
        return "\n".join(out_lines)

    m = re.search(r"(.*?)\\begin\{bmatrix\}(.*?)\\end\{bmatrix\}(.*)", tex, flags=re.S)
    if not m:
        return None
    prefix = re.sub(r"_\{([^}]+)\}", r"_\1", latex_to_text_preserve_scripts(m.group(1)).strip())
    body = m.group(2).strip()
    suffix = re.sub(r"_\{([^}]+)\}", r"_\1", latex_to_text_preserve_scripts(m.group(3)).strip())
    rows_raw = [r.strip() for r in re.split(r"\\\\", body) if r.strip()]
    grid = [[latex_to_text_preserve_scripts(c).replace("{", "").replace("}", "").strip() for c in r.split("&")] for r in rows_raw]
    ncols = max(len(r) for r in grid)
    col_w = [max((len(r[j]) if j < len(r) else 1) for r in grid) for j in range(ncols)]
    nrows = len(grid)
    mid = nrows // 2
    pref_pad = " " * (len(prefix) + 1) if prefix else ""
    lines = []
    for i, r in enumerate(grid):
        lb = "⎡" if i == 0 else ("⎣" if i == nrows - 1 else "⎢")
        rb = "⎤" if i == 0 else ("⎦" if i == nrows - 1 else "⎥")
        row_s = "  ".join((r[j] if j < len(r) else "").center(col_w[j]) for j in range(ncols))
        if i == mid and prefix:
            lines.append(f"{prefix} {lb} {row_s} {rb}" + (f" {suffix}" if suffix else ""))
        else:
            lines.append(f"{pref_pad}{lb} {row_s} {rb}")
    return "\n".join(lines)


def parse_display_math(tex: str) -> Dict:
    mat = format_bmatrix(tex)
    if mat is not None:
        return {"type": "matrix_box", "code": mat}
    s = re.sub(r"\\begin\{aligned\}|\\end\{aligned\}", "", tex.strip())
    def _rep_cases(match: re.Match) -> str:
        items = [it.strip().replace("&", "  ") for it in re.split(r"\\\\(?:\[\d+pt\])?", match.group(1)) if it.strip()]
        return "{ " + "  ;  ".join(items) + " }"
    s = re.sub(r"\\begin\{cases\}(.*?)\\end\{cases\}", _rep_cases, s, flags=re.S)
    raw_lines = [ln.strip() for ln in re.split(r"\\\\(?:\[\d+pt\])?", s) if ln.strip()]
    lines_runs = [latex_to_runs(ln.replace("&", " ").strip(), italic=False, color="#0F172A") for ln in raw_lines]
    return {"type": "math_box", "lines": [lr for lr in lines_runs if lr]}


INLINE_TOKEN_RE = re.compile(r"(`[^`]+`|\*\*(?:(?!\*\*).)+\*\*|\[[^\]]+\]\([^)]+\)|\$[^$\n]+\$|\*[^*\n]+\*)")


def _split_gfm_row(row_str: str) -> List[str]:
    s = row_str.strip().strip("|")
    cells, cur, in_code = [], [], False
    for ch in s:
        if ch == "`":
            in_code = not in_code
            cur.append(ch)
        elif ch == "|" and not in_code:
            cells.append("".join(cur).strip())
            cur.clear()
        else:
            cur.append(ch)
    cells.append("".join(cur).strip())
    return cells


def parse_inline(text: str, base_bold: bool = False, base_italic: bool = False, base_color: Optional[str] = None) -> List[Dict]:
    text = text.replace("<br/>", "\n").replace("<br>", "\n")
    runs: List[Dict] = []
    for p in INLINE_TOKEN_RE.split(text):
        if not p:
            continue
        if p.startswith("`") and p.endswith("`") and len(p) >= 2:
            r: Dict = {"text": p[1:-1], "mono": True}
            if base_bold:
                r["bold"] = True
            if base_color:
                r["color"] = base_color
            runs.append(r)
        elif p.startswith("**") and p.endswith("**") and len(p) >= 4:
            runs.extend(parse_inline(p[2:-2], base_bold=True, base_italic=base_italic, base_color=base_color))
        elif p.startswith("*") and p.endswith("*") and len(p) >= 2:
            runs.extend(parse_inline(p[1:-1], base_bold=base_bold, base_italic=True, base_color=base_color))
        elif p.startswith("[") and "](" in p and p.endswith(")"):
            runs.extend(parse_inline(p[1 : p.index("](")], base_bold=base_bold, base_italic=base_italic, base_color="#1D5B9B"))
        elif p.startswith("$") and p.endswith("$") and len(p) >= 2:
            runs.extend(latex_to_runs(p[1:-1], italic=False, bold=base_bold, color=base_color or "#0F2C59"))
        else:
            r = {"text": p}
            if base_bold:
                r["bold"] = True
            if base_italic:
                r["italic"] = True
            if base_color:
                r["color"] = base_color
            runs.append(r)
    return runs


def parse_mermaid(code: str) -> Dict:
    lines = [ln.strip() for ln in code.splitlines() if ln.strip()]
    direction = "LR" if lines and ("LR" in lines[0] or "RL" in lines[0]) else "TD"
    nodes: Dict[str, str] = {}
    edges: List[Dict] = []
    node_pat = re.compile(r'([A-Za-z0-9_]+)\["([^"]+)"\]')

    def _reg(raw: str) -> str:
        raw = raw.strip()
        m = node_pat.match(raw)
        if m:
            nid, lbl = m.group(1), m.group(2).replace("<br/>", "\n").replace("<br>", "\n")
            nodes[nid] = lbl
            return nid
        nid = re.sub(r"[^A-Za-z0-9_]", "", raw)
        if nid and nid not in nodes:
            nodes[nid] = nid
        return nid

    edge_pat = re.compile(r'^(.*?)\s*(-->|-\.->\|"[^"]*"\||-\.->)\s*(.*)$')
    for ln in lines[1:]:
        m = edge_pat.match(ln)
        if m:
            fid, tid = _reg(m.group(1)), _reg(m.group(3))
            if fid and tid:
                edges.append({"from": fid, "to": tid, "dashed": m.group(2).startswith("-.")})
        elif node_pat.match(ln):
            _reg(ln)

    adj = {nid: [] for nid in nodes}
    indeg = {nid: 0 for nid in nodes}
    for e in edges:
        if e["from"] in adj and e["to"] in adj and e["to"] != e["from"]:
            adj[e["from"]].append(e["to"])
            indeg[e["to"]] += 1
    layers = {nid: 0 for nid in nodes}
    q = deque([nid for nid, d in indeg.items() if d == 0])
    visited = 0
    while q and visited < len(nodes) * 4:
        u = q.popleft()
        visited += 1
        for v in adj[u]:
            if layers[v] < layers[u] + 1 <= 7:
                layers[v] = layers[u] + 1
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    return {"type": "diagram", "direction": direction, "nodes": [{"id": nid, "label": lbl, "layer": layers.get(nid, 0)} for nid, lbl in nodes.items()], "edges": edges}


def parse_markdown_to_blocks(md_text: str, base_dir: Optional[Path] = None) -> List[Dict]:
    lines = md_text.splitlines()
    blocks: List[Dict] = []
    i, n = 0, len(lines)
    while i < n:
        ln = lines[i]
        stripped = ln.strip()
        if not stripped:
            i += 1
            continue
        if stripped in ("---", "***", "___"):
            blocks.append({"type": "hr"})
            i += 1
            continue
        im = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if im:
            cap, ref = im.group(1).strip(), im.group(2).strip()
            p = Path(ref)
            if not p.is_absolute() and base_dir is not None:
                p = (base_dir / p).resolve()
            blocks.append({"type": "image", "image_path": str(p), "caption": cap})
            i += 1
            continue
        if stripped.startswith("```"):
            lang = stripped[3:].strip().lower()
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            code_body = "\n".join(buf)
            blocks.append(parse_mermaid(code_body) if lang == "mermaid" else {"type": "code_box", "code": code_body})
            continue
        if stripped.startswith("$$"):
            if stripped.endswith("$$") and len(stripped) > 4:
                tex = stripped[2:-2].strip()
                i += 1
            else:
                buf = [stripped[2:]]
                i += 1
                while i < n and "$$" not in lines[i]:
                    buf.append(lines[i])
                    i += 1
                if i < n:
                    ep = lines[i].split("$$")[0]
                    if ep.strip():
                        buf.append(ep)
                    i += 1
                tex = "\n".join(buf).strip()
            blocks.append(parse_display_math(tex))
            continue
        hm = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if hm:
            lvl = len(hm.group(1))
            htext = re.sub(r"`([^`]+)`|\*\*([^*]+)\*\*|\*([^*]+)\*", lambda m: m.group(1) or m.group(2) or m.group(3), hm.group(2).strip())
            blocks.append({"type": "heading", "level": lvl, "text": htext})
            i += 1
            continue
        if stripped.startswith(">"):
            ql = []
            while i < n and lines[i].strip().startswith(">"):
                ql.append(lines[i].strip()[1:].strip())
                i += 1
            blocks.append({"type": "callout", "runs": parse_inline(" ".join(ql))})
            continue
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            hc = _split_gfm_row(stripped)
            i += 2
            dr = []
            while i < n and lines[i].strip().startswith("|"):
                dr.append([parse_inline(c) for c in _split_gfm_row(lines[i].strip())])
                i += 1
            blocks.append({"type": "table", "headers": [parse_inline(c, base_bold=True, base_color="#FFFFFF") for c in hc], "rows": dr})
            continue
        lm = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", ln)
        if lm:
            indent = min(len(lm.group(1)) // 2, 2)
            marker = "•" if lm.group(2) in ("-", "*") else lm.group(2)
            bp = [lm.group(3).strip()]
            i += 1
            while i < n:
                ns = lines[i].strip()
                if not ns or ns.startswith(("#", "|", ">", "```", "$$", "---", "![")) or re.match(r"^(\s*)([-*]|\d+\.)\s+", lines[i]):
                    break
                bp.append(ns)
                i += 1
            blocks.append({"type": "list_item", "indent": indent, "bullet": marker, "runs": parse_inline(" ".join(bp))})
            continue
        pp = [stripped]
        i += 1
        while i < n:
            ns = lines[i].strip()
            if not ns or ns.startswith(("#", "|", ">", "```", "$$", "---", "![")) or re.match(r"^(\s*)([-*]|\d+\.)\s+", lines[i]):
                break
            pp.append(ns)
            i += 1
        blocks.append({"type": "paragraph", "runs": parse_inline(" ".join(pp))})
    return blocks


def assert_no_raw_latex(blocks: List[Dict], label: str) -> None:
    forbidden = [r"\begin{", r"\end{", r"\frac{", r"\dfrac{", r"\mathbf{", r"\boldsymbol{", r"\text{", r"\widehat{", r"\widetilde{", r"\mathbb{", r"\mathcal{"]
    blob = json.dumps(blocks, ensure_ascii=False)
    for tok in forbidden:
        if tok in blob:
            pos = blob.find(tok)
            raise AssertionError(f"Macro LaTeX rezidual '{tok}' in {label}: {blob[max(0,pos-30):pos+70]}")


def _ensure_pdf_renderer(ws_root: Path, bin_path: Path) -> None:
    if bin_path.exists():
        return
    swift_src = ws_root / "reference_pipeline" / "pdf_renderer.swift"
    if not swift_src.exists():
        raise FileNotFoundError(f"Lipseste pdf_renderer.swift pentru compilare: {swift_src}")
    print("[BUILD] Compilare /tmp/ro_pdf_renderer din pdf_renderer.swift...")
    cmd = ["swiftc", "-O", "-module-cache-path", "/tmp/swift_cache", str(swift_src), "-o", str(bin_path)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Compilare swiftc esuata:\n{res.stderr}\n{res.stdout}")


def main() -> None:
    ws_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Compileaza Research Paper-ul PDF (vectorial + 6 figuri)")
    parser.add_argument("--out-pdf", type=str, default=None, help="Cale PDF output")
    parser.add_argument("--archive-tag", type=str, default=None, help="Tag arhiva YYYY-MM")
    args = parser.parse_args()

    md_path = ws_root / "research_paper" / "Research_Paper_Forecast_Sectorial_Romania_2026.md"
    fig_stage = Path("/tmp/ro_paper_build/figures")
    fig_ws = ws_root / "research_paper" / "figures"
    Path("/tmp/ro_paper_build").mkdir(parents=True, exist_ok=True)
    out_pdf_tmp = Path("/tmp/ro_paper_build/Research_Paper_Forecast_Sectorial_Romania_2026.pdf")
    bin_path = Path("/tmp/ro_pdf_renderer")
    _ensure_pdf_renderer(ws_root, bin_path)

    md_text = md_path.read_text(encoding="utf-8")
    # Remove duplicate H1 (cover replaces it)
    body_blocks = parse_markdown_to_blocks(md_text, base_dir=Path("/tmp/ro_paper_build"))
    if body_blocks and body_blocks[0].get("type") == "heading" and body_blocks[0].get("level") == 1:
        body_blocks = body_blocks[1:]

    toc_entries: List[str] = []
    for blk in body_blocks:
        if blk.get("type") == "heading" and blk.get("level") == 2:
            txt = blk["text"].strip()
            blk["toc_key"] = txt
            toc_entries.append(txt)
        if blk.get("type") == "image":
            # Ensure staged figure exists (fallback to workspace figures/)
            p = Path(blk["image_path"])
            if not p.exists() and (fig_stage / p.name).exists():
                p = fig_stage / p.name
            elif not p.exists() and (fig_ws / p.name).exists():
                p = fig_ws / p.name
            if not p.exists():
                raise FileNotFoundError(f"Figura lipsa: {p}")
            blk["image_path"] = str(p)
            nm = p.name
            if "fig1_" in nm or "fig5_" in nm:
                blk["max_height"] = 340.0
            elif "fig2_" in nm or "fig3_" in nm:
                blk["max_height"] = 278.0
            else:
                blk["max_height"] = 270.0

    ver_label = f"Decembrie 2026  |  Ediția empirică 1.0 (rezultate validate din CSV-uri reale)"
    if args.archive_tag:
        ver_label = f"Actualizare {args.archive_tag}  |  Ediția empirică automatizată (CSV-uri reale)"

    cover = {
        "type": "cover",
        "badge": "WORKING PAPER  •  MODELARE MACROECONOMICĂ & ML  •  ROMÂNIA",
        "title": "Prognoza Sectorială pe Termen Scurt\n(12–24 Luni) în Economia României",
        "subtitle": (
            "Un cadru hibrid econometric și de Machine Learning cu frecvență mixtă, "
            "propagare Input–Output Leontief, reconciliere contabilă MinT-Shrink "
            "și incertitudine Split Conformal — aplicație empirică 2008Q1–2028Q3"
        ),
        "sectors": [
            "Industrie (B–E)", "Servicii (G–U)", "IT&C (J62–J63)",
            "Logistică (H)", "Construcții (F)", "Agricultură (A)",
        ],
        "metadata": [
            ["Clasificare JEL", "C32, C53, C55, E37, O52  |  Cadru contabil: SEC 2010 / CAEN Rev. 2 ↔ Rev. 3"],
            ["Date empirice", "2008Q1–2026Q3 (T = 75 trimestre) + ragged-edge 2026Q4 (50 predictori reali)"],
            ["Evaluare OOS", "Backtest pseudo-real-time expanding (39 origini, 2016Q4–2026Q2), test DM-HLN"],
            ["Data / Versiune", ver_label],
        ],
    }
    toc = {"type": "toc", "title": "Cuprins", "entries": toc_entries}
    blocks = [cover, toc, {"type": "page_break"}] + body_blocks
    assert_no_raw_latex(blocks, out_pdf_tmp.name)

    ir = {
        "doc_title": "Working Paper — Prognoza Sectorială a Economiei României (12–24 Luni)",
        "footer_left": f"Prognoza Sectorială România (12–24 Luni)  •  Econometrie & Machine Learning  •  {args.archive_tag or 'Decembrie 2026'}",
        "blocks": blocks,
    }
    with tempfile.TemporaryDirectory(prefix="ro_paper_ir_") as td:
        ir_f = Path(td) / "paper.json"
        ir_f.write_text(json.dumps(ir, ensure_ascii=False), encoding="utf-8")
        res = subprocess.run([str(bin_path), str(ir_f), str(out_pdf_tmp)], capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"Eroare randare PDF:\n{res.stderr}\n{res.stdout}")
        print(f"[PDF] {res.stdout.strip()} ({out_pdf_tmp.stat().st_size / 1024:.1f} KB)")

    dest_pdf = Path(args.out_pdf) if args.out_pdf else (ws_root / "Research_Paper_Forecast_Sectorial_Romania_2026.pdf")
    if not dest_pdf.is_absolute():
        dest_pdf = (ws_root / dest_pdf).resolve()
    dest_pdf.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out_pdf_tmp, dest_pdf)
    if args.archive_tag:
        arch_dir = ws_root / "research_paper" / "archive"
        arch_dir.mkdir(parents=True, exist_ok=True)
        arch_pdf = arch_dir / f"Research_Paper_Forecast_Sectorial_Romania_{args.archive_tag}.pdf"
        shutil.copy2(out_pdf_tmp, arch_pdf)
        print(f"[ARCHIVE] Saved {arch_pdf} ({arch_pdf.stat().st_size / 1024:.1f} KB)")
    fig_ws.mkdir(parents=True, exist_ok=True)
    for png in fig_stage.glob("*.png"):
        shutil.copy2(png, fig_ws / png.name)
    print(f"[COPY] Saved {dest_pdf} ({dest_pdf.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
