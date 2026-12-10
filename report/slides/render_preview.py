"""Rough slide preview without LibreOffice: draws shapes, wrapped text, pictures and tables with PIL.
Charts are drawn as labelled boxes. Run:
D:/report_venv/Scripts/python.exe report/slides/render_preview.py deck.pptx out_dir
"""
import io, os, sys
from pptx import Presentation
from pptx.util import Emu
from pptx.enum.shapes import MSO_SHAPE_TYPE
from PIL import Image, ImageDraw, ImageFont

F = "C:/Windows/Fonts/"
FILES = {("Calibri", 0): "calibri.ttf", ("Calibri", 1): "calibrib.ttf", ("Cambria", 0): "cambria.ttc", ("Cambria", 1): "cambriab.ttf",
         ("Courier New", 0): "cour.ttf", ("Courier New", 1): "courbd.ttf"}
PPI = 90
THEME = {"bg1": "FFFFFF", "bg2": "F1F4F6", "tx1": "1B242C", "tx2": "2E3A45", "accent1": "F2A33A", "accent2": "2F7F86", "accent3": "1F77B4",
         "accent4": "E8710A", "accent5": "8A8F94", "accent6": "C0392B", "dk1": "1B242C", "lt1": "FFFFFF", "dk2": "2E3A45", "lt2": "F1F4F6"}
_c = {}


def fnt(name, bold, pt):
    k = (name if (name, 0) in FILES else "Calibri", int(bool(bold)))
    px = max(6, int(round(pt * PPI / 72)))
    if (k, px) not in _c:
        _c[(k, px)] = ImageFont.truetype(F + FILES[k], px)
    return _c[(k, px)]


def color_of(fill, default=None):
    try:
        if fill.type is None:
            return default
        c = fill.fore_color
        if c.type == 1:
            return "#" + str(c.rgb)
        return "#" + THEME.get(str(c.theme_color).split(".")[-1].split(" ")[0].lower().replace("background_", "bg").replace("text_", "tx"), "808080")
    except Exception:
        return default


def run_color(r, default):
    try:
        c = r.font.color
        if c.type == 1:
            return "#" + str(c.rgb)
        if c.type == 2:
            m = {"BACKGROUND_1": "bg1", "BACKGROUND_2": "bg2", "TEXT_1": "tx1", "TEXT_2": "tx2", "ACCENT_1": "accent1", "ACCENT_2": "accent2",
                 "ACCENT_3": "accent3", "ACCENT_4": "accent4", "ACCENT_5": "accent5", "ACCENT_6": "accent6"}
            return "#" + THEME[m.get(str(c.theme_color).split(".")[-1].split(" ")[0], "tx1")]
    except Exception:
        pass
    return default


def draw_text(d, tf, x, y, w, h, bg_dark, is_title=False):
    ml, mr, mt, mb = (Emu(tf.margin_left).inches, Emu(tf.margin_right).inches, Emu(tf.margin_top).inches, Emu(tf.margin_bottom).inches)
    maxw = (w - (ml + mr) * PPI)
    cy = y + mt * PPI
    paras = []
    total = 0
    for p in tf.paragraphs:
        runs = [r for r in p.runs if r.text]
        if not runs:
            paras.append((None, 0.2 * PPI)); total += 0.2 * PPI; continue
        pt = max((r.font.size.pt if r.font.size else 16) for r in runs)
        bold = any(r.font.bold for r in runs)
        name = next((r.font.name for r in runs if r.font.name), "Cambria" if is_title else "Calibri")
        bullet = p._p.pPr is not None and p._p.pPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}buChar") is not None
        col = run_color(runs[0], "#FFFFFF" if bg_dark else "#1B242C")
        f = fnt(name, bold, pt)
        ind = 0.3 * PPI if bullet else 0
        words = "".join(r.text for r in p.runs).replace("\n", " \n ").split(" ")
        lines, cur = [], ""
        for wd in words:
            if wd == "\n":
                lines.append(cur); cur = ""; continue
            t = (cur + " " + wd).strip()
            if f.getlength(t) <= maxw - ind:
                cur = t
            else:
                lines.append(cur); cur = wd
        lines.append(cur)
        after = 0
        if p._p.pPr is not None:
            sa = p._p.pPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}spcAft")
            if sa is not None and sa[0].get("val"):
                after = int(sa[0].get("val")) / 100 / 72 * PPI
        lh = pt * 1.2 * PPI / 72
        paras.append((dict(lines=lines, f=f, col=col, lh=lh, bullet=bullet, ind=ind, algn=p.alignment, after=after), lh * len(lines) + after))
        total += lh * len(lines) + after
    anchor = tf._txBody.find("{http://schemas.openxmlformats.org/drawingml/2006/main}bodyPr").get("anchor", "t")
    inner_h = h - (mt + mb) * PPI
    if anchor == "ctr":
        cy += (inner_h - total) / 2
    elif anchor == "b":
        cy += inner_h - total
    for info, hh in paras:
        if info is None:
            cy += hh; continue
        for i, ln in enumerate(info["lines"]):
            tx = x + ml * PPI + info["ind"]
            if info["algn"] is not None and "CENTER" in str(info["algn"]):
                tx = x + ml * PPI + (maxw - info["f"].getlength(ln)) / 2
            elif info["algn"] is not None and "RIGHT" in str(info["algn"]):
                tx = x + ml * PPI + maxw - info["f"].getlength(ln)
            d.text((tx, cy), ln, font=info["f"], fill=info["col"])
            if info["bullet"] and i == 0:
                d.ellipse((x + ml * PPI + 4, cy + info["lh"] * 0.4, x + ml * PPI + 10, cy + info["lh"] * 0.4 + 6), fill=info["col"])
            cy += info["lh"]
        cy += info["after"]
    return total, inner_h


