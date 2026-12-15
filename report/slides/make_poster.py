"""Poster frame of the demo video for the deck's video slide (PowerPoint shows it until Play).

python report/slides/make_poster.py [seconds] [out.png]      (cave-drone python: needs websockets)

Headless Edge plays report/demo/team1_demo_seed3.mp4 from a local HTTP server, seeks to the given
time and screenshots the frame. Default: 62 s into the video, out report/slides/demo_poster.png.
"""
import asyncio
import base64
import functools
import shutil
import sys
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "report" / "demo"))
from cdp import connect, launch  # noqa: E402

W, H = 1920, 1080
T = float(sys.argv[1]) if len(sys.argv) > 1 else 62.0
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "report" / "slides" / "demo_poster.png"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


async def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "report" / "demo")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    profile = tempfile.mkdtemp(prefix="edge_poster_")
    proc, ws_url = launch(profile, port=9224, size=(W, H))
    try:
        p = await connect(ws_url)
        await p.send("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=1, mobile=False)
        await p.send("Page.enable")
        await p.send("Page.navigate", url=f"http://127.0.0.1:{srv.server_port}/")   # same origin for fetch()
        for _ in range(100):
            await asyncio.sleep(0.1)
            if await p.eval("document.readyState") == "complete":
                break
        # The stdlib server ignores Range requests, so the video could not seek: play it from a Blob instead.
        dur, at = await p.eval(f"""(async () => {{
          const blob = await (await fetch('team1_demo_seed3.mp4')).blob();
          document.body.innerHTML = ''; document.body.style.margin = 0;
          const v = document.createElement('video');
          v.muted = true; v.style.cssText = 'display:block;width:{W}px;height:{H}px';
          document.body.appendChild(v);
          await new Promise((ok, no) => {{ v.onloadeddata = ok; v.onerror = () => no('video error'); v.src = URL.createObjectURL(blob); }});
          await new Promise((ok) => {{ v.onseeked = ok; v.currentTime = {T}; }});
          await new Promise((ok) => setTimeout(ok, 300));   // (requestVideoFrameCallback never fires paused, headless)
          return [v.duration, v.currentTime];
        }})()""", wait=True)
        assert abs(at - T) < 0.1, f"seek to {T} s landed at {at} s (video {dur} s)"
        shot = await p.send("Page.captureScreenshot", format="png", clip={"x": 0, "y": 0, "width": W, "height": H, "scale": 1})
        OUT.write_bytes(base64.b64decode(shot["data"]))
        print(f"{OUT}  frame at {T} s of {dur:.1f} s")
    finally:
        proc.kill()
        proc.wait()
        srv.shutdown()
        shutil.rmtree(profile, ignore_errors=True)   # ~40 MB of Edge profile per run


asyncio.run(main())
