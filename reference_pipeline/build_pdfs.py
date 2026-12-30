"""
Parser Markdown + LaTeX + Mermaid -> JSON IR si orchestrator build PDF
pentru proiectul de prognoza sectoriala a economiei Romaniei (12-24 luni).

Foloseste exclusiv biblioteca standard Python si motorul nativ macOS CoreGraphics/CoreText
din reference_pipeline/pdf_renderer.swift.
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# 1. Convertor LaTeX -> Unicode & Run-uri cu indici/exponenti (CoreText)
# ---------------------------------------------------------------------------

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
    (r"\mathcal{D}", "𝒟"), (r"\mathcal{F}", "ℱ"), (r"\mathcal{H}", "ℋ"), (r"\mathcal{L}", "ℒ"), (r"\mathcal{X}", "𝒳"),
    (r"\top", "⊤"), (r"\propto", "∝"),
    (r"\operatorname{diag}", "diag"), (r"\operatorname{tr}", "tr"), (r"\operatorname{Tr}", "Tr"),
    (r"\operatorname{Var}", "Var"), (r"\operatorname{Cov}", "Cov"),
    (r"\operatorname{plim}", "plim"), (r"\operatorname{sign}", "sign"),
    (r"\diag", "diag"), (r"\tr", "tr"), (r"\plim", "plim"), (r"\sign", "sign"),
    (r"\infty", "∞"), (r"\sum", "∑"), (r"\prod", "∏"), (r"\int", "∫"),
    (r"\sqrt", "√"), (r"\cdots", "…"), (r"\ldots", "…"), (r"\dots", "…"),
    (r"\cdot", "·"), (r"\times", "×"), (r"\pm", "±"), (r"\mp", "∓"),
    (r"\le", "≤"), (r"\ge", "≥"), (r"\neq", "≠"), (r"\approx", "≈"), (r"\equiv", "≡"),
    (r"\sim", "~"), (r"\in", "∈"), (r"\notin", "∉"), (r"\subset", "⊂"),
    (r"\Rightarrow", "⇒"), (r"\Leftrightarrow", "⇔"), (r"\rightarrow", "→"),
    (r"\leftarrow", "←"), (r"\to", "→"), (r"\mapsto", "↦"),
    (r"\hat{y}", "ŷ"), (r"\hat{g}", "ĝ"), (r"\hat{q}", "q̂"), (r"\hat{r}", "r̂"),
    (r"\bar{y}", "ȳ"), (r"\bar{Y}", "Ȳ"),
    (r"\circ", "°"), (r"\arg\min", "argmin"), (r"\arg\max", "argmax"),
    (r"\log", "log"), (r"\exp", "exp"), (r"\max", "max"), (r"\min", "min"),
    (r"\lceil", "⌈"), (r"\rceil", "⌉"), (r"\lfloor", "⌊"), (r"\rfloor", "⌋"),
    (r"\left", ""), (r"\right", ""), (r"\big", ""), (r"\Big", ""), (r"\!", ""),
    (r"\,", " "), (r"\;", " "), (r"\quad", "   "), (r"\qquad", "     "),
    (r"\ ", " "), (r"\%", "%"), (r"\_", "_"), (r"\{", "{"), (r"\}", "}"),
]


def _extract_braced(s: str, start: int) -> Tuple[str, int]:
    """Extrage continutul intre acolade echilibrate incepand la s[start] == '{'."""
    depth = 0
    i = start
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
    idx = 0
    out = []
    pat = macro + "{"
    while idx < len(s):
        pos = s.find(pat, idx)
        if pos == -1:
            out.append(s[idx:])
            break
        out.append(s[idx:pos])
        brace_pos = pos + len(macro)
        arg, end = _extract_braced(s, brace_pos)
        out.append(transform(arg))
        idx = end
    return "".join(out)


def _replace_frac(s: str) -> str:
    for macro in (r"\dfrac", r"\frac"):
        idx = 0
        out = []
        pat = macro + "{"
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


def _replace_underbrace(s: str) -> str:
    macro = r"\underbrace"
    idx = 0
    out = []
    while idx < len(s):
        pos = s.find(macro + "{", idx)
        if pos == -1:
            out.append(s[idx:])
            break
        out.append(s[idx:pos])
        body, end1 = _extract_braced(s, pos + len(macro))
        if end1 < len(s) and s[end1] == "_" and end1 + 1 < len(s) and s[end1 + 1] == "{":
            lbl, end2 = _extract_braced(s, end1 + 1)
            out.append(f"{body}  [ {lbl} ]")
            idx = end2
        else:
            out.append(body)
            idx = end1
    return "".join(out)


def _replace_accent(s: str, macro: str, comb: str, special: Dict[str, str]) -> str:
    def _tr(arg: str) -> str:
        a = arg.strip()
        if a in special:
            return special[a]
        # Clean inner font macros first
        a_clean = re.sub(r"\\(mathbf|boldsymbol|text|mathrm)\{([^{}]+)\}", r"\2", a)
        if len(a_clean) == 1:
            return a_clean + comb
        return f"({a_clean}){comb}"
    return _replace_macro_1arg(s, macro, _tr)


def latex_to_text_preserve_scripts(expr: str) -> str:
    """Convertește macro-urile LaTeX in Unicode, păstrând _{...} și ^{...} pentru run-uri."""
    s = expr.strip()
    # Handle escaped braces temporarily
    s = s.replace(r"\{", "⟪LB⟫").replace(r"\}", "⟪RB⟫")
    s = s.replace(r"\%", "%").replace(r"\_", "⟪US⟫")
    s = _replace_underbrace(s)
    s = _replace_frac(s)

    # Escape underscores inside \text{...} / \mathrm{...} so VAB_TOTAL stays intact
    for m in (r"\text", r"\mathrm", r"\operatorname"):
        s = _replace_macro_1arg(s, m, lambda a: a.replace("_", "⟪US⟫"))

    # Accents
    s = _replace_accent(s, r"\widehat", "\u0302", {"y": "ŷ", "g": "ĝ", "q": "q̂", "r": "r̂", "W": "Ŵ", "Y": "Ŷ", "β": "β̂", r"\beta": "β̂"})
    s = _replace_accent(s, r"\widetilde", "\u0303", {"y": "ỹ", "b": "b̃", "Y": "Ỹ", "L": "L̃"})
    s = _replace_macro_1arg(s, r"\overline", lambda a: a.strip() + "\u0304" if len(a.strip()) == 1 else a.strip())
    s = _replace_accent(s, r"\hat", "\u0302", {"y": "ŷ", "g": "ĝ", "q": "q̂", "r": "r̂", "W": "Ŵ", "Y": "Ŷ", "β": "β̂", r"\beta": "β̂", r"\boldsymbol{\beta}": "β̂"})
    s = _replace_accent(s, r"\tilde", "\u0303", {"y": "ỹ", "b": "b̃", "Y": "Ỹ", "L": "L̃"})
    s = _replace_accent(s, r"\bar", "\u0304", {"y": "ȳ", "Y": "Ȳ"})
    s = _replace_accent(s, r"\mathbf", "", {})
    s = _replace_accent(s, r"\boldsymbol", "", {})
    s = _replace_accent(s, r"\textbf", "", {})

    # Pre-handle \hat{\boldsymbol{\beta}} / \boldsymbol{\beta} and spacing \\[8pt]
    s = re.sub(r"\\\\\[\d+pt\]", "  ;  ", s)
    s = s.replace(r"\hat{β}", "β̂").replace(r"\hat{\beta}", "β̂")
    s = s.replace(r"\mid", " | ").replace(r"\|", "‖").replace(r"\ell", "ℓ")

    # Special commands
    s = s.replace(r"\mathbb{R}", "ℝ").replace(r"\mathbb{E}", "𝔼").replace(r"\mathbb{1}", "𝟙")
    s = s.replace(r"\mathbb{I}", "𝕀").replace(r"\mathbb{P}", "ℙ").replace(r"\mathbb{V}", "𝕍")
    s = s.replace(r"\mathcal{N}", "𝒩").replace(r"\mathcal{C}", "𝒞").replace(r"\mathcal{V}", "𝒱").replace(r"\mathcal{M}", "ℳ")
    s = s.replace(r"\mathcal{D}", "𝒟").replace(r"\mathcal{F}", "ℱ").replace(r"\mathcal{H}", "ℋ").replace(r"\mathcal{L}", "ℒ").replace(r"\mathcal{X}", "𝒳")
    s = s.replace(r"\operatorname{diag}", "diag").replace(r"\operatorname{Tr}", "Tr").replace(r"\operatorname{tr}", "tr").replace(r"\operatorname{Var}", "Var").replace(r"\operatorname{Cov}", "Cov").replace(r"\operatorname{plim}", "plim").replace(r"\operatorname{sign}", "sign")
    s = s.replace(r"\diag", "diag").replace(r"\Tr", "Tr").replace(r"\Var", "Var")

    # Sort symbols longest-first so prefixes don't clobber
    for k, v in sorted(LATEX_SYMBOLS, key=lambda kv: -len(kv[0])):
        if k in s:
            s = s.replace(k, v)

    # Remove standalone \left/\right remnants and align markers
    s = s.replace(r"\left", "").replace(r"\right", "")
    s = re.sub(r"\\([a-zA-Z]+)", r"\1", s)
    s = s.replace("⟪LB⟫", "{").replace("⟪RB⟫", "}").replace("⟪US⟫", "_")
    # Normalize spaces
    s = re.sub(r"[ \t]{2,}", "  ", s).strip()
    return s


def latex_to_runs(expr: str, italic: bool = False, bold: bool = False, color: Optional[str] = None) -> List[Dict]:
    """Converteste expresia LaTeX in lista de run-uri cu suport sub/superscript."""
    s = latex_to_text_preserve_scripts(expr)
    runs: List[Dict] = []
    buf: List[str] = []

    def flush():
        if buf:
            txt = "".join(buf)
            r: Dict = {"text": txt}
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
            script_val = -1 if ch == "_" else 1
            if s[i + 1] == "{":
                inner, end = _extract_braced(s, i + 1)
                inner = inner.replace("{", "").replace("}", "")
                flush()
                r: Dict = {"text": inner, "script": script_val}
                if bold:
                    r["bold"] = True
                if color:
                    r["color"] = color
                runs.append(r)
                i = end
                continue
            elif s[i + 1].isalnum() or s[i + 1] in "*-+ijktmnhpαβγδεζηθλμσ":
                flush()
                r = {"text": s[i + 1], "script": script_val}
                if bold:
                    r["bold"] = True
                if color:
                    r["color"] = color
                runs.append(r)
                i += 2
                continue
        if ch in ("{", "}"):
            # Remove residual grouping braces (preserve explicit set braces only when safe)
            if ch == "{" and ("∈" in s or "…" in s or "," in s[i : i + 18]):
                buf.append(ch)
            elif ch == "}" and any("{" in "".join(buf[-20:]) for _ in [0]):
                buf.append(ch)
            i += 1
            continue
        buf.append(ch)
        i += 1
    flush()
    return runs


def format_bmatrix(tex: str) -> Optional[str]:
    """Converteste o expresie ce contine \\begin{bmatrix}...\\end{bmatrix} in matrice ASCII/Unicode."""
    m = re.search(r"(.*?)\\begin\{bmatrix\}(.*?)\\end\{bmatrix\}(.*)", tex, flags=re.S)
    if not m:
        return None
    prefix = latex_to_text_preserve_scripts(m.group(1)).strip()
    prefix = re.sub(r"_\{([^}]+)\}", r"_\1", prefix)
    body = m.group(2).strip()
    suffix = latex_to_text_preserve_scripts(m.group(3)).strip()
    suffix = re.sub(r"\^\{([^}]+)\}", r"^(\1)", suffix)
    suffix = re.sub(r"_\{([^}]+)\}", r"_\1", suffix)

    rows_raw = [r.strip() for r in re.split(r"\\\\", body) if r.strip()]
    grid: List[List[str]] = []
    for r in rows_raw:
        cells = [latex_to_text_preserve_scripts(c).replace("{", "").replace("}", "").strip() for c in r.split("&")]
        grid.append(cells)

    ncols = max(len(r) for r in grid)
    col_w = [max((len(r[j]) if j < len(r) else 1) for r in grid) for j in range(ncols)]
    nrows = len(grid)
    mid = nrows // 2

    lines = []
    pref_pad = " " * (len(prefix) + 1) if prefix else ""
    for i, r in enumerate(grid):
        left_b = "⎡" if i == 0 else ("⎣" if i == nrows - 1 else "⎢")
        right_b = "⎤" if i == 0 else ("⎦" if i == nrows - 1 else "⎥")
        row_str = "  ".join((r[j] if j < len(r) else "").center(col_w[j]) for j in range(ncols))
        if i == mid and prefix:
            lines.append(f"{prefix} {left_b} {row_str} {right_b}" + (f" {suffix}" if suffix else ""))
        else:
            lines.append(f"{pref_pad}{left_b} {row_str} {right_b}")
    return "\n".join(lines)


def parse_display_math(tex: str) -> Dict:
    """Transforma blocul $$...$$ in matrix_box sau math_box."""
    # Check matrix first
    mat = format_bmatrix(tex)
    if mat is not None:
        return {"type": "matrix_box", "code": mat}

    s = tex.strip()
    # Handle aligned environment
    s = re.sub(r"\\begin\{aligned\}", "", s)
    s = re.sub(r"\\end\{aligned\}", "", s)

    # Handle cases environment nicely
    def _rep_cases(match: re.Match) -> str:
        inner = match.group(1)
        items = [it.strip().replace("&", "  ") for it in re.split(r"\\\\(?:\[\d+pt\])?", inner) if it.strip()]
        return "{ " + "  ;  ".join(items) + " }"

    s = re.sub(r"\\begin\{cases\}(.*?)\\end\{cases\}", _rep_cases, s, flags=re.S)

    raw_lines = [ln.strip() for ln in re.split(r"\\\\(?:\[\d+pt\])?", s) if ln.strip()]
    lines_runs: List[List[Dict]] = []
    for ln in raw_lines:
        ln_clean = ln.replace("&", " ").strip()
        runs = latex_to_runs(ln_clean, italic=False, color="#0F172A")
        if runs:
            lines_runs.append(runs)
    return {"type": "math_box", "lines": lines_runs}


# ---------------------------------------------------------------------------
# 2. Parser Inline Markdown (**bold**, *italic*, `code`, [link], $math$)
# ---------------------------------------------------------------------------

INLINE_TOKEN_RE = re.compile(
    r"(`[^`]+`|\*\*(?:(?!\*\*).)+\*\*|\[[^\]]+\]\([^)]+\)|\$[^$\n]+\$|\*[^*\n]+\*)"
)


def _split_gfm_row(row_str: str) -> List[str]:
    """Imparte un rand de tabel GFM ignorand '|' din interiorul backtick-urilor `...`."""
    s = row_str.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    cells: List[str] = []
    cur: List[str] = []
    in_code = False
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
    # Clean HTML line breaks if inside table cells
    text = text.replace("<br/>", "\n").replace("<br>", "\n")
    parts = INLINE_TOKEN_RE.split(text)
    runs: List[Dict] = []
    for p in parts:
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
            label = p[1 : p.index("](")]
            runs.extend(parse_inline(label, base_bold=base_bold, base_italic=base_italic, base_color="#1D5B9B"))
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


# ---------------------------------------------------------------------------
# 3. Parser Mermaid Flowchart -> Graf vectorial stratificat
# ---------------------------------------------------------------------------

def parse_mermaid(code: str) -> Dict:
    lines = [ln.strip() for ln in code.splitlines() if ln.strip()]
    direction = "TD"
    if lines and ("LR" in lines[0] or "RL" in lines[0]):
        direction = "LR"

    nodes: Dict[str, str] = {}
    edges: List[Dict] = []
    node_pat = re.compile(r'([A-Za-z0-9_]+)\["([^"]+)"\]')

    def _register_node(raw: str) -> str:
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
            lhs = m.group(1).strip()
            arrow = m.group(2).strip()
            rhs = m.group(3).strip()
            dashed = arrow.startswith("-.")
            elbl = None
            lm = re.search(r'\|"([^"]+)"\|', arrow)
            if lm:
                elbl = lm.group(1)
            fid = _register_node(lhs)
            tid = _register_node(rhs)
            if fid and tid:
                ed: Dict = {"from": fid, "to": tid, "dashed": dashed}
                if elbl:
                    ed["label"] = elbl
                edges.append(ed)
        else:
            m2 = node_pat.match(ln)
            if m2:
                _register_node(ln)

    # Topological layering via longest path BFS (ignore reverse dashed feedback edges)
    adj: Dict[str, List[str]] = {nid: [] for nid in nodes}
    indeg: Dict[str, int] = {nid: 0 for nid in nodes}
    for e in edges:
        if e.get("dashed") and "Monitorizare" in e.get("label", ""):
            continue
        if e["from"] in adj and e["to"] in adj and e["to"] != e["from"]:
            adj[e["from"]].append(e["to"])
            indeg[e["to"]] += 1

    # Detect cycles defensively
    layers: Dict[str, int] = {nid: 0 for nid in nodes}
    q = deque([nid for nid, d in indeg.items() if d == 0])
    visited = 0
    while q and visited < len(nodes) * 4:
        u = q.popleft()
        visited += 1
        for v in adj[u]:
            if layers[v] < layers[u] + 1 and layers[u] + 1 <= 7:
                layers[v] = layers[u] + 1
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)

    nodes_list = [{"id": nid, "label": lbl, "layer": layers.get(nid, 0)} for nid, lbl in nodes.items()]
    return {"type": "diagram", "direction": direction, "nodes": nodes_list, "edges": edges}


# ---------------------------------------------------------------------------
# 4. Parser Markdown Complet -> Lista de Blocuri JSON IR
# ---------------------------------------------------------------------------

def parse_markdown_to_blocks(
    md_text: str,
    toc_prefix: Optional[str] = None,
    h1_toc_key: Optional[str] = None,
    base_dir: Optional[Path] = None,
) -> List[Dict]:
    lines = md_text.splitlines()
    blocks: List[Dict] = []
    i = 0
    n = len(lines)

    while i < n:
        ln = lines[i]
        stripped = ln.strip()

        if not stripped:
            i += 1
            continue

        # Horizontal rule
        if stripped in ("---", "***", "___"):
            blocks.append({"type": "hr"})
            i += 1
            continue

        # Image block ![caption](path)
        im = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if im:
            cap = im.group(1).strip()
            img_ref = im.group(2).strip()
            img_path = Path(img_ref)
            if not img_path.is_absolute() and base_dir is not None:
                img_path = (base_dir / img_path).resolve()
            blocks.append({
                "type": "image",
                "image_path": str(img_path),
                "caption": cap,
            })
            i += 1
            continue

        # Fenced code / mermaid block
        if stripped.startswith("```"):
            lang = stripped[3:].strip().lower()
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1  # consume closing ```
            code_body = "\n".join(buf)
            if lang == "mermaid":
                blocks.append(parse_mermaid(code_body))
            else:
                blocks.append({"type": "code_box", "code": code_body})
            continue

        # Display math $$...$$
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
                    end_part = lines[i].split("$$")[0]
                    if end_part.strip():
                        buf.append(end_part)
                    i += 1
                tex = "\n".join(buf).strip()
            blocks.append(parse_display_math(tex))
            continue

        # Headings
        hm = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if hm:
            lvl = len(hm.group(1))
            htext = hm.group(2).strip()
            # Clean inline backticks, bold/italic markers & dollar markers in headings
            htext = re.sub(r"`([^`]+)`", r"\1", htext)
            htext = re.sub(r"\*\*([^*]+)\*\*", r"\1", htext)
            htext = re.sub(r"\*([^*]+)\*", r"\1", htext)
            htext = re.sub(r"\$([^$]+)\$", lambda m: latex_to_text_preserve_scripts(m.group(1)).replace("_", "").replace("^", "").replace("{", "").replace("}", ""), htext)
            blk: Dict = {"type": "heading", "level": lvl, "text": htext}
            if lvl == 1 and h1_toc_key:
                blk["toc_key"] = h1_toc_key
            elif lvl == 2 and toc_prefix:
                blk["toc_key"] = f"  {toc_prefix} {htext}"
            blocks.append(blk)
            i += 1
            continue

        # Blockquote / Callout
        if stripped.startswith(">"):
            q_lines = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(lines[i].strip()[1:].strip())
                i += 1
            blocks.append({"type": "callout", "runs": parse_inline(" ".join(q_lines))})
            continue

        # GFM Table
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            header_cells = _split_gfm_row(stripped)
            i += 2  # skip header + separator
            data_rows = []
            while i < n and lines[i].strip().startswith("|"):
                rcells = _split_gfm_row(lines[i].strip())
                data_rows.append([parse_inline(c) for c in rcells])
                i += 1
            blocks.append({
                "type": "table",
                "headers": [parse_inline(c, base_bold=True, base_color="#FFFFFF") for c in header_cells],
                "rows": data_rows,
            })
            continue

        # List item (bullet or numbered)
        lm = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", ln)
        if lm:
            indent = len(lm.group(1)) // 2
            marker = "•" if lm.group(2) in ("-", "*") else lm.group(2)
            body_parts = [lm.group(3).strip()]
            i += 1
            while i < n:
                nxt = lines[i]
                nstr = nxt.strip()
                if (not nstr or nstr.startswith(("#", "|", ">", "```", "$$", "---", "!["))
                        or re.match(r"^(\s*)([-*]|\d+\.)\s+", nxt)):
                    break
                body_parts.append(nstr)
                i += 1
            blocks.append({
                "type": "list_item",
                "indent": min(indent, 2),
                "bullet": marker,
                "runs": parse_inline(" ".join(body_parts)),
            })
            continue

        # Regular paragraph
        p_parts = [stripped]
        i += 1
        while i < n:
            nxt = lines[i]
            nstr = nxt.strip()
            if (not nstr or nstr.startswith(("#", "|", ">", "```", "$$", "---", "!["))
                    or re.match(r"^(\s*)([-*]|\d+\.)\s+", nxt)):
                break
            p_parts.append(nstr)
            i += 1
        blocks.append({"type": "paragraph", "runs": parse_inline(" ".join(p_parts))})

    return blocks


def assert_no_raw_latex(blocks: List[Dict], label: str) -> None:
    """Verifica automat ca nu au ramas macro-uri LaTeX brute in textul IR."""
    forbidden = [
        r"\begin{", r"\end{", r"\frac{", r"\dfrac{", r"\underbrace{",
        r"\mathbf{", r"\boldsymbol{", r"\text{",
        r"\widehat{", r"\widetilde{", r"\mathbb{", r"\mathcal{",
    ]
    blob = json.dumps(blocks, ensure_ascii=False)
    for token in forbidden:
        if token in blob:
            pos = blob.find(token)
            snippet = blob[max(0, pos - 40) : pos + 80]
            raise AssertionError(f"Macro LaTeX rezidual '{token}' gasit in {label}: {snippet}")


# ---------------------------------------------------------------------------
# 5. Anexa Operatioanala (Rezultatele validate ale pipeline-ului Python)
# ---------------------------------------------------------------------------

def build_appendix_blocks() -> List[Dict]:
    md_appendix = r"""
