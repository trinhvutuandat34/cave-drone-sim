"""Build report/final_report.html (one self-contained file) from FINAL_REPORT.md plus the run data.
Run: D:/report_venv/Scripts/python.exe report/build_html.py   (after build_data.py, make_figures.py)
"""
import base64, csv, html, json, os, re, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, "report")
from md_tools import parse_md, inline_tokens  # noqa: E402
import analyze  # noqa: E402

# ---------------- data for the demonstrations
D = analyze.D
runs, win = [], {}
for name in ("7d87055", "cfeb459b", "944818d4", "273e7238"):
    for r in D[name]:
        if not r["success"]:
            continue
        P = analyze.per_run(r)
        sub = slice(0, None, 2)               # one point per second
        nn = lambda a: [None if np.isnan(v) else round(float(v), 1) for v in a[sub]]
        pr = [[p["t"], p["drift"], p["dc"]] for p in r["prog"] if p["drift"] is not None]
        runs.append(dict(id=f"{name}_{r['kind']}_{r['seed']}", agent=name, kind=r["kind"], seed=r["seed"], lap=r["lap"],
                         rescued=r["rescued"], hit=r["worst_hit"], coll=r["collisions"], land=round(r["landing"], 2),
                         tr=np.round(P["tr"][sub], 1).tolist(), fl=nn(P["floor"]), ce=nn(P["ceil"]), pr=pr))
DR = json.load(open("report/data/analysis_drift.json"))
for name in DR:
    win[name] = [[round(w["speed"], 2), round(1000 * w["dd"] / w["dist"], 2), round(w["dc"], 2)] for w in DR[name]["windows"]
                 if w["dist"] > 5 and w["dc"] is not None]
ver = []
ev = {}
for r in csv.DictReader(open("team1_wip/history/evaluator_runs.csv", encoding="utf-8")):
    ev[r["team1_hash"]] = ev.get(r["team1_hash"], 0) + 1
for r in csv.DictReader(open("team1_wip/history/versions.csv", encoding="utf-8")):
    ver.append(dict(hash=r["team1_hash"], label=r["label"], verdict=r["verdict"],
                    runs=int(r["evaluator_runs"] or 0) + int(r["telemetry_runs"] or 0)))
data = dict(runs=runs, win=win, ver=ver)
data_js = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")

# ---------------- text
def esc_inline(s):
    out = []
    for kind, t, url in inline_tokens(s):
        t = html.escape(t)
        out.append(f"<code>{t}</code>" if kind == "code" else (f'<a href="{html.escape(url)}">{t}</a>' if kind == "link" else t))
    return "".join(out)


def b64(path):
    return "data:image/png;base64," + base64.b64encode(open(os.path.join("report", path), "rb").read()).decode()


def iframe(path, h, title):
    src = open(path, encoding="utf-8").read()
    return f'<iframe title="{title}" style="height:{h}px" srcdoc="{html.escape(src, quote=True)}"></iframe>'


VIDEO = "demo/team1_demo_seed3.mp4"   # relative to report/; the player goes under the paragraph that names it
PLAYER = ('<div class="demo" id="d-video"><h4>Demonstration: demo video</h4>'
          '<p class="hint">Seed 3 of the submitted agent in the viewer, replayed at 3×. The player loads '
          f'<code>{VIDEO}</code> from beside this page, so it plays when the page is opened from the repository\'s '
          '<code>report/</code> folder.</p>'
          f'<video controls preload="metadata" src="{VIDEO}" style="width:100%;background:#000;border-radius:6px"></video></div>')

blocks = parse_md(open("report/FINAL_REPORT.md", encoding="utf-8").read())
sections, cur = [], None          # [(h2 key, [html...])]
head = []
body = head
for i, b in enumerate(blocks):
    t = b["t"]
    if t == "h" and b["level"] == 2:
        m = re.match(r"^(\d+) ", b["text"])
        sid = "s" + m.group(1) if m else ("appx" if b["text"].startswith("Appendix A") else re.sub(r"\W+", "-", b["text"].lower()))
        cur = dict(id=sid, html=[f'<h2 id="{sid}">{html.escape(b["text"])}</h2>'])
        sections.append(cur); body = cur["html"]; continue
    if t == "h":
        body.append(f"<h{b['level']}>{html.escape(b['text'])}</h{b['level']}>")
    elif t == "p":
        body.append(f"<p>{esc_inline(b['text'])}</p>")
        if VIDEO in b["text"]:
            body.append(PLAYER)
    elif t in ("ul", "ol"):
        body.append(f"<{t}>" + "".join(f"<li>{esc_inline(x)}</li>" for x in b["items"]) + f"</{t}>")
    elif t == "table":
        r = b["rows"]
        body.append("<table><thead><tr>" + "".join(f"<th>{esc_inline(c)}</th>" for c in r[0]) + "</tr></thead><tbody>" +
                    "".join("<tr>" + "".join(f"<td>{esc_inline(c)}</td>" for c in row) + "</tr>" for row in r[1:]) + "</tbody></table>")
    elif t == "code":
        body.append(f"<pre>{html.escape(b['text'])}</pre>")
    elif t == "img":
        cap = ""
        if i + 1 < len(blocks) and blocks[i + 1]["t"] == "caption":
            cap = f"<figcaption>{esc_inline(blocks[i + 1]['text'])}</figcaption>"
        body.append(f'<figure><img alt="{html.escape(b["alt"])}" src="{b64(b["path"])}">{cap}</figure>')
    elif t == "caption":
        pass

