import threading, cv2, os, time, pathlib

class PlaybackThread(threading.Thread):
    def __init__(self, video_dir, fallback="assets/loading.mp4"):
        super().__init__(daemon=True)
        self.video_dir   = pathlib.Path(video_dir)
        self.fallback    = fallback
        self.latest_frame = None
        self.lock        = threading.Lock()
        self.running     = True
        self.seen        = set()      # played or rejected mkvs
        self.ever_played = False      # True once a real frame has shown

    # ────────────────────────────────────────────────────────────────
    def _mkvs_to_play(self):
        files = sorted(self.video_dir.glob("*.mkv"))
        return [str(f) for f in files if str(f) not in self.seen]

    # ────────────────────────────────────────────────────────────────
    def _show_clip(self, path: str, fps_fallback=3):
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            cap.release(); return False

        ok, frame = cap.read()
        if not ok:
            cap.release(); return False

        fps   = cap.get(cv2.CAP_PROP_FPS) or fps_fallback
        interval = 1.0 / fps
        start = time.perf_counter()
        idx   = 0

        while ok and self.running:
            # keep at 270 p
            if frame.shape[0] != 270:
                frame = cv2.resize(frame, (480, 270))

            with self.lock:
                self.latest_frame = frame.copy()

            self.ever_played = True     # we now have a real frame
            idx += 1
            next_time = start + idx * interval
            rest = next_time - time.perf_counter()
            if rest > 0:
                time.sleep(rest)

            ok, frame = cap.read()

        cap.release()
        return True

    # ────────────────────────────────────────────────────────────────
    def run(self):
        poll = 0.1   # seconds between directory scans
        while self.running:
            playlist = self._mkvs_to_play()

            # only at the very beginning, when we have no real frame yet
            if not playlist and not self.ever_played:
                playlist = [self.fallback]

            for path in playlist:
                # print in red
                # print(f"\033[31mPlaying {path} ... The latest is {playlist[-1]}\033[0m")
                if not self.running: break
                if path != self.fallback:
                    self.seen.add(path)     # avoid replay loops
                played = self._show_clip(path)
                # if path != self.fallback and not played:
                #     try: os.remove(path)    # delete corrupt MKV
                #     except OSError: pass

            # Nothing new? keep last frame visible; just wait
            time.sleep(poll)

    # ────────────────────────────────────────────────────────────────
    def read(self):
        with self.lock:
            return None if self.latest_frame is None else self.latest_frame.copy()

    def stop(self):
        self.running = False
