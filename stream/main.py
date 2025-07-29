import cv2
import ffmpeg
import threading
import queue
import os, sys


project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.threads.capture import CameraCaptureThread
from src.threads.file import FileProcessingThread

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
process = (
    ffmpeg
    .input('pipe:', format='rawvideo', pix_fmt='bgr24',
           s=f'{w}x{h}', framerate=30)
    .filter('fps', fps=15, round='down') # fps=15
    .filter('scale', w//2, h//2) # scale down to half resolution
    .output('.shinwave_cache/seq%03d.mp4',
            format='segment',
            segment_time=5,
            reset_timestamps=1,
            vcodec='h264_videotoolbox', # the hardware encoder on mac
            pix_fmt='yuv420p',
            r=15,
            preset='ultrafast',
            video_bitrate='200k', # a very low bitrate
            maxrate='250k',
            bufsize='500k')
    .overwrite_output()
    .run_async(pipe_stdin=True)
)

# Main Loop
try:
    while True:
        # Get the latest frame from the thread's queue
        frame = capture_thread.read()


        # horizontally flip the frame (if needed)
        frame = cv2.flip(frame, 1)

        # Write frame to FFmpeg process
        process.stdin.write(frame.tobytes())

        # Display the mirrored feed
        cv2.imshow('Webcam Feed', frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

except (KeyboardInterrupt, BrokenPipeError):
    print("Stopping stream.")

finally:
    # Cleanup
    capture_thread.stop()
    processing_thread.stop()
    cap.release()
    cv2.destroyAllWindows()
    process.stdin.close()
    process.wait()

    # to clean up the cache directory
    for file in os.listdir(".shinwave_cache"):
        os.remove(os.path.join(".shinwave_cache", file))