# ---------------- demonstrations
ARCH = ('<div class="demo"><h4>Demonstration: architecture and flight modes</h4>'
        '<p class="hint">Both pages are live. Use the buttons inside them to switch theme, pause the motion or zoom.</p>'
        + iframe("report/figures/architecture_archify.html", 1350, "Agent architecture")
        + '<p class="hint" style="margin-top:12px">Flight-mode state machine (from <code>docs/diagrams/team1-state-machine.html</code>).</p>'
        + iframe("docs/diagrams/team1-state-machine.html", 820, "Flight modes") + "</div>")

LAPS = ('<div class="demo" id="d-laps"><h4>Demonstration: lap times per seed</h4>'
        '<p class="hint">Click a bar to fly that run in the replay below. The red line is the course limit, the green line our own target.</p>'
        '<div class="row"><button data-kind="std" class="on">standard hint</button><button data-kind="e20">20 m hint error</button>'
        '<span class="legend"><span><i style="background:#8a8a8a"></i>7d87055</span><span><i style="background:#1f77b4"></i>cfeb459b</span><span><i style="background:#e8710a"></i>944818d4</span><span><i style="background:#7b3fa0"></i>273e7238</span></span></div>'
        '<div id="lap-svg"></div><div id="lap-table"></div></div>')

REPLAY = ('<div class="demo" id="d-replay"><h4>Demonstration: flight replay</h4>'
          '<p class="hint">Any of the 92 validation runs. Left: top view with all runs of the agent faint in the background. Right: height along the route against the true flyable space, which the agent never sees. Error readouts need the progress log, which six cfeb459b runs lack.</p>'
          '<div class="row"><select id="r-agent"></select><select id="r-kind"></select><select id="r-seed"></select>'
          '<button id="r-play">Play</button><label>speed <select id="r-speed"><option value="2">2x</option><option value="8" selected>8x</option><option value="24">24x</option><option value="60">60x</option></select></label></div>'
          '<div class="row"><input type="range" id="r-scrub" min="0" max="300" step="0.5" value="0"></div>'
          '<p id="r-info" class="hint"></p><div id="r-kv" class="kv"></div>'
          '<div class="grid2"><canvas id="c-top" width="300" height="470"></canvas><canvas id="c-side" width="640" height="300" style="width:100%"></canvas></div></div>')

SPEED = ('<div class="demo" id="d-speed"><h4>Demonstration: speed against mapping error</h4>'
         '<p class="hint">Each dot is a 10 s window with at least 5 m of flight. Lines are medians over speed bins. Raw odometry error per metre rises with speed on average, but the scatter is large (correlation 0.13 or less). The error left after correction is lower in the fast windows.</p>'
         '<div class="row"><button data-m="growth" class="on">raw odometry error per metre</button><button data-m="corr">error after correction</button>'
         '<label><input type="checkbox" id="sp-7d87055" checked> 7d87055</label><label><input type="checkbox" id="sp-cfeb459b" checked> cfeb459b</label><label><input type="checkbox" id="sp-944818d4" checked> 944818d4</label><label><input type="checkbox" id="sp-273e7238" checked> 273e7238</label></div>'
         '<canvas id="c-speed" width="900" height="360" style="width:100%"></canvas></div>')

VER = ('<div class="demo" id="d-ver"><h4>Demonstration: the version ledger</h4>'
       '<p class="hint">Every version of <code>team1.py</code> we built, rejected ones included. Click a row to read the full verdict. The last column counts evaluator and telemetry runs.</p>'
       '<div class="row"><input type="text" id="v-q" placeholder="filter, for example ROOF or landing" size="34"><select id="v-f"><option value="all">all</option><option value="acc">accepted</option><option value="rej">rejected</option><option value="oth">other</option></select><span id="v-n" class="hint"></span></div>'
       '<table><thead><tr><th>hash</th><th>what it is</th><th>verdict</th><th>runs</th></tr></thead><tbody id="v-body"></tbody></table></div>')

INJECT = {"s3": ARCH, "s5": LAPS + REPLAY, "s6": SPEED, "s7": VER}
parts = ["<h1>" + html.escape(blocks[0]["text"]) + "</h1>"] if blocks[0]["t"] == "h" else []
parts += head[1:] if head and head[0].startswith("<h1") else head
for s in sections:
    parts += s["html"]
    if s["id"] in INJECT:
        parts.append(INJECT[s["id"]])
page = open("report/template.html", encoding="utf-8").read()
page = page.replace("/*BODY*/", "\n".join(parts)).replace("/*DATA*/", data_js)
open("report/final_report.html", "w", encoding="utf-8").write(page)
print("final_report.html", os.path.getsize("report/final_report.html") // 1024, "KB;", len(runs), "runs;", {k: len(v) for k, v in win.items()}, "windows")