# Anexă Operațională: Rezultatele Validate ale Pipeline-ului Python de Referință

> **Context de validare:** Rezultatele de mai jos provin direct din execuția scriptului `reference_pipeline/sectoral_forecaster_ro.py` pe un panel sintetic calibrat pe dinamica economiei României (`2008Q1–2026Q4`, 76 trimestre / 228 luni), incluzând șocul pandemic `2020Q2`, șocul energetic `2022`, seceta agricolă `2024Q3`, eliminarea facilităților fiscale `2025Q1` și saltul structural Schengen din Logistică `2025Q1`.

## A.1. Backtest Pseudo-Real-Time: Orizont h = 4 Trimestre (12 Luni)

| Sector | RMSFE AR(4) | BVAR | DFM | ENet-MIDAS | FA-GBDT | Ensemble | Theil's U | MASE | DM p-value |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **VAB_TOTAL** | 0.838 | 0.865 | 0.846 | 0.865 | 0.905 | **0.854** | 1.019 | 0.747 | 0.0932 |
| **IND (Industrie)** | 1.797 | 1.712 | 1.693 | 1.765 | 1.831 | **1.739** | 0.968 | 0.845 | 0.4048 |
| **SRV_TOT (Servicii)** | 0.775 | 0.783 | 0.745 | 0.742 | 0.750 | **0.750** | 0.967 | 0.660 | 0.2470 |
| **B6_ITC (IT&C)** | 1.355 | 1.327 | 1.339 | 1.348 | 1.490 | **1.311** | 0.967 | 0.846 | 0.4331 |
| **B5_LOG (Logistică)** | 1.821 | 1.752 | 1.763 | 1.915 | 1.977 | **1.786** | 0.981 | 0.776 | 0.5189 |
| **B4_CON (Construcții)** | 1.715 | 1.626 | 1.648 | 1.679 | **1.392** | **1.553** | **0.906** | 0.789 | **0.0523** |
| **B1_AGR (Agricultură)** | 2.549 | 2.419 | 2.432 | 2.823 | **2.415** | **2.467** | 0.968 | 0.770 | 0.4036 |

