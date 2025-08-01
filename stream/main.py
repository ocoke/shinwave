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



# Grab one frame to get width/height and start the FFmpeg process
frame = capture_thread.read()
h, w = frame.shape[:2]

# Build the FFmpeg pipeline
# The framerate you want for the output
SEGMENT_SEC   = 3          # 3-s chunks → sub-second player latency
OUTPUT_FPS    = 12          # 5 fps after decimation
GOP           = OUTPUT_FPS * SEGMENT_SEC   # keep 1 key-frame per segment

# Software encoding pipeline
# process = (
#     ffmpeg
#     .input('pipe:', format='rawvideo', pix_fmt='bgr24',
#            s=f'{w}x{h}', framerate=30)
#     .filter('fps', fps=3, round='down')
#     .filter('setpts', 'N/(3*TB)')
#     .filter('format', 'gray')  # grayscale
#     .filter('hqdn3d', 1.5, 1.5, 6, 6)  # mild denoise if noise is present
#     .filter('scale', w//4, h//4)
#     .output(
#         '.shinwave_cache/seq%03d.mkv',
#         format='segment',
#         segment_time=6,  # longer chunk to reduce header overhead
#         segment_format='matroska',
#         reset_timestamps=1,
#         vcodec='libx265',  # switch to HEVC
#         pix_fmt='yuv420p',  # still uses luma/chroma, but content is gray
#         crf=50,  # HEVC crf scale differs; tune for acceptable quality/size
#         vsync='cfr',
#         g=18,  # keyframe every 6 seconds at 3fps
#         force_key_frames='expr:gte(t,n_forced*6)',
#         **{'x265-params': 'keyint=18:repeat-headers=1:ref=5:aq-mode=2'},
#         **{'preset': 'ultrafast'},  # ultrafast for low latency
#     )
#     .overwrite_output()
#     .run_async(pipe_stdin=True)
# )


# Hardware acceleration pipeline
# Optimized Hardware acceleration pipeline

new_w = w // 4
new_h = h // 4

process = (
    ffmpeg
    # 1. Expect single-channel GRAY input
    .input('pipe:', format='rawvideo', pix_fmt='gray',
           s=f'{new_w}x{new_h}', framerate=30)

    .filter('fps', fps=OUTPUT_FPS, round='down')
    .filter('setpts', f'N/({OUTPUT_FPS}*TB)')
    
    # 2. Let FFmpeg do the fast gray -> nv12 conversion
    .filter('format', 'nv12')

    # 3. The lutyuv filter is no longer needed
    .output(
        '.shinwave_cache/seq%03d.mkv',
        format='segment',
        segment_time=SEGMENT_SEC,
        segment_format='matroska',
        reset_timestamps=1,
        vcodec='hevc_videotoolbox',
        pix_fmt='nv12',
        vsync='cfr',
        g=GOP,
        force_key_frames=f'expr:gte(t,n_forced*{SEGMENT_SEC})',
        **{
            # 'b:v'      : '70k',
            # 'maxrate'  : '70k',
            # 'bufsize'  : '70k',
            'q:v': 20,
            'realtime' : '1',
            'allow_sw' : '0',
        }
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
            # playback_frame = None  # Placeholder for playback frame


            if webcam_frame is not None:
                flipped = cv2.flip(webcam_frame, 1)
                resized = cv2.resize(flipped, (w // 4, h // 4))

                gray_frame = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)

                # flipped = webcam_frame.copy()
                process.stdin.write(
                    gray_frame.tobytes()
                )
                cv2.imshow("Webcam Feed", flipped)

            if playback_frame is not None:
                cv2.imshow("MKV Playback", playback_frame)

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break

    except KeyboardInterrupt:
        pass
    finally:
        cam_thread.stop()
        playback_thread.stop()
        processing_thread.stop()
        cv2.destroyAllWindows()

        # remove all cache files
        for file in os.listdir(".shinwave_cache"):
            os.remove(os.path.join(".shinwave_cache", file))
        for file in os.listdir(".received_shinwave_cache"):
            os.remove(os.path.join(".received_shinwave_cache", file))

if __name__ == "__main__":
    main()