"""
Generator prezentare PowerPoint executive-grade (16:9 widescreen, 15 slide-uri)
cu grafice 300 DPI, diagrame vectoriale, tabele curate si speaker notes in romana.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from pathlib import Path


def _bootstrap_uv_cache() -> None:
    arch = Path("/Users/adicodirlasu/.cache/uv/archive-v0")
    if not arch.exists():
        return
    wanted = {"pptx", "PIL", "lxml", "xlsxwriter", "typing_extensions"}
    for d in sorted(arch.iterdir()):
        if not d.is_dir():
            continue
        names = {p.name for p in d.iterdir()}
        if not any(w in names or f"{w}.py" in names for w in wanted):
            continue
        sos = list(d.rglob("*.so"))
        if sos and any("cpython-314" in s.name or "cpython-312" in s.name for s in sos):
            continue
        s = str(d)
        if s not in sys.path:
            sys.path.insert(0, s)


_bootstrap_uv_cache()

from PIL import Image  # noqa: E402
import pandas as pd  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402

# ---------------------------------------------------------------------------
# Paleta unificata & constante layout (16:9)
# ---------------------------------------------------------------------------
SW = 13.333
SH = 7.5
FONT = "Arial"

NAVY = RGBColor(0x0F, 0x2C, 0x59)
NAVY_DEEP = RGBColor(0x0A, 0x1E, 0x3D)
STEEL = RGBColor(0x1D, 0x5B, 0x9B)
TEAL = RGBColor(0x0E, 0x7C, 0x7B)
TEAL_LIGHT = RGBColor(0xE6, 0xF4, 0xF3)
AMBER = RGBColor(0xD9, 0x77, 0x06)
AMBER_LIGHT = RGBColor(0xFE, 0xF3, 0xC7)
CRIMSON = RGBColor(0xB9, 0x1C, 0x1C)
CRIMSON_LIGHT = RGBColor(0xFE, 0xE2, 0xE2)
GREEN = RGBColor(0x15, 0x80, 0x3D)
PURPLE = RGBColor(0x6D, 0x28, 0xD9)
ICE = RGBColor(0xF4, 0xF7, 0xFB)
CARD_BORDER = RGBColor(0xCB, 0xD5, 0xE1)
LINE_SOFT = RGBColor(0xE2, 0xE8, 0xF0)
TEXT = RGBColor(0x1E, 0x24, 0x2B)
MUTED = RGBColor(0x64, 0x74, 0x8B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def _set_notes(slide, text: str) -> None:
    ns = slide.notes_slide
    tf = ns.notes_text_frame
    tf.text = text


def _bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _rect(slide, x, y, w, h, fill: RGBColor | None = None, border: RGBColor | None = None, border_pt: float = 0.75, rounded: bool = False):
    st = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(st, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        try:
            shp.adjustments[0] = 0.06
        except Exception:
            pass
    if fill is not None:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    else:
        shp.fill.background()
    if border is not None:
        shp.line.color.rgb = border
        shp.line.width = Pt(border_pt)
    else:
        shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def _textbox(slide, x, y, w, h, text: str, size: float = 12, color: RGBColor = TEXT,
             bold: bool = False, italic: bool = False, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, line_sp: float = 1.15):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    for idx, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_sp
        run = p.add_run()
        run.text = line
        run.font.name = FONT
        run.font.size = Pt(size)
        run.font.color.rgb = color
        run.font.bold = bold
        run.font.italic = italic
    return tb


def _bullets(slide, x, y, w, h, items: list[tuple[str, str]], size: float = 11.2, space_after: float = 6.0, bullet_color: RGBColor = TEAL):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.14
        rb = p.add_run()
        rb.text = "▪  "
        rb.font.name = FONT
        rb.font.size = Pt(size)
        rb.font.bold = True
        rb.font.color.rgb = bullet_color
        if lead:
            rl = p.add_run()
            rl.text = lead + " "
            rl.font.name = FONT
            rl.font.size = Pt(size)
            rl.font.bold = True
            rl.font.color.rgb = NAVY
        rt = p.add_run()
        rt.text = body
        rt.font.name = FONT
        rt.font.size = Pt(size)
        rt.font.color.rgb = TEXT
    return tb


def _add_image_fit(slide, img_path: Path, x, y, max_w, max_h, border: bool = True):
    with Image.open(img_path) as im:
        pw, ph = im.size
    scale = min(max_w / pw, max_h / ph)
    dw, dh = pw * scale, ph * scale
    dx = x + (max_w - dw) / 2.0
    dy = y + (max_h - dh) / 2.0
    if border:
        _rect(slide, dx - 0.04, dy - 0.04, dw + 0.08, dh + 0.08, fill=WHITE, border=CARD_BORDER, border_pt=0.75)
    return slide.shapes.add_picture(str(img_path), Inches(dx), Inches(dy), width=Inches(dw), height=Inches(dh))


def _header_footer(slide, section_tag: str, title: str, slide_num: int, total: int = 15):
    _bg(slide, WHITE)
    # Top slim accent bar
    _rect(slide, 0, 0, SW, 0.08, fill=NAVY)
    _rect(slide, 0, 0, 3.2, 0.08, fill=TEAL)
    # Section pill / tag
    _textbox(slide, 0.55, 0.24, 6.0, 0.28, section_tag.upper(), size=8.5, color=TEAL, bold=True)
    # Main title
    _textbox(slide, 0.55, 0.46, 12.2, 0.55, title, size=21.5, color=NAVY, bold=True)
    # Subtle rule below title
    _rect(slide, 0.55, 1.06, 12.23, 0.02, fill=LINE_SOFT)
    # Footer rule & text
    _rect(slide, 0.55, 7.03, 12.23, 0.015, fill=LINE_SOFT)
    _textbox(slide, 0.55, 7.09, 9.5, 0.28, "Prognoza Sectorială România (12–24 Luni)  •  Econometrie & Machine Learning  •  Decembrie 2026", size=8.2, color=MUTED)
    _textbox(slide, 11.4, 7.09, 1.38, 0.28, f"{slide_num} / {total}", size=8.5, color=NAVY, bold=True, align=PP_ALIGN.RIGHT)


def _style_table_cell(cell, text: str, size: float = 9.0, bold: bool = False, color: RGBColor = TEXT,
                      fill: RGBColor | None = None, align=PP_ALIGN.LEFT):
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = Inches(0.06)
    cell.margin_right = Inches(0.06)
    cell.margin_top = Inches(0.04)
    cell.margin_bottom = Inches(0.04)
    if fill is not None:
        cell.fill.solid()
        cell.fill.fore_color.rgb = fill
    tf = cell.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color


def _latest_res_dir(root: Path) -> Path:
    cands = sorted(
        p for p in root.iterdir()
        if p.is_dir()
        and re.match(r"^results_real_backtest_\d{4}-\d{2}-\d{2}$", p.name)
        and (p / "backtest_metrics_ex_covid.csv").exists()
    )
    if not cands:
        raise FileNotFoundError(f"Nu exista niciun folder results_real_backtest_YYYY-MM-DD in {root}")
    return cands[-1]


def _pick_csv(res_dir: Path, pattern: str) -> Path:
    matches = sorted(p for p in res_dir.glob(pattern) if "-Desktop-" not in p.name)
    if not matches:
        raise FileNotFoundError(f"CSV lipsa ({pattern}) in {res_dir}")
    return matches[-1]


def _fmt_ro_pct(v: float, dec: int = 2, signed: bool = True) -> str:
    s = f"{v:+.{dec}f}" if signed else f"{v:.{dec}f}"
    return s.replace("-", "−").replace(".", ",") + "%"


def main() -> None:
    ws_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Genereaza prezentarea PPTX din rezultatele backtest-ului real RO")
    parser.add_argument("--res-dir", type=str, default=None, help="Folder rezultate CSV (default: cel mai recent)")
    parser.add_argument("--fig-dir", type=str, default=None, help="Folder figuri PNG (default: /tmp/ro_paper_build/figures apoi research_paper/figures)")
    parser.add_argument("--out-pptx", type=str, default=None, help="Cale fisier PPTX output")
    parser.add_argument("--archive-tag", type=str, default=None, help="Tag arhiva YYYY-MM")
    args = parser.parse_args()

    res_dir = Path(args.res_dir) if args.res_dir else _latest_res_dir(ws_root)
    if not res_dir.is_absolute():
        res_dir = (ws_root / res_dir).resolve()
    if args.fig_dir:
        fig_dir = Path(args.fig_dir)
        if not fig_dir.is_absolute():
            fig_dir = (ws_root / fig_dir).resolve()
    else:
        fig_dir = Path("/tmp/ro_paper_build/figures") if (Path("/tmp/ro_paper_build/figures") / "fig1_historical_yoy_regimes.png").exists() else (ws_root / "research_paper" / "figures")

    Path("/tmp/ro_paper_build").mkdir(parents=True, exist_ok=True)
    out_tmp = Path("/tmp/ro_paper_build/Prezentare_Forecast_Sectorial_Romania_2026.pptx")

    # Incarcare dinamica CSV-uri reale pentru KPI-uri si tabele
    clv_df = pd.read_csv(_pick_csv(res_dir, "ro_real_clv20_validation.csv"))
    met_ec = pd.read_csv(_pick_csv(res_dir, "backtest_metrics_ex_covid.csv"))
    fc_q = pd.read_csv(_pick_csv(res_dir, "forecast_reconciled_quarterly_*.csv"))
    ann_df = pd.read_csv(_pick_csv(res_dir, "forecast_reconciled_annual_*.csv"))

    vab_h1 = met_ec[(met_ec["sector"] == "VAB_TOTAL") & (met_ec["horizon_Q"] == 1)].iloc[0]
    vab_h4 = met_ec[(met_ec["sector"] == "VAB_TOTAL") & (met_ec["horizon_Q"] == 4)].iloc[0]
    vab_h8 = met_ec[(met_ec["sector"] == "VAB_TOTAL") & (met_ec["horizon_Q"] == 8)].iloc[0]
    u8_str = f"{vab_h8['TheilU_vs_AR4']:.3f}".replace(".", ",")
    red1 = 100.0 * (1.0 - float(vab_h1["TheilU_vs_AR4"]))
    red4 = 100.0 * (1.0 - float(vab_h4["TheilU_vs_AR4"]))
    red8 = 100.0 * (1.0 - float(vab_h8["TheilU_vs_AR4"]))
    mae_max = float(clv_df["mae_diff_pp"].max())
    diff_max = float(clv_df["max_diff_pp"].max())
    ch_48 = met_ec[met_ec["horizon_Q"].isin([4, 8])]["champion"].value_counts()
    n_bvar_dfm = int(ch_48.get("BVAR", 0) + ch_48.get("DFM", 0))
    mase_ok = int((met_ec["MASE"] < 1.0).sum())
    ann_years = sorted(ann_df["an"].unique())
    yr_a, yr_b = (ann_years[1], ann_years[2]) if len(ann_years) >= 3 else (ann_years[0], ann_years[-1])
    vab_26 = float(ann_df[(ann_df["an"] == yr_a) & (ann_df["sector"] == "VAB_TOTAL")]["yoy_anual_pct"].iloc[0])
    vab_27 = float(ann_df[(ann_df["an"] == yr_b) & (ann_df["sector"] == "VAB_TOTAL")]["yoy_anual_pct"].iloc[0])
    vab_28 = float(ann_df[(ann_df["an"] == ann_years[-1]) & (ann_df["sector"] == "VAB_TOTAL")]["yoy_anual_pct"].iloc[0])
    vab_q_df = fc_q[fc_q["sector"] == "VAB_TOTAL"].sort_values("orizont_Q")

    prs = Presentation()
    prs.slide_width = Inches(SW)
    prs.slide_height = Inches(SH)
    blank = prs.slide_layouts[6]

    # ======================================================================
    # SLIDE 1 — COPERTA (NAVY HERO)
    # ======================================================================
    s1 = prs.slides.add_slide(blank)
    _bg(s1, NAVY)
    # Decorative geometric accents
    _rect(s1, 0, 0, 0.22, SH, fill=TEAL)
    _rect(s1, 9.6, 0, 3.733, SH, fill=NAVY_DEEP)
    _rect(s1, 9.6, 0, 0.04, SH, fill=TEAL)
    # Badge
    badge = _rect(s1, 0.85, 1.35, 5.2, 0.42, fill=TEAL, rounded=True)
    _textbox(s1, 0.95, 1.40, 5.0, 0.34, "RESEARCH PAPER  •  MODELARE MACRO & ML  •  ROMÂNIA", size=9.2, color=WHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    # Title
    _textbox(s1, 0.85, 2.05, 8.3, 2.0, "Prognoza Sectorială pe Termen Scurt\n(12–24 Luni) în Economia României", size=34, color=WHITE, bold=True, line_sp=1.14)
    # Subtitle
    _textbox(s1, 0.85, 3.92, 8.1, 1.15, "Cadru hibrid econometric și Machine Learning cu frecvență mixtă,\npropagare Input–Output Leontief, reconciliere contabilă MinT-Shrink\nși incertitudine Split Conformal — aplicație empirică 2008Q1–2028Q3", size=14.5, color=RGBColor(0xCB, 0xD5, 0xE1), line_sp=1.28)
    # Sector pills
    sectors = ["Industrie (B–E)", "Servicii (G–U)", "IT&C (J62–J63)", "Logistică (H)", "Construcții (F)", "Agricultură (A)"]
    px, py = 0.85, 5.45
    for idx, sec in enumerate(sectors):
        col_x = px + (idx % 3) * 2.55
        row_y = py + (idx // 3) * 0.52
        _rect(s1, col_x, row_y, 2.36, 0.40, fill=RGBColor(0x18, 0x3F, 0x7A), border=RGBColor(0x3B, 0x82, 0xF6), border_pt=0.6, rounded=True)
        _textbox(s1, col_x + 0.06, row_y + 0.03, 2.24, 0.34, sec, size=10.2, color=WHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    # Right panel summary metrics
    _textbox(s1, 10.0, 1.5, 2.9, 0.4, "REPERE EMPIRICE", size=9.5, color=RGBColor(0x5E, 0xEA, 0xD4), bold=True)
    hero_stats = [
        ("75 trim.", "2008Q1–2026Q3\n+ nowcast 2026Q4"),
        ("50 serii", "Predictori reali lunari &\ntrimestriali (48/50 în Q4)"),
        ("39 origini", "Backtest pseudo-real-time\nexpanding (2016Q4–2026Q2)"),
        ("0,653", "Theil-U VAB Total (24M)\nex-COVID vs. AR(4)"),
    ]
    for i, (big, sub) in enumerate(hero_stats):
        yy = 2.08 + i * 1.18
        _rect(s1, 10.0, yy, 2.9, 0.96, fill=RGBColor(0x10, 0x2C, 0x54), border=RGBColor(0x1D, 0x5B, 0x9B), border_pt=0.75, rounded=True)
        _textbox(s1, 10.16, yy + 0.10, 2.58, 0.40, big, size=20, color=WHITE, bold=True)
        _textbox(s1, 10.16, yy + 0.49, 2.58, 0.42, sub, size=8.8, color=RGBColor(0xCB, 0xD5, 0xE1), line_sp=1.12)
    _textbox(s1, 0.85, 6.82, 8.2, 0.35, "Decembrie 2026  •  Clasificare JEL: C32, C53, C55, E37, O52  •  SEC 2010 / CAEN Rev. 2 ↔ Rev. 3", size=9.5, color=RGBColor(0x94, 0xA3, 0xB8))
    _set_notes(s1, "Bun venit la prezentarea metodologiei și rezultatelor empirice pentru prognoza sectorială pe termen scurt (12–24 luni) a economiei României. Lucrarea acoperă 6 sectoare cheie, utilizează date reale 2008Q1–2026Q3 plus nowcast 2026Q4 și livrează prognoze reconciliate contabil MinT-Shrink până în 2028Q3.")

    # ======================================================================
    # SLIDE 2 — SINTEZA EXECUTIVA (4 KPI CARDS)
    # ======================================================================
    s2 = prs.slides.add_slide(blank)
    _header_footer(s2, "01 • Sinteză executivă", "Rezultate cheie: acuratețe validată și scenariu central 2026–2028", 2)
    kpis = [
        (f"{_fmt_ro_pct(vab_26)}  →  {_fmt_ro_pct(vab_27)}", f"VAB TOTAL {yr_a} / {yr_b}", f"Nowcast Q4: {_fmt_ro_pct(float(vab_q_df.iloc[0]['yoy_reconciliat_pct']))}, urmat de {_fmt_ro_pct(vab_27)} în {yr_b} și {_fmt_ro_pct(vab_28)} în {ann_years[-1]} (9L).", TEAL),
        (f"Theil-U = {u8_str}", "PERFORMANȚĂ 24 LUNI (h=8Q)", f"Ex-COVID pe VAB_TOTAL: ENS reduce RMSFE față de AR(4) cu {red1:.1f}% (3M), {red4:.1f}% (12M) și {red8:.1f}% (24M, DM p={float(vab_h8['DM_p_HLN']):.3f}).".replace(".", ","), STEEL),
        (f"MAE ≤ {mae_max:.4f} pp".replace(".", ","), "VALIDARE CLV20 EUROSTAT", f"Înlănțuirea annual-overlap din CP/PYP reproduce exact namq_10_a10 (max diff ≤ {diff_max:.5f} pp).".replace(".", ","), NAVY),
        ("≤ 8,88 × 10⁻¹⁶ pp", "ADITIVITATE MinT-Shrink", "Reconcilierea în spațiul contribuțiilor aditive c = w · g asigură coerență contabilă exactă SEC 2010 între cele 11 noduri.", PURPLE),
    ]
    for i, (val, lbl, desc, col) in enumerate(kpis):
        cx = 0.55 + i * 3.12
        _rect(s2, cx, 1.48, 2.92, 2.28, fill=ICE, border=CARD_BORDER, border_pt=0.8, rounded=True)
        _rect(s2, cx, 1.48, 2.92, 0.10, fill=col)
        _textbox(s2, cx + 0.16, 1.72, 2.60, 0.30, lbl, size=8.3, color=col, bold=True)
        _textbox(s2, cx + 0.16, 2.08, 2.60, 0.55, val, size=18.5, color=NAVY, bold=True)
        _textbox(s2, cx + 0.16, 2.70, 2.60, 0.96, desc, size=9.8, color=TEXT, line_sp=1.18)

    # Bottom 2-column executive takeaways
    _rect(s2, 0.55, 4.10, 5.95, 2.62, fill=WHITE, border=CARD_BORDER, border_pt=0.8, rounded=True)
    _rect(s2, 0.55, 4.10, 0.10, 2.62, fill=TEAL)
    _textbox(s2, 0.80, 4.25, 5.5, 0.35, "Concluzii metodologice", size=13, color=NAVY, bold=True)
    _bullets(s2, 0.80, 4.66, 5.45, 1.95, [
        ("Complementaritate dovedită:", "DFM și BVAR câștigă 14 din 22 de cazuri sector × {4Q, 8Q}; ENet-MIDAS domină semnalele scurte (VAB Total, Agricultură p=0,043)."),
        ("Dezagregare Denton–Cholette + RAS:", "Elimină artefactul negativ Q2 2021 din B3_IND_BDE (−5035% → [−35,7%, +31,3%]) și construiește H și J62–J63."),
        ("Diagnostic onest ML:", "FA-GBDT degradează la h≥4Q pe eșantioane mici (T=40..75) în sectoare volatile → restricționare recomandată în v2."),
    ], size=10.5, space_after=7.0)

    _rect(s2, 6.83, 4.10, 5.95, 2.62, fill=WHITE, border=CARD_BORDER, border_pt=0.8, rounded=True)
    _rect(s2, 6.83, 4.10, 0.10, 2.62, fill=AMBER)
    _textbox(s2, 7.08, 4.25, 5.5, 0.35, "Implicații macroeconomice 2026–2028", size=13, color=NAVY, bold=True)
    _bullets(s2, 7.08, 4.66, 5.45, 1.95, [
        ("2026 (−0,44%):", "Presiune din Industrie (−3,85%, −0,71 pp) și Servicii (−1,40%, −0,93 pp), atenuată de Construcții (+8,05%) și Agricultură (+8,53%)."),
        ("Rebound 2027–2028:", "Serviciile devin motorul principal (+1,50 pp în 2027; +2,23 pp în 2028), susținute de IT&C (+8,2% / +9,3%) și Construcții."),
        ("Risc și incertitudine:", "Benzi Split Conformal 90% înguste pe VAB Total (±3,0..4,7 pp), dar largi pe Logistică (±29..52 pp) și Agricultură (±19..25 pp)."),
    ], size=10.5, space_after=7.0, bullet_color=AMBER)
    _set_notes(s2, "Slide de sinteză executivă. Subliniați cele 4 KPI-uri validate empiric din backtest-ul real: revenirea VAB Total de la -0,44% în 2026 la +1,75% în 2027, Theil-U = 0,653 la 24 luni, validarea CLV20 la 0,0005 pp și eroarea MinT-Shrink la precizie de mașină.")

    # ======================================================================
    # SLIDE 3 — CELE 3 REGIMURI & 7 RUPTURI STRUCTURALE ALE ROMANIEI
    # ======================================================================
    s3 = prs.slides.add_slide(blank)
    _header_footer(s3, "02 • Context și provocare", "Trei regimuri informaționale și șapte rupturi structurale în România", 3)
    regimes = [
        ("REGIMUL 1: h = 0–3 LUNI (Q0–Q1)", "Nowcasting & Ragged-Edge", "Indicatori hard lunari (IPI, CNS, COM), sondaje instantanee (PMI, ESI), rezolvarea asincroniei calendaristice.", "Modele: DFM, U-MIDAS, ENet-MIDAS", TEAL),
        ("REGIMUL 2: h = 4–12 LUNI (Q2–Q4)", "Ciclu Short-Term & Șocuri", "Comenzi noi, autorizații construire, Germania/Zona Euro (Ifo, IPI DE), dobânzi, climat și costuri energetice.", "Modele: BVAR, DFM, ENet-MIDAS, FA-GBDT", STEEL),
        ("REGIMUL 3: h = 13–24 LUNI (Q5–Q8)", "Tranziție, IO & Revenire la Medie", "Propagare Input–Output Leontief, echilibre sectoriale, trenduri mature și scenarii fiscale/europene exogene.", "Modele: BVAR, DFM, IO-Network VAR, MinT", NAVY),
    ]
    for i, (tag, t, body, mods, col) in enumerate(regimes):
        rx = 0.55 + i * 4.18
        _rect(s3, rx, 1.38, 3.88, 1.92, fill=ICE, border=CARD_BORDER, border_pt=0.8, rounded=True)
        _rect(s3, rx, 1.38, 3.88, 0.34, fill=col)
        _textbox(s3, rx + 0.12, 1.42, 3.64, 0.28, tag, size=8.4, color=WHITE, bold=True)
        _textbox(s3, rx + 0.14, 1.80, 3.60, 0.34, t, size=12.5, color=NAVY, bold=True)
        _textbox(s3, rx + 0.14, 2.16, 3.60, 0.72, body, size=9.4, color=TEXT, line_sp=1.15)
        _textbox(s3, rx + 0.14, 2.92, 3.60, 0.30, mods, size=8.5, color=col, bold=True)

    _textbox(s3, 0.55, 3.55, 12.2, 0.36, "Cele 7 particularități structurale ale României (2020–2027) integrate în designul modelului", size=13.5, color=NAVY, bold=True)
    shocks = [
        ("1. Revizuiri INS", "Semnal (T+45), P1 (T+65), P2 (T+95), Definitiv — deseori 0,5–1,2 pp; impune backtest pseudo-real-time."),
        ("2. CAEN Rev. 2 ↔ Rev. 3", "Din ian. 2025: vechea secțiune J se scindează în J (media) + K (IT pur); izolare prin J62–J63."),
        ("3. Șoc fiscal EDP (2023–26)", "Eliminarea facilităților IT/Construcții/Agri (OUG 156/2024) + modificări TVA (OUG 52/2026)."),
        ("4. Schengen terestru & A7/A0", "De la 1 ian. 2025: salt de productivitate și transparență (e-Transport) în Logistică (CAEN H)."),
        ("5. Vârful PNRR (aug. 2026)", "Profil neliniar în Construcții: risc de cliff-effect în 2026Q4–2027 la tranziția spre CFM 2021–2027."),
        ("6. Cuplare DE & Energie", "Industria C depinde de lanțul auto/electric german; BDE reacționează neliniar la hidro și prețuri energie."),
        ("7. Volatilitate agro-climatică", "Agricultura (~4% din VAB) explică 30–50% din surprizele trimestriale ale PIB în T3 (secetă SPEI)."),
    ]
    for idx, (st, sd) in enumerate(shocks):
        col_i = idx if idx < 4 else idx - 4
        row_i = 0 if idx < 4 else 1
        bx = 0.55 + col_i * 3.10 if row_i == 0 else 0.55 + col_i * 4.14
        bw = 2.94 if row_i == 0 else 3.96
        by = 4.02 + row_i * 1.42
        _rect(s3, bx, by, bw, 1.24, fill=WHITE, border=CARD_BORDER, border_pt=0.75, rounded=True)
        _rect(s3, bx, by, 0.08, 1.24, fill=(CRIMSON if idx in (2, 6) else STEEL))
        _textbox(s3, bx + 0.16, by + 0.12, bw - 0.24, 0.30, st, size=10.5, color=NAVY, bold=True)
        _textbox(s3, bx + 0.16, by + 0.44, bw - 0.24, 0.72, sd, size=9.1, color=TEXT, line_sp=1.15)
    _set_notes(s3, "Explicați de ce un model generic de manual eșuează pe România: pe orizont 0–24 luni se schimbă sursa semnalului (de la PMI/IPI la relații IO și scenarii), iar șapte rupturi structurale — în special CAEN Rev.3, eliminarea scutirilor fiscale 2025, Schengen terestru și PNRR — trebuie modelate explicit.")

    # ======================================================================
    # SLIDE 4 — REVIEW OF THE LITERATURE (4 PILONI + INSTITUTII)
    # ======================================================================
    s4 = prs.slides.add_slide(blank)
    _header_footer(s4, "03 • Review of the literature", "Patru piloni științifici (2004–2026) și alinierea la practica instituțională", 4)
    pillars = [
        ("1. DFM & Frecvență Mixtă", TEAL, [
            ("Giannone, Reichlin & Small (2008):", "Nowcasting cu factori dinamici și filtru Kalman pe date asincrone."),
            ("Bańbura et al. (2013):", "Estimare EM și descompunere news pe fluxul real-time."),
            ("Ghysels et al. (2004, 2007):", "MIDAS cu polinoame Beta / Exponential Almon."),
            ("Foroni et al. (2015):", "U-MIDAS superior pentru raport mic m = 3 (lunar→trim.)."),
        ]),
        ("2. Bayesian VAR & Șocuri Extreme", STEEL, [
            ("Schorfheide & Song (2015):", "MF-BVAR în spațiul stărilor lunar–trimestrial."),
            ("Giannone, Lenza & Primiceri (2015):", "Selecție ierarhică a hiperparametrilor Minnesota."),
            ("Carriero et al. (2019):", "Volatilitate stochastică (SV) în BVAR de dimensiune mare."),
            ("Lenza & Primiceri (2022):", "Scalare varianță COVID-19 pentru a proteja coeficienții."),
        ]),
        ("3. ML Macroeconomic & Rețele IO", PURPLE, [
            ("Goulet Coulombe et al. (2022):", "Neliniaritatea ajută în crize; regularizarea liniară domină pe Small-T."),
            ("Babii, Ghysels & Striaukas (2022):", "sg-LASSO-MIDAS (ℓ₁+ℓ₂) robust la cozi groase."),
            ("Goulet Coulombe (2024) / Lim (2021):", "Macro Random Forest, TFT & N-HiTS (panel global CEE)."),
            ("Acemoglu et al. (2012) / Pesaran (2004):", "Propagarea șocurilor în rețele asimetrice Input–Output."),
        ]),
        ("4. Benchmark, MinT & Conformal", NAVY, [
            ("Denton (1971); Cholette (1984):", "Dezagregare temporală proporțională cu indicator de volum."),
            ("Wickramasuriya et al. (2019):", "Reconciliere MinT-Shrink (Ledoit–Wolf 2004) optimă MSE."),
            ("Athanasopoulos (2017); Panagiotelis (2023):", "Ierarhii temporale (THieF) și reconciliere probabilistică."),
            ("Lei et al. (2018); Gibbs & Candès (2021):", "Split Conformal Prediction (acoperire finită 1−α)."),
        ]),
    ]
    for i, (ptitle, col, items) in enumerate(pillars):
        px = 0.55 + (i % 2) * 6.22
        py = 1.38 + (i // 2) * 2.15
        _rect(s4, px, py, 6.00, 1.98, fill=ICE, border=CARD_BORDER, border_pt=0.8, rounded=True)
        _rect(s4, px, py, 6.00, 0.36, fill=col)
        _textbox(s4, px + 0.14, py + 0.05, 5.7, 0.28, ptitle, size=11.0, color=WHITE, bold=True)
        _bullets(s4, px + 0.12, py + 0.44, 5.76, 1.48, items, size=9.2, space_after=4.5, bullet_color=col)

    # Bottom institutional bar
    _rect(s4, 0.55, 5.78, 12.23, 0.96, fill=WHITE, border=STEEL, border_pt=0.9, rounded=True)
    _textbox(s4, 0.78, 5.88, 11.75, 0.26, "ALINIERE LA PRACTICA INSTITUȚIONALĂ INTERNAȚIONALĂ ȘI LOCALĂ", size=8.6, color=STEEL, bold=True)
    _textbox(s4, 0.78, 6.18, 3.7, 0.48, "BNR: suite multi-model complementare (RA-DFM, MF-BVAR, MIDAS, Bridge) și news.", size=9.1, color=TEXT)
    _textbox(s4, 4.72, 6.18, 3.7, 0.48, "CNSP: abordare pe ofertă (VAB pe ramuri), energie, agricultură și investiții PNRR.", size=9.1, color=TEXT)
    _textbox(s4, 8.66, 6.18, 3.8, 0.48, "BCE / DG ECFIN: expunere GVC Germania, sondaje ESI/PMI și evaluare pseudo-real-time.", size=9.1, color=TEXT)
    _set_notes(s4, "Prezentăm sinteza literaturii 2004–2026 grupată pe 4 piloni care fundamentează direct fiecare modul al pipeline-ului nostru, plus alinierea explicită cu practica BNR, CNSP și BCE/DG ECFIN.")

    # ======================================================================
    # SLIDE 5 — SOLUTIA PROPUSA: ARHITECTURA END-TO-END (DIAGRAMA VECTORIALA)
    # ======================================================================
    s5 = prs.slides.add_slide(blank)
    _header_footer(s5, "04 • Soluția propusă", "Arhitectura hibridă end-to-end: de la date brute la prognoze reconciliate", 5)

    stages = [
        ("1. DATE &\nDEZAGREGARE", "Eurostat namq/nama\nINS TEMPO (+24.859 cel.)\nDenton–Cholette + RAS\nCLV20 & Laspeyres", NAVY),
        ("2. FEATURE STORE\n& REȚEA IO", "50 predictori reali\nBeta-MIDAS (K=5)\nRagged-edge 2026Q4\nLeontief (W_down, W_up)", STEEL),
        ("3. SUITE DE\n5 MODELE", "AR(4) direct Ridge\nMinnesota BVAR(2)\nDFM (PCA r=3 + VAR)\nENet-MIDAS | FA-GBDT", TEAL),
        ("4. ANSAMBLU &\nNOWCAST", "Inverse-MSE Shrinkage\n(ψ = 1,5, γ = 0,35)\n+ Nowcast Ridge Bridge\n(50/50 pe 2026Q4)", AMBER),
        ("5. RECONCILIERE\n& INCERTITUDINE", "MinT-Shrink (LW)\nîn spațiul c = w · g\nSplit Conformal 90%\nAgregare 2025–2028", PURPLE),
    ]
    for i, (st, sb, col) in enumerate(stages):
        sx = 0.55 + i * 2.50
        _rect(s5, sx, 1.48, 2.22, 2.08, fill=ICE, border=col, border_pt=1.4, rounded=True)
        _rect(s5, sx, 1.48, 2.22, 0.58, fill=col)
        _textbox(s5, sx + 0.08, 1.53, 2.06, 0.48, st, size=9.8, color=WHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, line_sp=1.08)
        _textbox(s5, sx + 0.10, 2.16, 2.02, 1.28, sb, size=9.2, color=TEXT, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, line_sp=1.28)
        if i < 4:
            arr = s5.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(sx + 2.24), Inches(2.36), Inches(0.24), Inches(0.32))
            arr.fill.solid()
            arr.fill.fore_color.rgb = MUTED
            arr.line.fill.background()

    # Hierarchy box (11 nodes / 8 leaves)
    _rect(s5, 0.55, 3.88, 7.65, 2.84, fill=WHITE, border=CARD_BORDER, border_pt=0.85, rounded=True)
    _textbox(s5, 0.78, 4.00, 7.1, 0.30, "IERARHIA CONTABILĂ SEC 2010 — MATRICEA S (11 NODURI × 8 FRUNZE)", size=9.4, color=NAVY, bold=True)
    # Level 0
    _rect(s5, 3.25, 4.40, 2.25, 0.44, fill=NAVY, rounded=True)
    _textbox(s5, 3.30, 4.44, 2.15, 0.36, "VAB_TOTAL (100%)", size=9.6, color=WHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    # Level 1
    l1 = [("B1_AGR\n(A)", 0.78, 1.05, GREEN), ("IND\n(B–E)", 1.98, 1.85, STEEL), ("B4_CON\n(F)", 3.98, 1.05, RGBColor(0x03, 0x69, 0xA1)), ("SRV_TOT\n(G–U)", 5.18, 2.80, TEAL)]
    for lbl, lx, lw, col in l1:
        _rect(s5, lx, 5.12, lw, 0.50, fill=col, rounded=True)
        _textbox(s5, lx + 0.03, 5.15, lw - 0.06, 0.44, lbl, size=8.3, color=WHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, line_sp=1.05)
    # Level 2 leaves
    l2 = [("B2_IND_C\n(C)", 1.98, 0.88), ("B3_BDE\n(B,D,E)", 2.95, 0.88), ("B5_LOG\n(H*)", 5.18, 0.66), ("B6_ITC\n(J62-63*)", 5.89, 0.66), ("B7\n(G+I)", 6.60, 0.66), ("B8\n(K–U)", 7.31, 0.67)]
    for lbl, lx, lw in l2:
        _rect(s5, lx, 5.86, lw, 0.52, fill=ICE, border=CARD_BORDER, border_pt=0.8, rounded=True)
        _textbox(s5, lx + 0.02, 5.89, lw - 0.04, 0.46, lbl, size=7.1, color=NAVY, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, line_sp=1.05)
    _textbox(s5, 0.78, 6.42, 7.2, 0.24, "*Noduri DERIVATE prin dezagregare Denton–Cholette + RAS ancorată anual pe Eurostat nama_10_a64.", size=7.6, color=MUTED, italic=True)

    # Anti-leakage panel
    _rect(s5, 8.48, 3.88, 4.30, 2.84, fill=TEAL_LIGHT, border=TEAL, border_pt=0.9, rounded=True)
    _textbox(s5, 8.70, 4.02, 3.9, 0.30, "GARANȚII ANTI-LEAKAGE (STRICT)", size=9.4, color=TEAL, bold=True)
    _bullets(s5, 8.68, 4.40, 3.92, 2.22, [
        ("Expanding-window:", "PCA, scalare, CV și Ledoit–Wolf estimate strict pe t ≤ t₀."),
        ("Imputare pe fold:", "Mediana valorilor lipsă calculată exclusiv pe train."),
        ("Clipare asimetrică:", "±25% (non-agri) / ±45% (agri) doar pe train; y_true OOS intact."),
        ("CAEN Rev.2 ↔ Rev.3:", "B6_ITC izolează J62–J63 pentru continuitate la ruptura 2025."),
    ], size=9.5, space_after=6.5, bullet_color=TEAL)
    _set_notes(s5, "Arhitectura este complet modulară și implementată în Python. Fiecare bloc — de la dezagregarea Denton-Cholette și operatorul Leontief până la MinT-Shrink — rulează strict cauzal în expanding-window fără look-ahead leakage.")

    # ======================================================================
    # SLIDE 6 — DATE REALE & VALIDARE CLV20
    # ======================================================================
    s6 = prs.slides.add_slide(blank)
    _header_footer(s6, "05 • Date și validare contabilă", "Set consolidat real (2008Q1–2026Q4): 50 predictori și precizie CLV20", 6)

    # Left: data blocks table
    tbl_s = s6.shapes.add_table(7, 3, Inches(0.55), Inches(1.40), Inches(7.15), Inches(3.85))
    t = tbl_s.table
    t.columns[0].width = Inches(2.05)
    t.columns[1].width = Inches(1.05)
    t.columns[2].width = Inches(4.05)
    headers = [("Bloc tematic", PP_ALIGN.LEFT), ("Serii", PP_ALIGN.CENTER), ("Surse reale & operațiuni de curățare", PP_ALIGN.LEFT)]
    for c_i, (h, al) in enumerate(headers):
        _style_table_cell(t.cell(0, c_i), h, size=9.2, bold=True, color=WHITE, fill=NAVY, align=al)
    rows_d = [
        ("Sentiment & Sondaje", "12 (M)", "DG ECFIN RO/DE/EA, Ifo DE, BCR RO PMI (41 luni), EZ Serv. PMI"),
        ("Industrie & Energie", "8 (M)", "INS TEMPO reparate (+24.859 cel. .49), IND101/102/104, ENTSO-E hidro"),
        ("Construcții & Infra.", "8 (M/Q)", "INS CNS105/107, LOC108, ANCPI (4 luni recuperate), 130 km CNAIR"),
        ("Comerț, Serv. & Muncii", "10 (M)", "INS COM102B, PSC108 (H, I, J, J62, J63), salarii reale, IPC"),
        ("IT Global & Climat", "7 (M/Q)", "EXV3.DE (R²=0,9962 vs SX8P), NDX, BEA Soft, SPEI-3/6, MARS (535 r.)"),
        ("Fiscalitate & Regim", "5 (M/Q)", "OUG 52/2026, OUG 156/2024, Dir. 2026/2653, Schengen, COVID"),
    ]
    for r_i, (b, n, src) in enumerate(rows_d, start=1):
        bg = ICE if r_i % 2 == 1 else WHITE
        _style_table_cell(t.cell(r_i, 0), b, size=8.9, bold=True, color=NAVY, fill=bg)
        _style_table_cell(t.cell(r_i, 1), n, size=8.9, bold=True, color=TEAL, fill=bg, align=PP_ALIGN.CENTER)
        _style_table_cell(t.cell(r_i, 2), src, size=8.6, color=TEXT, fill=bg)

    # Bottom left callout: Ragged edge
    _rect(s6, 0.55, 5.48, 7.15, 1.18, fill=AMBER_LIGHT, border=AMBER, border_pt=0.85, rounded=True)
    _textbox(s6, 0.78, 5.60, 6.7, 0.28, "ACOPERIRE RAGGED-EDGE 2026Q4:  48 / 50 PREDICTORI OBSERVAȚI", size=9.8, color=RGBColor(0x92, 0x40, 0x0E), bold=True)
    _textbox(s6, 0.78, 5.90, 6.7, 0.64, "Lipsește în 2026Q4 doar EA20_ESI (oprit în 2025-12) și US_SOFT_CAPEX_YOY (trimestrial până în 2026Q3).\nToți indicatorii hard cheie (IPI, CNS, Retail, IPC, salarii) sunt disponibili până în 2026-10; PMI/ESI/Ifo până în 2026-11/12.", size=9.0, color=TEXT, line_sp=1.18)

    # Right: CLV20 validation table + Denton note
    _rect(s6, 8.00, 1.40, 4.78, 2.95, fill=ICE, border=CARD_BORDER, border_pt=0.8, rounded=True)
    _textbox(s6, 8.20, 1.54, 4.4, 0.32, "Validare CLV20 vs. Eurostat namq_10_a10", size=11.0, color=NAVY, bold=True)
    tbl_c = s6.shapes.add_table(5, 4, Inches(8.18), Inches(1.94), Inches(4.42), Inches(1.88)).table
    tbl_c.columns[0].width = Inches(1.22)
    tbl_c.columns[1].width = Inches(1.02)
    tbl_c.columns[2].width = Inches(1.02)
    tbl_c.columns[3].width = Inches(1.16)
    for ci, h in enumerate(["Nod", "MAE (pp)", "Max (pp)", "26Q3 (%)"]):
        _style_table_cell(tbl_c.cell(0, ci), h, size=8.4, bold=True, color=WHITE, fill=TEAL, align=(PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER))
    clv_rows = []
    clv_order = [("VAB_TOTAL", "VAB_TOTAL"), ("IND", "IND (B–E)"), ("B4_CON", "B4_CON (F)"), ("B1_AGR", "B1_AGR (A)")]
    clv_idx = clv_df.set_index("nod_ierarhie")
    for k, lbl in clv_order:
        if k in clv_idx.index:
            rr = clv_idx.loc[k]
            clv_rows.append((
                lbl,
                f"{float(rr['mae_diff_pp']):.5f}".replace(".", ","),
                f"{float(rr['max_diff_pp']):.5f}".replace(".", ","),
                _fmt_ro_pct(float(rr["yoy_2026Q3_calculat"]), dec=3),
            ))
    for ri, row in enumerate(clv_rows, start=1):
        bg = WHITE if ri % 2 == 1 else ICE
        for ci, val in enumerate(row):
            _style_table_cell(tbl_c.cell(ri, ci), val, size=8.4, bold=(ci == 0), color=(NAVY if ci == 0 else TEXT), fill=bg, align=(PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER))
    _textbox(s6, 8.20, 3.92, 4.4, 0.34, "75 trimestre comparate (2008Q1–2026Q3) — concordanță exactă.", size=8.0, color=MUTED, italic=True)

    # Denton-RAS box
    _rect(s6, 8.00, 4.58, 4.78, 2.08, fill=WHITE, border=STEEL, border_pt=0.85, rounded=True)
    _textbox(s6, 8.20, 4.72, 4.4, 0.30, "Dezagregare Denton–Cholette + RAS", size=11.0, color=STEEL, bold=True)
    _bullets(s6, 8.18, 5.06, 4.40, 1.48, [
        ("Split B–E → C + BDE:", "Elimină valorile negative (2007Q1: −355 mil.; 2021Q2: −208 mil. RON)."),
        ("150 iterații RAS:", "Garantează C + BDE ≡ B–E trimestrial și ancorare anuală nama_10_a64."),
        ("H și J62–J63:", "Reconstituite 1995Q1–2026Q3 (reziduu ≤ 1,46e-11 mil. RON)."),
    ], size=8.9, space_after=5.0, bullet_color=STEEL)
    _set_notes(s6, "Toate datele provin din surse oficiale reale și reparări verificate (24.859 celule sub-unitare INS recuperate, 535 rânduri JRC MARS verificate, proxy EXV3.DE validat cu R²=0,9962 față de SX8P). Validarea CLV20 confirmă erori sub 0,00051 pp.")

    # ======================================================================
    # SLIDE 7 — FIGURA 1: DINAMICA ISTORICA
    # ======================================================================
    s7 = prs.slides.add_slide(blank)
    _header_footer(s7, "06 • Date și fapte stilizate", "Dinamica istorică a VAB reale (2008Q1–2026Q3) și regimurile de șoc", 7)
    _add_image_fit(s7, fig_dir / "fig1_historical_yoy_regimes.png", 0.50, 1.18, 9.25, 5.72)
    _rect(s7, 9.95, 1.24, 2.83, 5.56, fill=ICE, border=CARD_BORDER, border_pt=0.8, rounded=True)
    _textbox(s7, 10.13, 1.40, 2.48, 0.34, "Fapte stilizate cheie", size=12.0, color=NAVY, bold=True)
    _bullets(s7, 10.11, 1.84, 2.50, 4.70, [
        ("VAB Total stabil:", "Medie +2,32%, σ = 4,32 pp; oscilează între −9,16% (20Q2) și +14,03% (21Q2)."),
        ("IT&C motor secular:", "Medie istorică +12,72% YoY, dar încetinire post-2024 sub efectul fiscal (26Q3: −2,7%)."),
        ("Logistică volatilă:", "Spike-uri autentice în 2012Q4 și 2022Q2–Q3 (+55,4%, tranzit cereale), σ = 17,7 pp."),
        ("Construcții ciclice:", "Avans puternic în 2025–2026 (26Q3: +15,3%) susținut de investiții și PNRR."),
        ("Agricultură extremă:", "σ = 14,9 pp; rebound +13,4% în 26Q3 după seceta severă din 2024Q3."),
        ("B3_IND_BDE curat:", "Fără artefacte: [−35,7%, +31,3%], σ = 14,8 pp."),
    ], size=9.2, space_after=8.0, bullet_color=TEAL)
    _set_notes(s7, "Figura 1 evidențiază contrastul dintre stabilitatea VAB Total (σ = 4,3 pp) și volatilitatea sectoarelor individuale (σ = 15–18 pp în Agricultură, Construcții, IT și Logistică), precum și impactul celor 4 regimuri majore de șoc: criza 2009–2010, COVID-19, criza energetică 2022–2023 și regimul fiscal/Schengen din 2025Q1.")

    # ======================================================================
    # SLIDE 8 — MODELE ECONOMETRICE & ML (ECUATII)
    # ======================================================================
    s8 = prs.slides.add_slide(blank)
    _header_footer(s8, "07 • Metodologie & ecuații", "Cele 5 familii de modele și operatorul Input–Output Leontief", 8)
    cards = [
        ("1. Minnesota BVAR(2)  •  8 noduri frunze", STEEL,
         "yₜ = c + Φ₁ yₜ₋₁ + Φ₂ yₜ₋₂ + uₜ\nVar(Φₗ,ᵢⱼ) = λ₁² / ℓ^(2λ₃)  [i = j]\nVar(Φₗ,ᵢⱼ) = (λ₁² λ₂² / ℓ^(2λ₃)) · (σᵢ/σⱼ)²  [i ≠ j]\n\nb̂ᵢ = (XᵀX + V₀,ᵢ⁻¹)⁻¹ (Xᵀyᵢ + V₀,ᵢ⁻¹ b₀,ᵢ)",
         "Hiperparametri: λ₁=0,22, λ₂=0,40, λ₃=1,50. Agregare bottom→total cu ponderi CP curente."),
        ("2. Dynamic Factor Model (DFM)", TEAL,
         "X_macro,t = Λ Fₜ + ξₜ     (PCA/SVD, r = 3)\nFₜ = c_F + A_F Fₜ₋₁ + ηₜ     (BVAR lag 1)\nyᵢ,ₜ = γᵢ,₀ + γᵢᵀ Fₜ + ρᵢ yᵢ,ₜ₋₁ + eᵢ,ₜ",
         "20 indicatori macro RO/DE/EA + punte RidgeCV pe fiecare dintre cele 11 noduri."),
        ("3. Structured Elastic-Net MIDAS", AMBER,
         "x̃ₜ = ∑ₖ∈ℳ wₖ(θ₁,θ₂) xₘ,ₜ₋ₖ    (Beta, K=5)\nmin  (1/2n) ∑ (yᵢ,ₜ₊ₕ − β₀ − x̃ₜᵀβ)²\n       + α [ ρ‖β‖₁ + (1−ρ)/2 ‖β‖₂² ]",
         "θ₁=1,2, θ₂=2,4; selecție ρ∈{0,2; 0,5; 0,8} prin CV=3. Ideal pe near-term & Agricultură."),
        ("4. Factor-Augmented GBDT (2 trepte)", PURPLE,
         "Treapta 1:  ŷ_lin = RidgeCV(X_lin)\nReziduu OOF bloc-temporal:  r = y − ŷ_lin,OOF\nTreapta 2:  ŷ = ŷ_lin + η · f_GBDT(X_lin)",
         "η=0,50, depth=3, n_est=40, lr=0,05. Fără random shuffle; captează praguri neliniare."),
    ]
    for i, (ct, col, eq, note) in enumerate(cards):
        cx = 0.55 + (i % 2) * 6.22
        cy = 1.35 + (i // 2) * 2.26
        _rect(s8, cx, cy, 6.00, 2.08, fill=WHITE, border=CARD_BORDER, border_pt=0.85, rounded=True)
        _rect(s8, cx, cy, 6.00, 0.36, fill=col)
        _textbox(s8, cx + 0.14, cy + 0.05, 5.7, 0.28, ct, size=10.5, color=WHITE, bold=True)
        _rect(s8, cx + 0.16, cy + 0.48, 5.68, 1.08, fill=ICE, border=LINE_SOFT, border_pt=0.7, rounded=True)
        _textbox(s8, cx + 0.26, cy + 0.54, 5.48, 0.96, eq, size=9.6, color=NAVY_DEEP, bold=True, valign=MSO_ANCHOR.MIDDLE, line_sp=1.22)
        _textbox(s8, cx + 0.18, cy + 1.62, 5.64, 0.40, note, size=8.6, color=MUTED, italic=True)

    # Bottom strip: AR4 + Leontief
    _rect(s8, 0.55, 5.88, 12.23, 0.88, fill=ICE, border=NAVY, border_pt=0.9, rounded=True)
    _textbox(s8, 0.78, 5.98, 5.4, 0.68, "5. Benchmark AR(4) direct (RidgeCV):\nyᵢ,ₜ₊ₕ = αᵢ,ₕ + ∑ₗ₌₀³ φᵢ,ₕ,ₗ yᵢ,ₜ₋ₗ + εᵢ,ₜ₊ₕ   (bază pentru Theil-U & DM-HLN)", size=9.2, color=NAVY, bold=True, line_sp=1.25)
    _rect(s8, 6.40, 6.00, 0.02, 0.64, fill=CARD_BORDER)
    _textbox(s8, 6.62, 5.98, 5.9, 0.68, "Operator Input–Output Leontief (lag 1T cauzal):\nL = (I₈ − A)⁻¹   |   s_down,t = W_down · gₜ₋₁   |   s_up,t = W_up · c_cost,t₋₁", size=9.2, color=NAVY, bold=True, line_sp=1.25)
    _set_notes(s8, "Toate ecuațiile corespund exact implementării din sectoral_forecaster_ro.py. Remarcați diversitatea structurală: BVAR cu shrinkage global, DFM cu factori comuni, ENet-MIDAS penalizat direct pe frecvență mixtă și FA-GBDT hibrid liniar+neliniar în 2 trepte.")

    # ======================================================================
    # SLIDE 9 — RECONCILIERE MinT-Shrink, CONFORMAL & TEST DM-HLN
    # ======================================================================
    s9 = prs.slides.add_slide(blank)
    _header_footer(s9, "08 • Reconciliere & inferență", "Ansamblu, MinT-Shrink, Split Conformal 90% și testul Diebold–Mariano", 9)
    cols3 = [
        ("ANSAMBLU & MinT-Shrink", TEAL,
         "Ponderare Inv-MSE Shrinkage:\nw_opt ∝ MSE^(−ψ),  ψ = 1,5\nw = (1 − γ) w_opt + γ/M,  γ = 0,35\n\nSpațiul contribuțiilor aditive:\ncᵢ,ₜ = wᵢ,ₜ₋₄ · gᵢ,ₜ^YoY\n\nProiecție optimă Ledoit–Wolf:\nP = S (Sᵀ Ŵ_shrink⁻¹ S)⁻¹ Sᵀ Ŵ_shrink⁻¹\nc̃ₕ = P · ĉ_base,ₕ   ⇒   g̃ᵢ,ₕ = c̃ᵢ,ₕ / wᵢ",
         "Verificare pe date reale (memorie):\n• VAB Total:  4,441e-16 pp\n• Servicii:      8,882e-16 pp\n• Industrie:    2,220e-16 pp"),
        ("SPLIT CONFORMAL 90%", STEEL,
         "Erori absolute ex-COVID:\neᵢ,ₕ^(k) = | yᵢ,ₖ − ŷᵢ,ₖ^ENS |\n\nCuantila finită (1 − α = 0,90):\np_lvl = min(1, ⌈(n_c + 1)(1 − α)⌉ / n_c)\nq̂₀,₉₀(i,h) = Quantile(|e|, p_lvl)\n\nInterval de predicție:\nℐ₉₀% = [ g̃ᵢ,ₕ − q̂₀,₉₀ ,  g̃ᵢ,ₕ + q̂₀,₉₀ ]",
         "Avantaj cheie: garanție distribution-free\nfără ipoteză gaussiană.\n\nPe VAB Total: ±2,96..4,65 pp;\nreflectă exact volatilitatea sectorială."),
        ("TESTE & EVALUARE OOS", NAVY,
         "Metrici relative:\nTheil-U = RMSFE_ENS / RMSFE_AR4\nMASE = MAE_ENS / MAE_sezonier\n\nDiebold–Mariano (1995) + HLN (1997):\ndₜ = e₁,ₜ² − e₂,ₜ²\nV̂_HAC = γ̂₀ + 2 ∑ (1 − k/h) γ̂ₖ\nDM_HLN = √[(T+1−2h+h(h−1)/T)/T]\n              · (d̄ / √(V̂_HAC / T))",
         "Distribuție H₀: t_(T_e − 1).\n\nDM < 0 ⇒ ENS are eroare mai mică\ndecât AR(4). Nucleu Bartlett (lag h−1)\ncorectează autocorelarea multi-orizont."),
    ]
    for i, (ht, col, eq, foot) in enumerate(cols3):
        cx = 0.55 + i * 4.18
        _rect(s9, cx, 1.42, 3.88, 5.24, fill=WHITE, border=CARD_BORDER, border_pt=0.85, rounded=True)
        _rect(s9, cx, 1.42, 3.88, 0.44, fill=col)
        _textbox(s9, cx + 0.14, 1.48, 3.60, 0.32, ht, size=10.5, color=WHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        _rect(s9, cx + 0.18, 2.04, 3.52, 3.12, fill=ICE, border=LINE_SOFT, border_pt=0.75, rounded=True)
        _textbox(s9, cx + 0.28, 2.14, 3.32, 2.92, eq, size=9.4, color=NAVY_DEEP, bold=True, valign=MSO_ANCHOR.MIDDLE, line_sp=1.24)
        _rect(s9, cx + 0.18, 5.34, 3.52, 1.12, fill=TEAL_LIGHT if i == 0 else (ICE if i == 1 else RGBColor(0xEE, 0xF2, 0xFF)), border=col, border_pt=0.6, rounded=True)
        _textbox(s9, cx + 0.28, 5.44, 3.32, 0.92, foot, size=8.6, color=TEXT, valign=MSO_ANCHOR.MIDDLE, line_sp=1.22)
    _set_notes(s9, "Slide-ul prezintă mecanismul exact de combinare, reconciliere MinT-Shrink în spațiul contribuțiilor aditive Laspeyres (eroare contabilă 1e-16), benzi neparametrice Split Conformal 90% și testarea statistică Diebold-Mariano cu corecție de eșantion finit Harvey-Leybourne-Newbold.")

    # ======================================================================
    # SLIDE 10 — FIGURA 2: BACKTEST EX-COVID (HEATMAP & RMSFE)
    # ======================================================================
    s10 = prs.slides.add_slide(blank)
    _header_footer(s10, "09 • Rezultate empirice (backtest)", "Performanța ex-COVID: ENS bate AR(4) pe VAB Total la toate orizonturile", 10)
    _add_image_fit(s10, fig_dir / "fig2_backtest_theil_u_heatmap.png", 0.50, 1.24, 9.15, 4.95)
    _rect(s10, 9.85, 1.24, 2.93, 4.95, fill=ICE, border=CARD_BORDER, border_pt=0.8, rounded=True)
    _textbox(s10, 10.03, 1.40, 2.58, 0.34, "Concluzii backtest", size=12.0, color=NAVY, bold=True)
    _bullets(s10, 10.01, 1.82, 2.60, 4.20, [
        ("VAB Total (ex-COVID):", "h=1Q: 0,838 (1,96 vs 2,34)\nh=4Q: 0,770 (2,49 vs 3,23)\nh=8Q: 0,653* (1,75 vs 2,67)"),
        ("Industrie (B–E):", "h=4Q: 0,823* (p=0,088)\nh=8Q: 0,827 (DFM=7,20)"),
        ("Agricultură (A):", "h=1Q: 0,898** (p=0,043; Full OOS p=0,013)."),
        ("Fin./B2B/Public:", "h=8Q: 0,934** (p=0,026)."),
        ("Full OOS (cu COVID):", "VAB Total h=8Q: Theil-U = 0,864* (p=0,063)."),
    ], size=9.2, space_after=8.0, bullet_color=GREEN)
    # Bottom summary strip
    _rect(s10, 0.55, 6.32, 12.23, 0.56, fill=NAVY, rounded=True)
    _textbox(s10, 0.78, 6.39, 11.75, 0.42, f"MASE < 1,00 în {mase_ok} din {len(met_ec)} celule  •  Origini expanding: n={int(vab_h1['n_oos'])} (1Q), n={int(vab_h4['n_oos'])} (4Q), n={int(vab_h8['n_oos'])} (8Q) ex-COVID.", size=9.8, color=WHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    _set_notes(s10, "Heatmap-ul din stânga arată raportul Theil-U (ENS/AR4): verde înseamnă câștig al ansamblului. VAB Total câștigă semnificativ la toate orizonturile (până la −34,7% RMSFE la 24 luni). Stelele indică semnificația statistică DM-HLN.")

    # ======================================================================
    # SLIDE 11 — FIGURA 3: CAMPIONI & DIAGNOSTIC FA-GBDT
    # ======================================================================
    s11 = prs.slides.add_slide(blank)
    _header_footer(s11, "10 • Diagnostic modele", "Modele campion per sector × orizont și lecția FA-GBDT pe Small-T", 11)
    _add_image_fit(s11, fig_dir / "fig3_champion_model_matrix.png", 0.50, 1.24, 9.25, 4.95)
    _rect(s11, 9.95, 1.24, 2.83, 4.95, fill=ICE, border=CARD_BORDER, border_pt=0.8, rounded=True)
    _textbox(s11, 10.12, 1.40, 2.50, 0.34, "Insight-uri metodologice", size=11.6, color=NAVY, bold=True)
    _bullets(s11, 10.10, 1.82, 2.52, 4.22, [
        ("Dominanța BVAR + DFM:", f"Câștigă {n_bvar_dfm} din 22 de celule la h = 4Q–8Q ({100.0 * n_bvar_dfm / 22.0:.0f}%), datorită regularizării globale."),
        ("ENet-MIDAS la semnale scurte:", "Campion VAB Total (1Q), Agricultură (1Q), Industrie (4Q) și Fin./B2B/Pub."),
        ("Degradare FA-GBDT (h=4Q):", "Pe T=40..75: SRV_TOT (−178%), Comerț/HoReCa (−77%), Logistică (−62%)."),
        ("Acțiune v2:", "Ponderea Softmax rulantă + eliminarea FA-GBDT la h ≥ 4Q pe serii volatile."),
    ], size=9.2, space_after=8.0, bullet_color=CRIMSON)
    _rect(s11, 0.55, 6.32, 12.23, 0.56, fill=CRIMSON_LIGHT, border=CRIMSON, border_pt=0.8, rounded=True)
    _textbox(s11, 0.78, 6.39, 11.75, 0.42, "Cazul special B5_LOG (Logistică, H): unicul sector unde AR(4) bate ENS la toate orizonturile → prioritate v2: trafic Port Constanța, tone-km rutier/feroviar & diesel.", size=9.5, color=CRIMSON, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    _set_notes(s11, "Figura 3 confirmă empiric literatura lui Goulet Coulombe et al. (2022): pe eșantioane macro mici (T=40..75), arborii de tip GBDT pot supra-ajusta masiv la orizonturi lungi (4Q–8Q) în sectoare volatile, deși ajută la h=1Q în Construcții și h=8Q în B3_IND_BDE.")

    # ======================================================================
    # SLIDE 12 — FIGURA 4: FAN CHART VAB TOTAL
    # ======================================================================
    s12 = prs.slides.add_slide(blank)
    _header_footer(s12, "11 • Prognoza agregată (2026Q4–2028Q3)", "Fan Chart VAB Total: contracție ușoară în 2026Q4, rebound gradual 2027–2028", 12)
    _add_image_fit(s12, fig_dir / "fig4_reconciled_fan_chart_vab.png", 0.52, 1.24, 9.25, 4.92)
    _rect(s12, 9.95, 1.24, 2.83, 4.92, fill=ICE, border=CARD_BORDER, border_pt=0.8, rounded=True)
    _textbox(s12, 10.12, 1.40, 2.48, 0.32, "Traiectorie trimestrială", size=11.6, color=NAVY, bold=True)
    tbl_q = s12.shapes.add_table(9, 3, Inches(10.08), Inches(1.80), Inches(2.58), Inches(3.25)).table
    tbl_q.columns[0].width = Inches(0.86)
    tbl_q.columns[1].width = Inches(0.86)
    tbl_q.columns[2].width = Inches(0.86)
    for ci, h in enumerate(["Trim.", "YoY %", "Banda 90%"]):
        _style_table_cell(tbl_q.cell(0, ci), h, size=7.8, bold=True, color=WHITE, fill=NAVY, align=PP_ALIGN.CENTER)
    vab_q = []
    for i_q, rq in vab_q_df.reset_index(drop=True).iterrows():
        q_lbl = str(rq["trimestru"])[2:] + (" (N)" if i_q == 0 else "")
        hw = (float(rq["conformal90_high_pct"]) - float(rq["conformal90_low_pct"])) / 2.0
        vab_q.append((
            q_lbl,
            f"{float(rq['yoy_reconciliat_pct']):+.2f}".replace("-", "−").replace(".", ","),
            f"±{hw:.2f}".replace(".", ","),
        ))
    for ri, row in enumerate(vab_q, start=1):
        bg = TEAL_LIGHT if ri == 1 else (WHITE if ri % 2 == 0 else ICE)
        for ci, val in enumerate(row):
            _style_table_cell(tbl_q.cell(ri, ci), val, size=7.8, bold=(ci < 2), color=(CRIMSON if ri == 1 and ci == 1 else (NAVY if ci == 0 else TEXT)), fill=bg, align=PP_ALIGN.CENTER)
    _textbox(s12, 10.12, 5.18, 2.48, 0.85, "Nota: Banda 90% Split Conformal\n(ex-COVID) rămâne strânsă:\n±2,96..4,65 pp (h=1Q/4Q/8Q).\n(N) = nowcast ragged-edge.", size=8.0, color=MUTED, line_sp=1.18)

    _rect(s12, 0.55, 6.32, 12.23, 0.56, fill=TEAL_LIGHT, border=TEAL, border_pt=0.8, rounded=True)
    _textbox(s12, 0.78, 6.39, 11.75, 0.42, "Profil macroeconomic: Trecere de la stagnare/contracție moderată (−0,46% în 2026Q4) la un ritm stabilizat în jur de +2,0%–+2,1% YoY în 2027Q4–2028Q3.", size=9.8, color=NAVY, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    _set_notes(s12, "Fan chart-ul VAB Total ilustrează traiectoria reconciliată MinT-Shrink comparată cu prognoza de bază ne-reconciliată (linia portocalie punctată) și benzile Split Conformal 90%. Punctul 2026Q4 combină 50% ansamblul h=1 și 50% regresia punte contemporană ragged-edge.")

    # ======================================================================
    # SLIDE 13 — FIGURA 5: CELE 6 SECTOARE
    # ======================================================================
    s13 = prs.slides.add_slide(blank)
    _header_footer(s13, "12 • Prognoză sectorială", "Traiectorii reconciliate 2022Q1–2028Q3 pentru cele 6 sectoare țintă", 13)
    _add_image_fit(s13, fig_dir / "fig5_sectoral_trajectories_6.png", 0.50, 1.18, 9.25, 5.72)
    _rect(s13, 9.95, 1.24, 2.83, 5.56, fill=ICE, border=CARD_BORDER, border_pt=0.8, rounded=True)
    _textbox(s13, 10.12, 1.40, 2.50, 0.32, "Citirea pe sectoare", size=11.6, color=NAVY, bold=True)
    _bullets(s13, 10.10, 1.82, 2.52, 4.78, [
        ("Industrie (B–E):", "Minim în 26Q4 (−5,2%), stabilizare treptată în 2027 (B2_IND_C +1,1%), dar B3_BDE rămâne negativ (−8,5%)."),
        ("Servicii (G–U):", "Accelerare constantă de la +0,3% (26Q4N) la +3,3% (28Q3); principala ancoră de creștere."),
        ("IT&C (J62–J63):", "După ajustarea fiscală din 2026 (−2,9%), revenire puternică spre +8..+11% YoY în 2027–2028."),
        ("Logistică (H):", "Moderare în 2027 (+0,6%), apoi accelerare la +3,3% (28Q3: +6,0%); incertitudine ridicată."),
        ("Construcții (F):", "Încetinire graduală post-PNRR (+10,4% în 27Q1 → +2..3% în 2028)."),
        ("Agricultură (A):", "Revenire spre medie (benzi largi ±19..25 pp; meteo viitor imprevizibil)."),
    ], size=8.9, space_after=7.0, bullet_color=STEEL)
    _set_notes(s13, "Figura 5 compară istoricul recent (2022–2026Q3), prognoza de bază ne-reconciliată, traiectoria finală MinT-Shrink și benzile Conformal 90% pentru fiecare dintre cele șase sectoare. Observați diferența mare de lărgime a benzilor între Servicii și sectoarele volatile (Logistică, Construcții, Agricultură).")

    # ======================================================================
    # SLIDE 14 — FIGURA 6: ANUAL 2025-2028 + TABEL CONTRIBUTII & CONFORMAL
    # ======================================================================
    s14 = prs.slides.add_slide(blank)
    _header_footer(s14, "13 • Agregare anuală & riscuri", "Descompunerea creșterii reale anuale VAB Total (2025–2028, pp)", 14)
    _add_image_fit(s14, fig_dir / "fig6_annual_contributions_waterfall.png", 0.50, 1.22, 7.65, 4.30)

    # Right: compact annual table
    tbl_a = s14.shapes.add_table(8, 5, Inches(8.35), Inches(1.24), Inches(4.43), Inches(3.25)).table
    ws_a = [1.27, 0.79, 0.79, 0.79, 0.79]
    for ci, w in enumerate(ws_a):
        tbl_a.columns[ci].width = Inches(w)
    for ci, h in enumerate(["Sector", "2025", "2026*", "2027", "2028†"]):
        _style_table_cell(tbl_a.cell(0, ci), h, size=8.0, bold=True, color=WHITE, fill=NAVY, align=(PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER))
    ann_rows = []
    sec_disp = [
        ("VAB_TOTAL", "VAB_TOTAL"), ("IND", "IND (B–E)"), ("SRV_TOT", "SRV_TOT"),
        ("B6_ITC", "B6_ITC (J62–63)"), ("B5_LOG", "B5_LOG (H)"),
        ("B4_CON", "B4_CON (F)"), ("B1_AGR", "B1_AGR (A)"),
    ]
    for code, lbl in sec_disp:
        vals_y = []
        for yr in ann_years[:4]:
            sub_a = ann_df[(ann_df["an"] == yr) & (ann_df["sector"] == code)]
            vals_y.append(_fmt_ro_pct(float(sub_a["yoy_anual_pct"].iloc[0])) if not sub_a.empty else "n/a")
        ann_rows.append((lbl, *vals_y))
    for ri, row in enumerate(ann_rows, start=1):
        bg = TEAL_LIGHT if ri == 1 else (WHITE if ri % 2 == 0 else ICE)
        for ci, val in enumerate(row):
            _style_table_cell(tbl_a.cell(ri, ci), val, size=8.0, bold=(ri == 1 or ci == 0), color=(NAVY if (ri == 1 or ci == 0) else TEXT), fill=bg, align=(PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER))
    _textbox(s14, 8.35, 4.54, 4.43, 0.95, "*2026 = 3Q realizat + Q4 nowcast.  †2028 = 9 luni (Q1–Q3).\nReziduu anual de înlănțuire Laspeyres între VAB Total și suma celor 8 contribuții sub-sectoriale: 0,0004–0,0161 pp.\n(B3_IND_BDE: −8,50% în 2027, −7,64% în 2028 — necesită validare exogenă a capacităților energetice.)", size=7.6, color=MUTED, line_sp=1.18)

    # Bottom strip: Conformal 90% half-widths
    _rect(s14, 0.55, 5.72, 12.23, 1.06, fill=ICE, border=CARD_BORDER, border_pt=0.8, rounded=True)
    _textbox(s14, 0.78, 5.82, 11.7, 0.25, "SEMILĂȚIMEA BENZILOR SPLIT CONFORMAL 90% (± pp YoY, ex-COVID) — REFLECTĂ VOLATILITATEA ISTORICĂ REALĂ", size=8.2, color=NAVY, bold=True)
    tbl_bw = s14.shapes.add_table(3, 8, Inches(0.75), Inches(6.10), Inches(11.83), Inches(0.58)).table
    bw_cols = [1.45, 1.48, 1.48, 1.48, 1.48, 1.48, 1.48, 1.50]
    for ci, w in enumerate(bw_cols):
        tbl_bw.columns[ci].width = Inches(w)
    bw_secs = ["VAB_TOTAL", "IND", "SRV_TOT", "B6_ITC", "B5_LOG", "B4_CON", "B1_AGR"]
    bw_data = [("Orizont", *bw_secs)]
    for h_val, h_lbl in ((4, "h = 4Q (12M)"), (8, "h = 8Q (24M)")):
        row_b = [h_lbl]
        for s_code in bw_secs:
            sub_b = fc_q[(fc_q["orizont_Q"] == h_val) & (fc_q["sector"] == s_code)]
            if not sub_b.empty:
                hw_b = (float(sub_b["conformal90_high_pct"].iloc[0]) - float(sub_b["conformal90_low_pct"].iloc[0])) / 2.0
                row_b.append(f"±{hw_b:.2f}".replace(".", ","))
            else:
                row_b.append("n/a")
        bw_data.append(tuple(row_b))
    for ri, row in enumerate(bw_data):
        for ci, val in enumerate(row):
            _style_table_cell(tbl_bw.cell(ri, ci), val, size=7.8, bold=(ri == 0 or ci <= 1), color=(WHITE if ri == 0 else (NAVY if ci == 0 else TEXT)), fill=(STEEL if ri == 0 else (WHITE if ri == 1 else ICE)), align=PP_ALIGN.CENTER)
    _set_notes(s14, "În 2027, Serviciile (+1,50 pp), Construcțiile (+0,52 pp) și IT&C (+0,47 pp) generează practic întreaga revenire a VAB Total (+1,75%), compensând declinul ușor din Industrie (−0,16 pp) și Agricultură (−0,08 pp). Notați transparența privind reziduul Laspeyres anual (sub 0,02 pp) și benzile Conformal largi pe sectoarele volatile.")

    # ======================================================================
    # SLIDE 15 — CONCLUZII, LIMITARI & FOAIE DE PARCURS v2
    # ======================================================================
    s15 = prs.slides.add_slide(blank)
    _header_footer(s15, "14 • Concluzii & pași următori", "Concluzii cheie și foaie de parcurs pentru versiunea v2", 15)

    # Left: 3 core conclusions
    _rect(s15, 0.55, 1.42, 5.75, 5.15, fill=NAVY, rounded=True)
    _textbox(s15, 0.85, 1.68, 5.15, 0.36, "CONCLUZII PRINCIPALE", size=11.5, color=RGBColor(0x5E, 0xEA, 0xD4), bold=True)
    concl = [
        ("1. Coerență contabilă & date reale", "Reconstrucția CLV20 reproduce Eurostat namq_10_a10 la MAE ≤ 0,00051 pp. Dezagregarea Denton–Cholette + RAS elimină artefactele negative, iar MinT-Shrink garantează aditivitate la 10⁻¹⁶ pp."),
        ("2. Valoare adăugată demonstrată OOS", "Ex-COVID, ansamblul ENS bate AR(4) pe VAB Total la toate orizonturile (Theil-U = 0,838 / 0,770 / 0,653), în Industrie la 12M (−17,7%) și în Agricultură la 3M (−10,2%, p=0,043)."),
        ("3. Scenariu central coerent 2026–2028", "După contracția modestă din 2026 (−0,44%), economia revine la +1,75% (2027) și +2,07% (2028, 9L), într-o tranziție condusă de Servicii, IT&C și Construcții."),
    ]
    for i, (ct, cb) in enumerate(concl):
        yy = 2.22 + i * 1.42
        _rect(s15, 0.85, yy, 5.15, 1.24, fill=RGBColor(0x14, 0x35, 0x6A), border=RGBColor(0x3B, 0x82, 0xF6), border_pt=0.6, rounded=True)
        _textbox(s15, 1.05, yy + 0.14, 4.78, 0.30, ct, size=11.2, color=WHITE, bold=True)
        _textbox(s15, 1.05, yy + 0.46, 4.78, 0.68, cb, size=9.4, color=RGBColor(0xDB, 0xE6, 0xF5), line_sp=1.18)

    # Right: 4 v2 roadmap cards
    _textbox(s15, 6.65, 1.44, 6.1, 0.34, "FOAIE DE PARCURS — VERSIUNEA v2 (Q1–Q2 2027)", size=11.5, color=TEAL, bold=True)
    roadmap = [
        ("PRIORITATE 1  •  Ponderare adaptivă", "Înlocuirea mediei fixe cu ponderare Softmax / Inverse-RMSFE rulantă și restricționarea FA-GBDT la h ≥ 4Q pe sectoarele volatile.", TEAL),
        ("PRIORITATE 2  •  Predictori Logistică & Energie", "Adăugarea traficului Port Constanța, tone-km rutier/feroviar și diesel pentru B5_LOG; scenarii exogene capacități/Neptun Deep pentru B3_IND_BDE.", STEEL),
        ("PRIORITATE 3  •  Global Panel CEE-4", "Antrenarea modelelor N-HiTS / TFT pe panelul România–Polonia–Cehia–Ungaria (NACE Rev. 2.1) pentru depășirea limitei T = 75.", PURPLE),
        ("PRIORITATE 4  •  Refresh 2026Q4 & Real-Time", "Actualizare după publicarea 2026Q4 (INS/Eurostat), EA20_ESI și arhivare automată a vintage-urilor Semnal/P1/P2 + reconciliere probabilistică.", AMBER),
    ]
    for i, (rt, rb, col) in enumerate(roadmap):
        yy = 1.92 + i * 1.18
        _rect(s15, 6.65, yy, 6.13, 1.02, fill=ICE, border=CARD_BORDER, border_pt=0.8, rounded=True)
        _rect(s15, 6.65, yy, 0.11, 1.02, fill=col)
        _textbox(s15, 6.92, yy + 0.12, 5.70, 0.28, rt, size=10.2, color=col, bold=True)
        _textbox(s15, 6.92, yy + 0.42, 5.70, 0.52, rb, size=9.2, color=TEXT, line_sp=1.15)
    _set_notes(s15, "Încheiere și pași concreți pentru versiunea v2 în Q1–Q2 2027. Toate fișierele sursă, scripturile Python, graficele 300 DPI și Research Paper-ul PDF (22 pagini) sunt complet reproductibile în folderul proiectului.")

    prs.save(str(out_tmp))
    print(f"[PPTX] Saved {out_tmp} ({out_tmp.stat().st_size / 1024:.1f} KB, {len(prs.slides)} slides)")

    dest_pptx = Path(args.out_pptx) if args.out_pptx else (ws_root / "Prezentare_Forecast_Sectorial_Romania_2026.pptx")
    if not dest_pptx.is_absolute():
        dest_pptx = (ws_root / dest_pptx).resolve()
    dest_pptx.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out_tmp, dest_pptx)
    print(f"[COPY] Saved {dest_pptx} ({dest_pptx.stat().st_size / 1024:.1f} KB)")
    if args.archive_tag:
        arch_dir = ws_root / "research_paper" / "archive"
        arch_dir.mkdir(parents=True, exist_ok=True)
        arch_pptx = arch_dir / f"Prezentare_Forecast_Sectorial_Romania_{args.archive_tag}.pptx"
        shutil.copy2(out_tmp, arch_pptx)
        print(f"[ARCHIVE] Saved {arch_pptx} ({arch_pptx.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