## A.2. Backtest Pseudo-Real-Time: Orizont h = 8 Trimestre (24 Luni)

| Sector | RMSFE AR(4) | BVAR | DFM | ENet-MIDAS | FA-GBDT | Ensemble | Theil's U | MASE | DM p-value |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **VAB_TOTAL** | 1.010 | 0.916 | 0.888 | 0.887 | 0.934 | **0.915** | **0.906** | 0.836 | 0.3627 |
| **IND (Industrie)** | 1.966 | 1.850 | 1.846 | 1.887 | 1.912 | **1.874** | 0.953 | 0.943 | **0.0874** |
| **SRV_TOT (Servicii)** | 0.853 | 0.820 | 0.773 | 0.787 | 0.841 | **0.801** | 0.939 | 0.781 | 0.5200 |
| **B6_ITC (IT&C)** | 1.399 | 1.324 | 1.322 | 1.370 | 1.484 | **1.363** | 0.974 | 0.846 | 0.8229 |
| **B5_LOG (Logistică)** | 2.016 | 1.886 | 1.898 | 1.938 | 2.029 | **1.943** | 0.964 | 0.848 | **0.0902** |
| **B4_CON (Construcții)** | 2.006 | 1.750 | 1.757 | 1.758 | **1.686** | **1.745** | **0.870** | 0.834 | 0.4404 |
| **B1_AGR (Agricultură)** | 2.543 | 2.501 | 2.499 | 2.511 | 2.520 | **2.480** | 0.975 | 0.769 | 0.3423 |