def render(path, outdir):
    prs = Presentation(path)
    os.makedirs(outdir, exist_ok=True)
    W, H = int(Emu(prs.slide_width).inches * PPI), int(Emu(prs.slide_height).inches * PPI)
    for i, slide in enumerate(prs.slides, 1):
        layout = slide.slide_layout
        dark = layout.name in ("DARK", "COVER")
        img = Image.new("RGB", (W, H), "#1B242C" if dark else "#FFFFFF")
        d = ImageDraw.Draw(img)
        items = [("layout", s) for s in layout.shapes] + [("slide", s) for s in slide.shapes]
        for src, sh in items:
            if sh.left is None and not sh.is_placeholder:
                continue
            if src == "layout" and sh.is_placeholder:
                continue
            # placeholder geometry inherited from layout
            if sh.is_placeholder and sh.left is None:
                try:
                    lp = [s for s in layout.shapes if s.is_placeholder and s.placeholder_format.type == sh.placeholder_format.type][0]
                    x, y, w, h = lp.left, lp.top, lp.width, lp.height
                except Exception:
                    continue
            else:
                x, y, w, h = sh.left, sh.top, sh.width, sh.height
            px, py, pw, ph = [int(Emu(v).inches * PPI) for v in (x, y, w, h)]
            if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                im = Image.open(io.BytesIO(sh.image.blob)).convert("RGBA").resize((pw, ph))
                img.paste(im, (px, py), im); d = ImageDraw.Draw(img); continue
            if getattr(sh, "has_chart", False) and sh.has_chart:
                d.rectangle((px, py, px + pw, py + ph), outline="#8A8F94", fill="#FAFAFA")
                d.text((px + 8, py + 8), "[native chart: " + (sh.chart.chart_title.text_frame.text if sh.chart.has_title else "") + "]", font=fnt("Calibri", 0, 12), fill="#555")
                try:
                    cats = list(sh.chart.plots[0].categories)
                    d.text((px + 8, py + 30), "cats: %s; series: %s" % (cats, [s.name for s in sh.chart.plots[0].series]), font=fnt("Calibri", 0, 10), fill="#555")
                except Exception:
                    pass
                continue
            if getattr(sh, "has_table", False) and sh.has_table:
                tbl = sh.table
                cy = py
                for r in tbl.rows:
                    cx = px
                    rh = int(Emu(r.height).inches * PPI)
                    for ci, c in enumerate(r.cells):
                        cw = int(Emu(tbl.columns[ci].width).inches * PPI)
                        fc = None
                        try:
                            fc = "#" + str(c.fill.fore_color.rgb) if c.fill.type == 1 else None
                        except Exception:
                            pass
                        d.rectangle((cx, cy, cx + cw, cy + rh), fill=fc or "#FFFFFF", outline="#D9DEE3")
                        runs = [x_ for p in c.text_frame.paragraphs for x_ in p.runs]
                        pt = max((x_.font.size.pt if x_.font.size else 14) for x_ in runs) if runs else 14
                        bold = any(x_.font.bold for x_ in runs)
                        f = fnt("Calibri", bold, pt)
                        words = c.text_frame.text.split(" ")
                        lines, cur = [], ""
                        for wd in words:
                            t = (cur + " " + wd).strip()
                            if f.getlength(t) <= cw - 14:
                                cur = t
                            else:
                                lines.append(cur); cur = wd
                        lines.append(cur)
                        ty = cy + max(3, (rh - len(lines) * pt * 1.2 * PPI / 72) / 2)
                        for ln in lines:
                            d.text((cx + 7, ty), ln, font=f, fill="#1B242C"); ty += pt * 1.2 * PPI / 72
                        if len(lines) * pt * 1.2 * PPI / 72 > rh:
                            rh = int(len(lines) * pt * 1.2 * PPI / 72 + 8)
                        cx += cw
                    cy += rh
                d.text((px, cy + 2), "table bottom %.2f in" % (cy / PPI), font=fnt("Calibri", 0, 9), fill="#C0392B")
                continue
            # autoshape fill
            geom = sh._element.spPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}prstGeom")
            prst = geom.get("prst") if geom is not None else "rect"
            fillc = None
            try:
                fillc = color_of(sh.fill)
            except Exception:
                pass
            if fillc and ph > 0:
                if prst == "roundRect":
                    d.rounded_rectangle((px, py, px + pw, py + ph), radius=9, fill=fillc)
                elif prst == "ellipse":
                    d.ellipse((px, py, px + pw, py + ph), fill=fillc)
                elif prst == "rightArrow":
                    d.polygon([(px, py + ph * .3), (px + pw * .6, py + ph * .3), (px + pw * .6, py), (px + pw, py + ph / 2), (px + pw * .6, py + ph), (px + pw * .6, py + ph * .7), (px, py + ph * .7)], fill=fillc)
                else:
                    d.rectangle((px, py, px + pw, py + ph), fill=fillc)
            if sh.has_text_frame and sh.text_frame.text.strip():
                is_title = sh.is_placeholder
                tot, inner = draw_text(d, sh.text_frame, px, py, pw, ph, dark if not fillc else (fillc.upper() in ("#1B242C", "#2E3A45")), is_title)
                if tot > inner + 3:
                    d.rectangle((px, py, px + pw, py + ph), outline="#FF0000")
        img.save(os.path.join(outdir, "s%02d.png" % i))
    print("rendered", len(prs.slides), "slides to", outdir)


render(sys.argv[1], sys.argv[2])
