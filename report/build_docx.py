"""Build report/FINAL_REPORT.docx from FINAL_REPORT.md.
Run: D:/report_venv/Scripts/python.exe report/build_docx.py
"""
import os, sys
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, "report")
from md_tools import parse_md, inline_tokens  # noqa: E402

blocks = parse_md(open("report/FINAL_REPORT.md", encoding="utf-8").read())
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.0)
sec.top_margin = sec.bottom_margin = Cm(2.0)

st = doc.styles["Normal"]
st.font.name = "Calibri"; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Malgun Gothic")
st.paragraph_format.space_after = Pt(6); st.paragraph_format.line_spacing = 1.12
for name, size in (("Heading 1", 16), ("Heading 2", 13), ("Heading 3", 11)):
    h = doc.styles[name]
    h.font.name = "Calibri"; h.font.size = Pt(size); h.font.bold = True; h.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
    h.paragraph_format.space_before = Pt(14 if name != "Heading 3" else 10); h.paragraph_format.space_after = Pt(5)
    h.paragraph_format.keep_with_next = True


def add_runs(par, text, italic=False, size=None):
    for kind, t, url in inline_tokens(text):
        r = par.add_run(t)
        r.italic = italic
        if size:
            r.font.size = Pt(size)
        if kind == "code":
            r.font.name = "Consolas"; r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
            r.font.size = Pt((size or 10.5) - 1)
        elif kind == "link":
            r.font.color.rgb = RGBColor(0x1F, 0x5F, 0xA8)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), hexcolor)
    tcPr.append(sh)


def table(rows):
    ncol = max(len(r) for r in rows)
    t = doc.add_table(rows=len(rows), cols=ncol)
    t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    small = 8.5 if ncol >= 5 else 9.5
    for ri, row in enumerate(rows):
        for ci in range(ncol):
            c = t.cell(ri, ci)
            c.text = ""
            p = c.paragraphs[0]; p.paragraph_format.space_after = Pt(1); p.paragraph_format.line_spacing = 1.0
            add_runs(p, row[ci] if ci < len(row) else "", size=small)
            if ri == 0:
                for r in p.runs:
                    r.bold = True
                shade(c, "DCE6F2")
            elif ri % 2 == 0:
                shade(c, "F5F8FB")
    # repeat header row
    trPr = t.rows[0]._tr.get_or_add_trPr(); th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); trPr.append(th)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def footer_page_numbers():
    p = sec.footer.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("Team 1 cave rescue drone, final report   |   page ")
    r.font.size = Pt(8.5); r.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
    run = p.add_run(); run.font.size = Pt(8.5)
    for typ, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        if typ:
            e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), typ)
        else:
            e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = txt
        run._r.append(e)


footer_page_numbers()
first_h1 = True
for b in blocks:
    t = b["t"]
    if t == "h":
        if b["level"] == 1:
            p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(60); p.paragraph_format.space_after = Pt(10)
            r = p.add_run(b["text"]); r.bold = True; r.font.size = Pt(26); r.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
        else:
            doc.add_heading(b["text"], level=b["level"] - 1)
    elif t == "p":
        p = doc.add_paragraph(); add_runs(p, b["text"])
    elif t == "ul" or t == "ol":
        for it in b["items"]:
            p = doc.add_paragraph(style="List Bullet" if t == "ul" else "List Number")
            p.paragraph_format.space_after = Pt(3); add_runs(p, it)
    elif t == "table":
        table(b["rows"])
    elif t == "img":
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(os.path.join("report", b["path"]), width=Cm(16.5))
    elif t == "caption":
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_runs(p, b["text"], italic=True, size=9)
        for r in p.runs:
            r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
    elif t == "code":
        p = doc.add_paragraph(); p.paragraph_format.left_indent = Cm(0.4); p.paragraph_format.space_after = Pt(6)
        pPr = p._p.get_or_add_pPr(); sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:fill"), "F2F2F2"); pPr.append(sh)
        r = p.add_run(b["text"]); r.font.name = "Consolas"; r.font.size = Pt(8.5)
    # architecture picture right after the paragraph that links the interactive page
    if t == "p" and b["text"].startswith("The architecture diagram is an interactive page"):
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture("report/figures/f0_architecture.png", width=Cm(14.5))
        c = doc.add_paragraph(); c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = c.add_run("Figure 0. Agent architecture (captured from the interactive page)."); r.italic = True; r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

doc.core_properties.title = "Team 1 cave rescue drone: final report"
doc.core_properties.author = "Team 1"
doc.save("report/FINAL_REPORT.docx")
print("saved", os.path.getsize("report/FINAL_REPORT.docx") // 1024, "KB")
