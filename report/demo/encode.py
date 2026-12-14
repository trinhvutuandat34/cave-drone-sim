"""Encode the captured JPEG frames to H.264 with headless Edge's WebCodecs and write the MP4 here.

python encode.py <frames dir> <out.mp4> [bits per second]

Edge decodes each frame and encodes it with an exact timestamp (1/FPS s apart), as fast as it can;
the encoded samples come back as one POST and mux() writes a plain (faststart) MP4 around them.
"""
import asyncio
import functools
import struct
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from cdp import connect, launch

FPS, W, H = 30, 1920, 1080
TIMESCALE = 90000


class Handler(SimpleHTTPRequestHandler):
    body = None

    def do_POST(self):
        Handler.body = self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.end_headers()

    def log_message(self, *a):
        pass


ENCODE = """
(async () => {
  const N = %(n)d, FPS = %(fps)d;
  const parts = []; let desc = null, err = null;
  const enc = new VideoEncoder({
    output: (chunk, meta) => {
      if (!desc && meta?.decoderConfig?.description) desc = new Uint8Array(meta.decoderConfig.description);
      const b = new Uint8Array(chunk.byteLength); chunk.copyTo(b);
      parts.push({key: chunk.type === 'key', ts: chunk.timestamp, data: b});
    },
    error: (e) => { err = String(e); },
  });
  enc.configure({codec: 'avc1.640028', width: %(w)d, height: %(h)d, bitrate: %(bps)d, framerate: FPS,
                 avc: {format: 'avc'}, latencyMode: 'quality'});
  const load = (i) => fetch(`/%(dir)s/f_${String(i).padStart(5, '0')}.jpg`).then((r) => r.blob()).then(createImageBitmap);
  const ahead = []; for (let i = 0; i < Math.min(16, N); i++) ahead.push(load(i));
  for (let i = 0; i < N && !err; i++) {
    const bmp = await ahead[i]; ahead[i] = null;
    if (i + 16 < N) ahead.push(load(i + 16));
    const f = new VideoFrame(bmp, {timestamp: Math.round(i * 1e6 / FPS), duration: Math.round(1e6 / FPS)});
    enc.encode(f, {keyFrame: i %% (2 * FPS) === 0});
    f.close(); bmp.close();
    while (enc.encodeQueueSize > 8) await new Promise((r) => setTimeout(r, 2));
  }
  if (!err) await enc.flush();
  enc.close();
  if (err) return {err};
  let total = 4 + desc.length; for (const p of parts) total += 13 + p.data.length;
  const buf = new Uint8Array(total), dv = new DataView(buf.buffer); let o = 0;
  dv.setUint32(o, desc.length); o += 4; buf.set(desc, o); o += desc.length;
  for (const p of parts) {
    buf[o] = p.key ? 1 : 0; dv.setFloat64(o + 1, p.ts); dv.setUint32(o + 9, p.data.length);
    buf.set(p.data, o + 13); o += 13 + p.data.length;
  }
  await fetch('/upload', {method: 'POST', body: buf});
  return {samples: parts.length, keys: parts.filter((p) => p.key).length, bytes: total};
})()
"""


def box(kind, *payload):
    data = b"".join(payload)
    return struct.pack(">I4s", 8 + len(data), kind) + data


def full(kind, version, flags, *payload):
    return box(kind, struct.pack(">I", (version << 24) | flags), *payload)


MATRIX = struct.pack(">9I", 0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)


