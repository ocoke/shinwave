"""
This is the test code for capturing webcam live streams and encoding them into multiple video files.
"""
import cv2
import ffmpeg

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FPS, 30)

# grab one frame for its width/height
ret, frame = cap.read()
if not ret:
    raise RuntimeError("Camera frame grab failed")
h, w = frame.shape[:2]

# build an ffmpeg pipeline
process = (
    ffmpeg
    .input('pipe:', format='rawvideo', pix_fmt='bgr24',
           s=f'{w}x{h}', framerate=30)
    .filter('fps', fps=15, round='down')
    .filter('scale', w//2, h//2)
    .output('.shinwave_cache/seq%03d.mp4',
            format='segment',
            segment_time=5,
            reset_timestamps=1,
            # --- The Key Changes ---
            vcodec='libx264',             # Use the reliable software encoder
            pix_fmt='yuv420p',
            r=15,
            preset='ultrafast',            # 'preset' is a private option for x264
            video_bitrate='200k',        # Use the explicit 'video_bitrate' keyword
            maxrate='250k',
            bufsize='500k')
    .overwrite_output()
    .run_async(pipe_stdin=True)
)
# --- The rest of your code remains the same ---

# write the first frame…
process.stdin.write(frame.tobytes())

while True:
    ret, frame = cap.read()
    if not ret:
        break
    # mirror for display, but encoding always uses the raw frame
    cv2.imshow('Webcam Feed', cv2.flip(frame, 1))
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

    process.stdin.write(frame.tobytes())

cap.release()
cv2.destroyAllWindows()
process.stdin.close()
process.wait()