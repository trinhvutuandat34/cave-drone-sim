"""Open the viewer in headless Edge on the server's recorded run and save one JPEG per frame.

python capture.py <frames dir> <record json> [--test k1,k2,...]

The page's clock and animation frames are driven from here (virtual time), so every frame shows
exactly one replay state and the camera easing runs at the video's frame rate, however long a
screenshot takes. FPS frames per second of video, STEP replay states (0.1 s of sim time each)
per frame: 30 and 1 give a 3x replay.
"""
import asyncio
import base64
import json
import sys
from pathlib import Path

from cdp import connect, launch

W, H, FPS, STEP = 1920, 1080, 30, 1
HOLD_START, HOLD_END = 1.5, 4.0          # seconds of still frames before the flight and on the result
PAN1, ZOOM_TICKS, PAN2 = (200, 0), 3, (0, 50)   # map camera framing, screen px and wheel ticks
CAPTION = "Team 1 · agents/team1.py (SLAM) · rescue_easy · seed 3 · exact survivor hint · replay at 3×"
URL = "http://localhost:8000/viewer/?ws=8765"
HOOK = r"""
(() => {
  let vnow = 0; const cbs = [];
  performance.now = () => vnow;
  window.requestAnimationFrame = (cb) => { cbs.push(cb); return cbs.length; };
  window.cancelAnimationFrame = () => {};
  window.__frame = (ms) => { vnow += ms; const run = cbs.splice(0); for (const cb of run) cb(vnow); return run.length; };
})();
"""


async def main():
    out, record = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    test = [int(k) for k in sys.argv[sys.argv.index("--test") + 1].split(",")] if "--test" in sys.argv else None
    out.mkdir(parents=True, exist_ok=True)
    proc, ws_url = launch(str(out.parent / "edge_profile_capture"), port=9223, size=(W, H))
    try:
        p = await connect(ws_url)
        await p.send("Page.enable")
        await p.send("Page.addScriptToEvaluateOnNewDocument", source=HOOK)
        await p.send("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=1, mobile=False)
        await p.send("Page.navigate", url=URL)
        n = 0
        for _ in range(240):                         # history arrives in one message; models load in parallel
            await asyncio.sleep(0.5)
            await p.eval(f"window.__frame && window.__frame({1000 / FPS})")
            n = await p.eval("Number(document.getElementById('rpBar')?.max || 0)")
            if n > 100 and await p.eval("document.readyState") == "complete":
                break
        for _ in range(20):                          # let GLB models finish loading
            await asyncio.sleep(0.5)
            await p.eval(f"window.__frame({1000 / FPS})")
        print("replay states:", n + 1, flush=True)

        async def mouse(kind, x, y, **kw):
            await p.send("Input.dispatchMouseEvent", type=kind, x=x, y=y, **kw)
            await p.eval(f"window.__frame({1000 / FPS})")

        async def drag(x, y, dx, dy):                # right-drag pans the map's orbit camera
            await mouse("mouseMoved", x, y)
            await mouse("mousePressed", x, y, button="right", buttons=2, clickCount=1)
            for s in range(1, 11):
                await mouse("mouseMoved", x + dx * s / 10, y + dy * s / 10, button="right", buttons=2)
            await mouse("mouseReleased", x + dx, y + dy, button="right", buttons=0, clickCount=1)

        # Frame the cave: centre it, zoom in, then lower it under the inset view.
        await drag(737, 575, PAN1[0], PAN1[1])
        for _ in range(ZOOM_TICKS):
            await mouse("mouseWheel", 960, 540, deltaX=0, deltaY=-100)
        await drag(960, 540, PAN2[0], PAN2[1])
        for _ in range(30):
            await p.eval(f"window.__frame({1000 / FPS})")
        await p.eval(f"""(() => {{ const d = document.createElement('div'); d.textContent = {json.dumps(CAPTION)};
            Object.assign(d.style, {{position: 'fixed', top: '12px', left: '837px', transform: 'translateX(-50%)',
              padding: '6px 14px', background: 'rgba(13,17,23,0.88)', color: '#e6edf3', zIndex: 50,
              font: '600 18px system-ui, sans-serif', border: '1px solid #30363d', borderRadius: '6px'}});
            document.body.appendChild(d); }})()""")

        async def frame(k, name):
            await p.eval(f"(() => {{ const b = document.getElementById('rpBar'); b.value = {k}; "
                         f"b.dispatchEvent(new Event('input')); return window.__frame({1000 / FPS}); }})()")
            shot = await p.send("Page.captureScreenshot", format="jpeg", quality=88)
            (out / name).write_bytes(base64.b64decode(shot["data"]))

        if test:
            for k in test:
                for _ in range(45):                 # 1.5 s of frames so the eased cameras settle
                    await frame(k, f"test_{k}.jpg")
            return
        ks = [0] * round(HOLD_START * FPS) + list(range(0, n + 1, STEP))
        if ks[-1] != n:
            ks.append(n)
        i = 0
        for i, k in enumerate(ks):
            await frame(k, f"f_{i:05d}.jpg")
            if i % 300 == 0:
                print(f"frame {i} / {len(ks) + round(HOLD_END * FPS)}", flush=True)
        # The result panel, as onDone shows it to a viewer that watched live.
        await p.eval(f"""(() => {{ document.getElementById('final').style.display = 'block';
            document.getElementById('finalText').textContent = {json.dumps(json.dumps(record['score'], indent=1, ensure_ascii=False))}; }})()""")
        for j in range(round(HOLD_END * FPS)):
            await frame(n, f"f_{i + 1 + j:05d}.jpg")
        print("frames:", i + 1 + round(HOLD_END * FPS), flush=True)
    finally:
        proc.kill()


asyncio.run(main())
