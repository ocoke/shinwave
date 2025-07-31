import threading
import cv2
import os
import time

class PlaybackThread(threading.Thread):
    def __init__(self, video_dir, fallback="assets/loading.mp4"):
        super().__init__()
        self.video_dir = video_dir
        self.fallback = fallback
        self.lock = threading.Lock()
        self.latest_frame = None
        self.running = True
        self.daemon = True
        self.ignore_paths = []

    def run(self):
        while self.running:
            # find mkv files
            try:
                files = [f for f in os.listdir(self.video_dir) if f.lower().endswith(".mkv")]
            except FileNotFoundError:
                files = []

            files.sort()
            if not files or len(files) <= 2:
                playlist = [self.fallback]
            else:
                playlist = [os.path.join(self.video_dir, f) for f in files]

            # filter out the ignored paths
            playlist = [p for p in playlist if p not in self.ignore_paths]
            if not playlist:
                # print("No videos found, using fallback video.")
                playlist = [self.fallback]

            # print(playlist, self.ignore_paths)

            for path in playlist:
                if not self.running:
                    break
                cap = cv2.VideoCapture(path)
                if not cap.isOpened():
                    cap.release()
                    continue

                total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) if cap.get(cv2.CAP_PROP_FRAME_COUNT) > 0 else None
                
                if total_frames and total_frames > 0:
                    interval = 5.0 / total_frames
                else:
                    # fallback to 3 FPS if frame count unknown
                    interval = 1.0 / 3.0
                
                if path not in self.ignore_paths and path != self.fallback:
                    self.ignore_paths.append(path)
                
                last_push = 0.0
                frame_idx = 0
                start_time = time.perf_counter()

                while cap.isOpened() and self.running:
                    ret, frame = cap.read()
                    if not ret:
                        break
                    
                    # resize the frame to 270p
                    frame = cv2.resize(frame, (480, 270))

                    now = time.perf_counter()
                    # desired time to show this frame in the 5s window
                    if total_frames and total_frames > 0:
                        target_time = start_time + frame_idx * interval
                        sleep_time = target_time - now
                        if sleep_time > 0:
                            time.sleep(sleep_time)
                    else:
                        # original 3 FPS fallback
                        if now - last_push < interval:
                            time.sleep(interval - (now - last_push))
                        last_push = time.perf_counter()

                    with self.lock:
                        self.latest_frame = frame.copy()
                    frame_idx += 1

                cap.release()
                

                # print(f"Playback finished for {path}")

                # we remove the video file after playback
                # if path != "assets/loading.mp,":
                    # os.remove(path)
                    
            # short pause before rescanning directory
            time.sleep(0.1)

    def read(self):
        with self.lock:
            return None if self.latest_frame is None else self.latest_frame.copy()

    def stop(self):
        self.running = False