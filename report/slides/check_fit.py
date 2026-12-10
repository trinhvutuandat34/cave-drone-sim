"""Text-fit check for the deck when no renderer is available.
Measures wrapped text with Calibri/Cambria metrics and compares with each box; also flags shapes off the slide.
Run: D:/report_venv/Scripts/python.exe report/slides/check_fit.py report/slides/team1_final_presentation.pptx
"""
import sys
from pptx import Presentation
from pptx.util import Emu
from PIL import ImageFont

F = "C:/Windows/Fonts/"
FONTS = {("Calibri", False): "calibri.ttf", ("Calibri", True): "calibrib.ttf", ("Cambria", False): "cambria.ttc", ("Cambria", True): "cambriab.ttf",
         ("Courier New", False): "cour.ttf", ("Courier New", True): "courbd.ttf"}
_cache = {}


def font(name, bold, px):
    key = (name if (name, bold) in FONTS else "Calibri", bold)
    k = (key, px)
    if k not in _cache:
        _cache[k] = ImageFont.truetype(F + FONTS[key], px)
    return _cache[k]


def wrap_lines(text, name, bold, pt, width_in):
    """Number of lines when text is wrapped to width_in at pt points (measured at 10 px per pt)."""
    f = font(name, bold, int(pt * 10))
    maxw = width_in * 72 * 10
    n = 0
    for para in text.split("\n"):
        words = para.split(" ")
        line = ""
        cnt = 1
        for w in words:
            t = (line + " " + w).strip()
            if f.getlength(t) <= maxw:
                line = t
            else:
                cnt += 1
                line = w
        n += cnt
    return n


prs = Presentation(sys.argv[1])
SW, SH = prs.slide_width, prs.slide_height
bad = 0
for i, slide in enumerate(prs.slides, 1):
    for sh in slide.shapes:
        if sh.left is None:
            continue
        if sh.left < 0 or sh.top < 0 or sh.left + sh.width > SW + 1000 or sh.top + sh.height > SH + 1000:
            print(f"slide {i}: '{sh.name}' leaves the slide"); bad += 1
        if sh.has_text_frame and sh.text_frame.text.strip():
            tf = sh.text_frame
            w_in = Emu(sh.width).inches - (Emu(tf.margin_left).inches + Emu(tf.margin_right).inches)
            h_in = Emu(sh.height).inches - (Emu(tf.margin_top).inches + Emu(tf.margin_bottom).inches)
            total = 0.0
            maxline = ""
            for p in tf.paragraphs:
                runs = [r for r in p.runs if r.text]
                if not runs:
                    total += 0.2; continue
                pt = max((r.font.size.pt if r.font.size else 18) for r in runs)
                bold = any(r.font.bold for r in runs)
                fname = next((r.font.name for r in runs if r.font.name), "Cambria" if sh.is_placeholder and sh.placeholder_format.type is not None and "TITLE" in str(sh.placeholder_format.type) else "Calibri")
                indent = 0.3 if p._p.pPr is not None and p._p.pPr.find('{http://schemas.openxmlformats.org/drawingml/2006/main}buChar') is not None else 0
                txt = "".join(r.text for r in p.runs)
                lines = wrap_lines(txt, fname, bold, pt, w_in - indent)
                after = 0
                if p._p.pPr is not None:
                    sa = p._p.pPr.find('{http://schemas.openxmlformats.org/drawingml/2006/main}spcAft')
                    if sa is not None:
                        v = sa[0].get("val")
                        after = int(v) / 100 / 72 if v else 0
                total += lines * pt * 1.2 / 72 + after
            if total > h_in * 1.0 + 0.02:
                print(f"slide {i}: '{sh.name}' needs {total:.2f} in, box {h_in:.2f} in :: {tf.text[:60]!r}"); bad += 1
        if sh.has_table if hasattr(sh, "has_table") else False:
            tbl = sh.table
            tot = 0
            for r in tbl.rows:
                need = 0
                for ci, c in enumerate(r.cells):
                    wcol = Emu(tbl.columns[ci].width).inches - 0.2
                    t = c.text_frame.text
                    runs = [x for p in c.text_frame.paragraphs for x in p.runs]
                    pt = max((x.font.size.pt if x.font.size else 14) for x in runs) if runs else 14
                    bold = any(x.font.bold for x in runs)
                    need = max(need, wrap_lines(t, "Calibri", bold, pt, wcol) * pt * 1.2 / 72 + 0.1)
                tot += max(need, Emu(r.height).inches)
            bottom = Emu(sh.top).inches + tot
            print(f"slide {i}: table est. height {tot:.2f} in, bottom {bottom:.2f} in (slide 7.5, footer 7.05)")
            if bottom > 6.95:
                bad += 1; print("   -> too low")
print("issues:", bad)
