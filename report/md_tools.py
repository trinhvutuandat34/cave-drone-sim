"""Tiny Markdown reader shared by the HTML and Word builders (only what FINAL_REPORT.md uses)."""
import re


def parse_md(text):
    lines = text.splitlines()
    out, i = [], 0
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
            continue
        if ln.startswith("```"):
            j = i + 1
            while not lines[j].startswith("```"):
                j += 1
            out.append(dict(t="code", text="\n".join(lines[i + 1:j])))
            i = j + 1
            continue
        m = re.match(r"^(#{1,3}) (.*)", ln)
        if m:
            out.append(dict(t="h", level=len(m.group(1)), text=m.group(2).strip()))
            i += 1
            continue
        if ln.startswith("|"):
            j = i
            rows = []
            while j < len(lines) and lines[j].startswith("|"):
                cells = [c.strip() for c in lines[j].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
                    rows.append(cells)
                j += 1
            out.append(dict(t="table", rows=rows))
            i = j
            continue
        m = re.match(r"^!\[(.*)\]\((.*)\)$", ln.strip())
        if m:
            out.append(dict(t="img", alt=m.group(1), path=m.group(2)))
            i += 1
            continue
        if re.match(r"^- ", ln) or re.match(r"^\d+\. ", ln):
            ordered = bool(re.match(r"^\d+\. ", ln))
            items = []
            while i < len(lines) and (re.match(r"^- ", lines[i]) or re.match(r"^\d+\. ", lines[i])):
                items.append(re.sub(r"^(- |\d+\. )", "", lines[i]))
                i += 1
            out.append(dict(t="ol" if ordered else "ul", items=items))
            continue
        j = i
        buf = []
        while j < len(lines) and lines[j].strip() and not lines[j].startswith(("```", "|", "#")) \
                and not re.match(r"^(- |\d+\. |!\[)", lines[j]):
            buf.append(lines[j].strip())
            j += 1
        para = " ".join(buf)
        if para.startswith("*") and para.endswith("*") and not para.startswith("**"):
            out.append(dict(t="caption", text=para.strip("*")))
        else:
            out.append(dict(t="p", text=para))
        i = j
    return out


INLINE = re.compile(r"(`[^`]+`|\[[^\]]+\]\([^)]+\))")


def inline_tokens(s):
    """Split into ('text'|'code'|'link', text, url) tokens."""
    toks = []
    for part in INLINE.split(s):
        if not part:
            continue
        if part.startswith("`"):
            toks.append(("code", part[1:-1], None))
        elif part.startswith("["):
            m = re.match(r"\[([^\]]+)\]\(([^)]+)\)", part)
            toks.append(("link", m.group(1), m.group(2)))
        else:
            toks.append(("text", part, None))
    return toks
