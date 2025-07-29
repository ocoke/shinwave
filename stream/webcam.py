import cv2, ffmpeg

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FPS, 30) 

# grab one frame to read w×h
ret, frame = cap.read()
if not ret:
    raise RuntimeError("Camera frame grab failed")
h, w = frame.shape[:2]

process = (
    ffmpeg
    .input('pipe:', format='rawvideo', pix_fmt='bgr24',
           s=f'{w}x{h}')                  # no framerate here
    .filter('fps', fps=10, round='down')  # drop half the frames
    .filter('scale', w//2, h//2)
    .output('webcam_out.mp4',
            vcodec='h264_videotoolbox',
            pix_fmt='yuv420p',
            r=10)                         # final file is 10 fps
    .global_args('-preset', 'ultrafast', '-b:v', '200k')
    .overwrite_output()
    .run_async(pipe_stdin=True)
)

# push the first frame
process.stdin.write(frame.tobytes())

while True:
    ret, frame = cap.read()
    if not ret:
        break
    frame = cv2.flip(frame, 1)
    cv2.imshow('Webcam Feed', frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

    process.stdin.write(frame.tobytes())

cap.release()
cv2.destroyAllWindows()
process.stdin.close()
process.wait()
