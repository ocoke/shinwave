#!/usr/bin/env python3
"""
compare_compression.py
Record 3-s webcam clips, encode them with multiple presets, then plot
both *file size* and *encode speed* (× realtime) for quick comparison.
"""

import cv2, ffmpeg, matplotlib.pyplot as plt
import threading, time, os, sys
from pathlib import Path
from glob import glob

# ─── project paths ───────────────────────────────────────────────────
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)
from src.threads.capture import CameraCaptureThread

# ─── constants ───────────────────────────────────────────────────────
CACHE_DIR     = Path(".shinwave_cache"); CACHE_DIR.mkdir(exist_ok=True)
CAPTURE_FPS   = 30
OUTPUT_FPS    = 15
SAMPLE_SECS   = 3
PRESET        = "ultrafast"          # for software x26*
PLOT_PATH     = CACHE_DIR / "compression_results.png"

# ─── codec profiles ──────────────────────────────────────────────────
BITRATE = 80_000
SETTINGS = [
    # —— software / reference ——————————————————————————————
    dict(name="h264_color", codec="libx264", grayscale=False, crf=35, extra={}),
    dict(name="h264_bw",    codec="libx264", grayscale=True,  crf=35, extra={}),

    # —— hardware variants ————————————————————————————————
    dict(name="h265_hw_bw_80k", codec="hevc_videotoolbox",
         grayscale=True, crf=None, extra={
            "b:v": str(BITRATE), "maxrate": str(BITRATE),
            "bufsize": str(BITRATE), "realtime": "1", "allow_sw": "0"}),
]

# ─── helper : build an ffmpeg Process —───────────────────────────────
def build_proc(w, h, cfg):
    stream = (
        ffmpeg.input("pipe:", format="rawvideo", pix_fmt="bgr24",
                     s=f"{w}x{h}", framerate=CAPTURE_FPS)
              .filter("fps", fps=OUTPUT_FPS, round="down")
              .filter("setpts", f"N/({OUTPUT_FPS}*TB)")
              .filter("scale", w // 4, h // 4)
    )

    if cfg["codec"] == "hevc_videotoolbox":
        stream = stream.filter("format", "nv12").filter("lutyuv", u="128", v="128")
        pix = "nv12"; ext = "mkv"
    else:
        if cfg["grayscale"]:
            stream = stream.filter("format", "gray")
        pix = "yuv420p"; ext = "mkv"

    out_tmpl = CACHE_DIR / f"{cfg['name']}_%03d.{ext}"
    gop = OUTPUT_FPS * SAMPLE_SECS

    opts = {"vcodec": cfg["codec"], "pix_fmt": pix, "vsync": "cfr", **cfg["extra"]}
    if cfg.get("crf") is not None: opts["crf"] = cfg["crf"]
    if cfg["codec"] != "hevc_videotoolbox": opts["g"] = gop

    proc = (
        stream.output(str(out_tmpl), format="segment",
                      segment_time=SAMPLE_SECS, segment_format="matroska",
                      reset_timestamps=1, **opts)
              .overwrite_output()
              .run_async(pipe_stdin=True)
    )
    return proc, out_tmpl

# ─── plotting helpers —──────────────────────────────────────────────
def plot_results(size_map, speed_map):
    names = list(size_map.keys())
    sizes = [size_map[n]/1024 for n in names]        # KiB
    speeds= [speed_map[n]      for n in names]       # × RT

    fig, ax = plt.subplots(1, 2, figsize=(11, 4))

    ax[0].barh(names, sizes);  ax[0].set_xlabel("KiB / 3-s segment")
    ax[1].barh(names, speeds); ax[1].set_xlabel("Encode speed (× realtime)")

    for a in ax: a.set_ylim(-0.5, len(names)-0.5)
    plt.tight_layout(); plt.savefig(PLOT_PATH); plt.close()

# ─── main —──────────────────────────────────────────────────────────
def main():
    cap = cv2.VideoCapture(0); cap.set(cv2.CAP_PROP_FPS, CAPTURE_FPS)
    cam = CameraCaptureThread(cap); cam.start()

    # grab geometry
    while (frame := cam.read()) is None: pass
    h, w = frame.shape[:2]

    # launch encoders
    pipes = {}
    for cfg in SETTINGS:
        proc, tmpl = build_proc(w, h, cfg)
        pipes[cfg["name"]] = {"proc": proc, "tmpl": tmpl, "t0": time.time()}

    # feed frames for SAMPLE_SECS
    deadline = time.time() + SAMPLE_SECS
    while time.time() < deadline:
        if (f := cam.read()) is None: continue
        for p in pipes.values(): p["proc"].stdin.write(f.tobytes())

    # close & measure
    size_map, speed_map = {}, {}
    for name, d in pipes.items():
        d["proc"].stdin.close()
        d["proc"].wait()
        encode_time = time.time() - d["t0"]
        speed_map[name] = SAMPLE_SECS / encode_time

        pattern = str(d["tmpl"]).replace("%03d", "*")
        total = sum(Path(p).stat().st_size for p in glob(pattern))
        size_map[name] = total

    cam.stop(); cap.release()
    plot_results(size_map, speed_map)
    print("Charts saved →", PLOT_PATH)

if __name__ == "__main__":
    main()