def mux(path, desc, samples, w, h, fps):
    """samples: (key, timestamp in us, data) in decode order; one track, one chunk, moov before mdat."""
    n, delta = len(samples), TIMESCALE // fps
    pts = [round(ts * TIMESCALE / 1e6) for _, ts, _ in samples]
    if pts != [i * delta for i in range(n)]:
        raise ValueError("samples are not one per frame in presentation order (B-frames?): needs ctts")
    dur = n * delta
    keys = [i + 1 for i, (k, _, _) in enumerate(samples) if k]

    def moov(offset):
        stbl = box(b"stbl",
                   full(b"stsd", 0, 0, struct.pack(">I", 1),
                        box(b"avc1", b"\0" * 6, struct.pack(">H", 1), b"\0" * 16, struct.pack(">HH", w, h),
                            struct.pack(">II", 0x480000, 0x480000), b"\0" * 4, struct.pack(">H", 1), b"\0" * 32,
                            struct.pack(">Hh", 0x18, -1), box(b"avcC", desc))),
                   full(b"stts", 0, 0, struct.pack(">III", 1, n, delta)),
                   full(b"stss", 0, 0, struct.pack(">I", len(keys)), b"".join(struct.pack(">I", k) for k in keys)),
                   full(b"stsc", 0, 0, struct.pack(">IIII", 1, 1, n, 1)),
                   full(b"stsz", 0, 0, struct.pack(">II", 0, n), b"".join(struct.pack(">I", len(d)) for _, _, d in samples)),
                   full(b"stco", 0, 0, struct.pack(">II", 1, offset)))
        minf = box(b"minf", full(b"vmhd", 0, 1, b"\0" * 8),
                   box(b"dinf", full(b"dref", 0, 0, struct.pack(">I", 1), full(b"url ", 0, 1))), stbl)
        mdia = box(b"mdia", full(b"mdhd", 0, 0, struct.pack(">IIIIHH", 0, 0, TIMESCALE, dur, 0x55C4, 0)),
                   full(b"hdlr", 0, 0, struct.pack(">I4s", 0, b"vide"), b"\0" * 12, b"VideoHandler\0"), minf)
        ms = dur * 1000 // TIMESCALE
        tkhd = full(b"tkhd", 0, 3, struct.pack(">IIIII", 0, 0, 1, 0, ms), b"\0" * 8, struct.pack(">hhhh", 0, 0, 0, 0),
                    MATRIX, struct.pack(">II", w << 16, h << 16))
        mvhd = full(b"mvhd", 0, 0, struct.pack(">IIIIIH", 0, 0, 1000, ms, 0x10000, 0x100), b"\0" * 10, MATRIX,
                    b"\0" * 24, struct.pack(">I", 2))
        return box(b"moov", mvhd, box(b"trak", tkhd, mdia))

    ftyp = box(b"ftyp", b"isom", struct.pack(">I", 0x200), b"isomiso2avc1mp41")
    size = sum(len(d) for _, _, d in samples)
    head = len(ftyp) + len(moov(0)) + 8
    with open(path, "wb") as f:
        f.write(ftyp + moov(head) + struct.pack(">I4s", 8 + size, b"mdat"))
        for _, _, d in samples:
            f.write(d)


def unpack(body):
    (dl,) = struct.unpack_from(">I", body, 0)
    desc, o, out = body[4:4 + dl], 4 + dl, []
    while o < len(body):
        key, ts, ln = struct.unpack_from(">BdI", body, o)
        out.append((bool(key), ts, body[o + 13:o + 13 + ln]))
        o += 13 + ln
    return desc, out


async def main():
    frames, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    bps = int(sys.argv[3]) if len(sys.argv) > 3 else 2_000_000
    n = len(list(frames.glob("f_*.jpg")))
    httpd = ThreadingHTTPServer(("127.0.0.1", 8001), functools.partial(Handler, directory=str(frames.parent)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    (frames.parent / "blank.html").write_text("<!doctype html><body></body>", encoding="utf-8")
    proc, ws_url = launch(str(frames.parent / "edge_profile_encode"), port=9224, size=(W, H))
    try:
        p = await connect(ws_url)
        await p.send("Page.navigate", url="http://localhost:8001/blank.html")
        await asyncio.sleep(2)
        print(f"encoding {n} frames ({n / FPS:.1f} s) at {bps / 1e6:.1f} Mbit/s", flush=True)
        r = await p.eval(ENCODE % dict(n=n, fps=FPS, w=W, h=H, bps=bps, dir=frames.name), wait=True)
        print(r, flush=True)
    finally:
        proc.kill()
        httpd.shutdown()
    desc, samples = unpack(Handler.body)
    mux(out, desc, samples, W, H, FPS)
    print(f"wrote {out} ({out.stat().st_size / 2**20:.1f} MiB, {len(samples)} frames)")


if __name__ == "__main__":
    asyncio.run(main())
