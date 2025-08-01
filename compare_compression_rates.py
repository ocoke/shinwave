#!/usr/bin/env python3
"""
compare_compression.py
Capture ~15 s of webcam video and encode it simultaneously with several
“fast” compression presets.  After recording, plot the resulting file sizes.
"""

import cv2
import ffmpeg
import matplotlib.pyplot as plt
import threading
import time
import os, sys
from pathlib import Path

# ----------------------------------------------------------------------
# Local project imports
# ----------------------------------------------------------------------
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../"))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.threads.capture import CameraCaptureThread

# ----------------------------------------------------------------------
# Constants
# ----------------------------------------------------------------------
CACHE_DIR = Path(".shinwave_cache")
CACHE_DIR.mkdir(exist_ok=True)

CAPTURE_FPS   = 30        # native webcam FPS
OUTPUT_FPS    = 15         # FPS after decimation
SAMPLE_SECS   = 3        # length of sample
PRESET        = "ultrafast"

PLOT_PATH     = CACHE_DIR / "compression_results.png"
BITRATE = 110_000

SETTINGS = [
    dict(name="h264_color",       codec="libx264", grayscale=False, crf=35, extra={}),
    dict(name="h265_color",       codec="libx265", grayscale=False, crf=35,
         extra={"x265-params": "keyint=30:repeat-headers=1"}),
    dict(name="h264_bw",          codec="libx264", grayscale=True,  crf=35, extra={}),
    # SETTINGS entry
    dict(
        name="h265_bw_50crf",
        codec="libx265",
        grayscale=True,
        crf=50,
        extra={          # real 4:0:0 coding
            "x265-params": "keyint=30:repeat-headers=1:monochrome=1"
        },
    ),
    dict(
        name="h265_bw_35crf",
        codec="libx265",
        grayscale=True,
        crf=35,
        extra={          # real 4:0:0 coding
            "x265-params": "keyint=30:repeat-headers=1:monochrome=1"
        },
    ),
    dict(
        name="h265_bw_40crf",
        codec="libx265",
        grayscale=True,
        crf=40,
        extra={          # real 4:0:0 coding
            "x265-params": "keyint=30:repeat-headers=1:monochrome=1"
        },
    ),
    

    dict(name="h264_color_update",       codec="libx264", grayscale=False, crf=35, extra = {
        "x264-params": "repeat-headers=1:bframes=1:vbv-maxrate=800:vbv-bufsize=800",
    }),
    dict(name="h265_color_update",       codec="libx265", grayscale=False, crf=35,
            extra = {
        "x265-params": "repeat-headers=1:bframes=2:vbv-maxrate=800:vbv-bufsize=800",
    }),

    dict(                                   # Apple-Silicon HW HEVC, “gray”
        name      = "h265_hw_bw_110k",
        codec     = "hevc_videotoolbox",
        grayscale = True,
        crf       = None,                   # VT ignores CRF
        extra     = {
            "b:v"      : f"{BITRATE}",
            "maxrate"  : f"{BITRATE}",
            "bufsize"  : f"{BITRATE}",
            "realtime" : "1",
            "allow_sw" : "0",
        },
    ),

    dict(                                   # Apple-Silicon HW HEVC, “gray”
        name      = "h265_hw_bw_100k",
        codec     = "hevc_videotoolbox",
        grayscale = True,
        crf       = None,                   # VT ignores CRF
        extra     = {
            "b:v"      : f"{100_000}",
            "maxrate"  : f"{100_000}",
            "bufsize"  : f"{100_000}",
            "realtime" : "1",
            "allow_sw" : "0",
        },
    ),

    dict(
        name="h265_bw_45crf",
        codec="libx265",
        grayscale=True,
        crf=45,
        extra={          # real 4:0:0 coding
            "x265-params": "keyint=30:repeat-headers=1:monochrome=1"
        },
    ),

    dict(                                   # Apple-Silicon HW HEVC, “gray”
        name      = "h265_hw_bw_80k",
        codec     = "hevc_videotoolbox",
        grayscale = True,
        crf       = None,                   # VT ignores CRF
        extra     = {
            "b:v"      : f"{80_000}",
            "maxrate"  : f"{80_000}",
            "bufsize"  : f"{80_000}",
            "realtime" : "1",
            "allow_sw" : "0",
        },
    ),
    
    dict(                                   # Apple-Silicon HW HEVC, “gray”
        name      = "h265_hw_bw_60k",
        codec     = "hevc_videotoolbox",
        grayscale = True,
        crf       = None,                   # VT ignores CRF
        extra     = {
            "b:v"      : f"{60_000}",
            "maxrate"  : f"{60_000}",
            "bufsize"  : f"{60_000}",
            "realtime" : "1",
            "allow_sw" : "0",
        },
    ),

    # dict(name="h265_bw",          codec="libx265", grayscale=True,  crf=50,
    #      extra={"x265-params": "keyint=30:repeat-headers=1"}),
    # dict(name="h264_zerolatency", codec="libx264", grayscale=False, crf=50,
    #      extra={"tune": "zerolatency", "x264-params": "repeat-headers=1"}),
]

# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
# ───────────────────────── modified build_ffmpeg_process ─────────────────────────
def build_ffmpeg_process(w: int, h: int, setting: dict):
    stream = (
        ffmpeg.input("pipe:", format="rawvideo", pix_fmt="bgr24",
                     s=f"{w}x{h}", framerate=CAPTURE_FPS)
              .filter("fps", fps=OUTPUT_FPS, round="down")
              .filter("setpts", f"N/({OUTPUT_FPS}*TB)")
    )

    # ── colour handling ───────────────────────────────────────────────
    if setting["codec"] == "hevc_videotoolbox":
        stream = stream.filter("format", "nv12")
        if setting["grayscale"]:
            stream = stream.filter("lutyuv", u="128", v="128")
        pix_fmt = "nv12"
    else:
        if setting["grayscale"]:
            stream = stream.filter("format", "gray")
        pix_fmt = "yuv420p"        # keep 4:2:0 for compatibility

    stream = stream.filter("scale", w // 4, h // 4)

    # ── numbered output template for *every* profile ──────────────────
    # ext   = "mp4" if setting["codec"] == "hevc_videotoolbox" else "mkv"
    ext = "mkv"
    out   = CACHE_DIR / f"{setting['name']}_%03d.{ext}"     # ← has %03d!

    # ── shared encoder options ────────────────────────────────────────
    gop = OUTPUT_FPS * SAMPLE_SECS
    out_opts = {
        "vcodec" : setting["codec"],
        "pix_fmt": pix_fmt,
        "vsync"  : "cfr",
        **setting["extra"],
    }
    if setting.get("crf") is not None:
        out_opts["crf"] = setting["crf"]
    if setting["codec"] != "hevc_videotoolbox":
        out_opts.update({"g": gop})            # software encoders: 1 key/seg

    proc = (
        stream
        .output(
            str(out),
            format="segment",
            segment_time=SAMPLE_SECS,
            segment_format=("mp4" if ext == "mp4" else "matroska"),
            reset_timestamps=1,
            **out_opts,
        )
        .overwrite_output()
        .run_async(pipe_stdin=True)
    )
    return proc, {"template": out}   # store the template





def plot_sizes(size_map):
    names  = list(size_map.keys())
    sizes  = [v / 1_048_576 for v in size_map.values()]  # MB

    plt.figure(figsize=(9, 5))
    bars = plt.bar(names, sizes)
    plt.title(f"File size after {SAMPLE_SECS}s @ {OUTPUT_FPS} FPS")
    plt.ylabel("Size (MB)")
    plt.xticks(rotation=20, ha="right")
    for bar, s in zip(bars, sizes):
        plt.text(bar.get_x() + bar.get_width()/2, bar.get_height(), f"{s:.5f}",
                 ha="center", va="bottom")
    plt.tight_layout()
    plt.savefig(PLOT_PATH)
    plt.close()

# ----------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------
def main():
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FPS, CAPTURE_FPS)
    cam_thread = CameraCaptureThread(cap)
    cam_thread.start()

    first = None
    while first is None:
        first = cam_thread.read()
    h, w = first.shape[:2]

    pipes = {}
    for s in SETTINGS:
        proc, path = build_ffmpeg_process(w, h, s)
        pipes[s["name"]] = dict(proc=proc, path=path)

    start = time.time()
    try:
        while time.time() - start < SAMPLE_SECS:
            frame = cam_thread.read()
            if frame is None:
                continue
            for p in pipes.values():
                p["proc"].stdin.write(frame.tobytes())
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        cam_thread.stop()
        cv2.destroyAllWindows()
        for p in pipes.values():
            p["proc"].stdin.close()
            p["proc"].wait()

    from glob import glob

    size_map = {}
    for name, d in pipes.items():
        # each profile wrote N numbered chunks – sum them
        # print(d)
        pattern = str(d["path"]["template"]).replace("%03d", "*")
        total = sum(Path(p).stat().st_size for p in glob(pattern))
        size_map[name] = total

    plot_sizes(size_map)
    print("Done. Files and plot saved in", CACHE_DIR)

if __name__ == "__main__":
    main()