## A.3. Verificarea Coerenței Contabile `MinT-Shrink` (PYP)

| Constrângere Contabilă | Eroare Maximă Absolută | Status |
| :--- | :---: | :---: |
| `|VAB_TOTAL - sum(B1..B8)|` | `1.137e-13` | Validat (`< 1e-9`) |
| `|SRV_TOT - sum(B5..B8)|` | `5.684e-14` | Validat (`< 1e-9`) |
| `|IND - (B2_IND_C + B3_IND_BDE)|` | `1.421e-14` | Validat (`< 1e-9`) |

## A.4. Prognoza Demonstrativă Reconciliată 24 Luni (`2027Q1–2028Q4`, QoQ% log)

| Trimestru | VAB_TOTAL | Industrie | Servicii | IT | Logistică | Construcții | Agricultură |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **2027Q1** | 1.42 | 0.92 | 1.62 | 2.23 | 1.79 | 0.99 | 0.51 |
| **2027Q2** | 1.55 | 1.10 | 1.71 | 2.60 | 1.88 | 1.37 | 0.23 |
| **2027Q3** | 1.58 | 1.11 | 1.76 | 2.66 | 1.96 | 1.45 | -0.36 |
| **2027Q4** | 1.55 | 1.02 | 1.71 | 2.78 | 1.82 | 1.56 | -0.12 |
| **2028Q1** | 1.54 | 1.04 | 1.70 | 2.82 | 1.73 | 1.56 | -0.21 |
| **2028Q2** | 1.57 | 1.09 | 1.71 | 2.79 | 1.81 | 1.59 | 0.21 |
| **2028Q3** | 1.54 | 1.03 | 1.67 | 2.71 | 1.70 | 1.63 | 0.03 |
| **2028Q4** | 1.57 | 1.01 | 1.71 | 2.78 | 1.74 | 1.63 | 0.15 |

