import threading
import queue
class CameraCaptureThread(threading.Thread):
    def __init__(self, cap, max_queue_size=1):
        super(CameraCaptureThread, self).__init__()
        self.cap = cap
        self.q = queue.Queue(maxsize=max_queue_size)
        self.running = True
        self.daemon = True # Allows main thread to exit even if this thread is running

    def run(self):
        """Method representing the thread's activity."""
        while self.running:
            ret, frame = self.cap.read()
            if not ret:
                self.running = False
                continue
            if not self.q.full():
                # If the queue is not full, put the new frame in
                self.q.put(frame)

    def read(self):
        """Retrieve the most recent frame from the queue."""
        return self.q.get()

    def stop(self):
        """Stop the thread."""
        self.running = False
