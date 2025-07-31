import cv2
import ffmpeg
import threading
import queue
import time
import os, sys


project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.threads.capture import CameraCaptureThread
from src.threads.file import FileProcessingThread
from src.threads.playback import PlaybackThread

# ------------------
# Main Application
# ------------------

os.makedirs(".shinwave_cache", exist_ok=True)

# Initialize Camera
cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FPS, 30)

# Start the Camera Capture Thread
capture_thread = CameraCaptureThread(cap)
capture_thread.start()


processing_thread = FileProcessingThread(".shinwave_cache")
processing_thread.start()

playback_thread = PlaybackThread(".received_shinwave_cache")
playback_thread.start()


# Grab one frame to get width/height and start the FFmpeg process
frame = capture_thread.read()
h, w = frame.shape[:2]

# Build the FFmpeg pipeline
# The framerate you want for the output
OUTPUT_FPS = 5


# process = (
#     ffmpeg
#     .input('pipe:', format='rawvideo', pix_fmt='bgr24',
#            s=f'{w}x{h}', framerate=30)
#     .filter('fps', fps=OUTPUT_FPS, round='down')
#     .filter('setpts', f'N/({OUTPUT_FPS}*TB)')
#     .filter('scale', w//4, h//4)
#     .output('.shinwave_cache/seq%03d.mp4',
#             format='segment',
#             # Set this to HALF of your desired duration
#             segment_time=2.5,
#             reset_timestamps=1,
#             pix_fmt='yuv420p',
#             vcodec='libx264',
#             crf=50,
#             vsync='cfr'
#             )
#     .overwrite_output()
#     .run_async(pipe_stdin=True)
# )

# This is continuous stream -> request completely different
# process = (
#     ffmpeg
#     .input('pipe:', format='rawvideo', pix_fmt='bgr24',
#            s=f'{w}x{h}', framerate=30)
#     .filter('fps', fps=3, round='down')
#     .filter('setpts', 'N/(3*TB)')
#     .filter('scale', w//4, h//4)
#     .output('pipe:', format='h264',
#             vcodec='libx264',
#             crf=50,
#             vsync='cfr',
#             g=15,                                         # keyframe every 15 frames
#             force_key_frames='expr:gte(t,n_forced*5)',    # align I-frames on 5s boundaries
#             **{'x264-params': 'repeat-headers=1'}         # emit SPS/PPS before each keyframe
#     )
#     .run_async(pipe_stdin=True, pipe_stdout=True)
# )


process = (
    ffmpeg
    .input(
        'pipe:', format='rawvideo', pix_fmt='bgr24',
        s=f'{w}x{h}', framerate=30
    )
    .filter('fps', fps=3, round='down')
    .filter('setpts', 'N/(3*TB)')
    .filter('scale', w//4, h//4)
    .output(
        '.shinwave_cache/seq%03d.mkv',
        format='segment',               # use the segment muxer
        segment_time=5,                 # 5-second chunks
        segment_format='matroska',      # output Matroska container
        reset_timestamps=1,             # start pts at zero for each file
        vcodec='libx264',
        pix_fmt='yuv420p',
        crf=50,
        vsync='cfr',
        g=15,                            # keyframe every 15 frames
        force_key_frames='expr:gte(t,n_forced*5)',
        **{'x264-params': 'repeat-headers=1'}  # embed SPS/PPS before each I-frame
    )
    .overwrite_output()
    .run_async(pipe_stdin=True)
)

# Main Loop
def main():
    # webcam setup
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FPS, 30)
    cam_thread = CameraCaptureThread(cap)
    cam_thread.start()

    # folder playback
    playback_thread = PlaybackThread(".received_shinwave_cache")
    playback_thread.start()

    # optional FFmpeg pipeline from webcam frame (your existing code) could go here
    # (you can reuse cam_thread.read() for that)

    cv2.namedWindow("Webcam Feed", cv2.WINDOW_NORMAL)
    cv2.namedWindow("MKV Playback", cv2.WINDOW_NORMAL)
    last_frame_time = time.time()
    last_frame_count = 0

    try:
        while True:
            webcam_frame = cam_thread.read()
            playback_frame = playback_thread.read()


            if webcam_frame is not None:
                flipped = cv2.flip(webcam_frame, 1)
                # flipped = webcam_frame.copy()
                process.stdin.write(
                    flipped.tobytes()
                )
                cv2.imshow("Webcam Feed", flipped)

            if playback_frame is not None:
                cv2.imshow("MKV Playback", playback_frame)

            key = cv2.waitKey(30) & 0xFF
            if key == ord("q"):
                break

    except KeyboardInterrupt:
        pass
    finally:
        cam_thread.stop()
        playback_thread.stop()
        cv2.destroyAllWindows()

        # remove all cache files
        for file in os.listdir(".shinwave_cache"):
            os.remove(os.path.join(".shinwave_cache", file))
        for file in os.listdir(".received_shinwave_cache"):
            os.remove(os.path.join(".received_shinwave_cache", file))

if __name__ == "__main__":
    main()