## A.5. Benzi `Split Conformal Prediction 90%` (± p.p. QoQ)

| Orizont | Industrie | Servicii | IT | Logistică | Construcții | Agricultură |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **12 luni (`h=4Q`)** | ±2.83 | ±1.12 | ±2.20 | ±2.52 | ±2.92 | ±4.80 |
| **24 luni (`h=8Q`)** | ±3.03 | ±1.02 | ±2.12 | ±2.82 | ±3.31 | ±4.78 |
"""
    return parse_markdown_to_blocks(md_appendix, toc_prefix="A.", h1_toc_key="Anexă Operațională: Rezultatele Validate ale Pipeline-ului Python")


# ---------------------------------------------------------------------------
# 6. Orchestrator Build PDF
# ---------------------------------------------------------------------------

def compile_renderer(swift_src: Path, bin_path: Path) -> None:
    print("[BUILD] Compilare motor vectorial Swift CoreGraphics/CoreText...")
    cmd = [
        "swiftc", "-O",
        "-module-cache-path", "/tmp/swift_cache",
        str(swift_src),
        "-o", str(bin_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Compilare swiftc esuata:\n{res.stderr}\n{res.stdout}")
    print("[BUILD] Motor PDF compilat cu succes:", bin_path)


def render_ir_to_pdf(bin_path: Path, ir: Dict, out_pdf: Path, tmp_dir: Path) -> None:
    assert_no_raw_latex(ir["blocks"], out_pdf.name)
    ir_file = tmp_dir / f"{out_pdf.stem}.json"
    ir_file.write_text(json.dumps(ir, ensure_ascii=False), encoding="utf-8")
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run([str(bin_path), str(ir_file), str(out_pdf)], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Eroare randare {out_pdf.name}:\n{res.stderr}\n{res.stdout}")
    print(f"[PDF] {res.stdout.strip()} ({out_pdf.stat().st_size / 1024:.1f} KB)")


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    swift_src = root / "reference_pipeline" / "pdf_renderer.swift"
    bin_path = Path("/tmp/ro_pdf_renderer")
    compile_renderer(swift_src, bin_path)

    volumes = [
        ("01_Deep_Research_Literatura_si_Contextul_Romaniei.md", "Volumul 01 — Literatură & Contextul României"),
        ("02_Arhitectura_Datelor_CAEN_INS_Eurostat_Alternative.md", "Volumul 02 — Arhitectura Datelor & CAEN Rev. 3"),
        ("03_Modele_Econometrice_si_Machine_Learning_12_24L.md", "Volumul 03 — Modele Econometrice & ML (12–24L)"),
        ("04_Playbook_Modelare_pe_Cele_6_Sectoare_Romania.md", "Volumul 04 — Playbook pe Cele 6 Sectoare"),
        ("05_Metodologie_Integrata_Ansamblu_Reconciliere_si_Backtesting.md", "Volumul 05 — Metodologie Integrată & Backtesting"),
    ]

    with tempfile.TemporaryDirectory(prefix="ro_pdf_ir_") as tmp_str:
        tmp_dir = Path(tmp_str)

        # 1) Build Volumele Individuale in pdf/
        pdf_dir = root / "pdf"
        for md_name, vol_label in volumes:
            md_path = root / md_name
            md_text = md_path.read_text(encoding="utf-8")
            blocks = parse_markdown_to_blocks(md_text)
            ir = {
                "doc_title": f"Forecast Sectorial România (12–24 Luni) — {vol_label}",
                "footer_left": f"Metodologie Forecast Sectorial România  |  {vol_label}",
                "blocks": blocks,
            }
            out_pdf = pdf_dir / (md_path.stem + ".pdf")
            render_ir_to_pdf(bin_path, ir, out_pdf, tmp_dir)

        # 2) Build Volumul Master Complet la radacina proiectului
        toc_entries: List[str] = [
            "Sinteză Executivă (README)",
        ]
        master_blocks: List[Dict] = []

        # Cover
        master_blocks.append({
            "type": "cover",
            "badge": "Deep Research & Metodologie Cantitativă  •  România",
            "title": "Modele de Forecast Sectorial\npe Termen Scurt (12–24 Luni)",
            "subtitle": "Metodologie integrată econometrică și Machine Learning pentru prognoza evoluției Valorii Adăugate Brute (VAB) și a indicatorilor pe termen scurt în România",
            "sectors": [
                "1. Industrie (B–E)",
                "2. Servicii (G–U / G–V)",
                "3. IT & Comunicații (J / K)",
                "4. Logistică (CAEN H)",
                "5. Construcții (CAEN F)",
                "6. Agricultură (CAEN A)",
            ],
            "metadata": [
                ["Orizont de prognoză", "12–24 luni (4–8 trimestre), cu 3 regimuri informaționale (0–3L, 4–12L, 13–24L)"],
                ["Clasificare statistică", "SEC 2010  |  CAEN Rev. 2 ↔ CAEN Rev. 3 (NACE Rev. 2.1, în vigoare din 2025)"],
                ["Surse de referință", "INS TEMPO, Eurostat SDMX (namq, sts, naio, FIGARO), BNR, MF, PMI, ERA5/NDVI"],
                ["Data compilării", "Decembrie 2026  |  Ediția 1.0 (Include Anexă cu validare Python executată)"],
            ],
        })

        # Placeholder TOC (entries populated below)
        toc_block: Dict = {"type": "toc", "title": "Cuprins", "entries": toc_entries}
        master_blocks.append(toc_block)

        # Executive Summary from README.md
        master_blocks.append({"type": "page_break"})
        readme_text = (root / "README.md").read_text(encoding="utf-8")
        master_blocks.extend(parse_markdown_to_blocks(readme_text, h1_toc_key="Sinteză Executivă (README)"))

        # All 5 full volumes
        for idx, (md_name, vol_label) in enumerate(volumes, start=1):
            master_blocks.append({"type": "page_break"})
            toc_entries.append(vol_label)
            md_text = (root / md_name).read_text(encoding="utf-8")
            v_blocks = parse_markdown_to_blocks(md_text, h1_toc_key=vol_label)
            master_blocks.extend(v_blocks)

        # Appendix with verified Python pipeline output
        master_blocks.append({"type": "page_break"})
        app_key = "Anexă Operațională: Rezultatele Validate ale Pipeline-ului Python"
        toc_entries.append(app_key)
        master_blocks.extend(build_appendix_blocks())

        master_ir = {
            "doc_title": "Metodologie Forecast Sectorial România (12–24 Luni)",
            "footer_left": "Metodologie Forecast Sectorial România (12–24 Luni)  •  Econometrie & Machine Learning",
            "blocks": master_blocks,
        }
        master_pdf = root / "Metodologie_Forecast_Sectorial_Romania_12_24_Luni.pdf"
        render_ir_to_pdf(bin_path, master_ir, master_pdf, tmp_dir)


if __name__ == "__main__":
    main()
