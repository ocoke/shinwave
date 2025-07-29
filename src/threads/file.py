import threading
import os
import time

class FileProcessingThread(threading.Thread):
    def __init__(self, directory_to_watch):
        super().__init__()
        self.directory = directory_to_watch
        self.processed_files = set()
        self.running = True
        self.daemon = True

    def run(self):
        """The main activity of the thread."""
        print(f"👀 Starting to watch for new files in '{self.directory}'...")
        # Initial scan to ignore any files that might already be there
        try:
            self.processed_files = set(os.listdir(self.directory))
        except FileNotFoundError:
            pass # Directory might not exist yet, that's fine

        while self.running:
            try:
                current_files = set(os.listdir(self.directory))
                # Find the difference between current files and what we've already processed
                new_files = current_files - self.processed_files

                if new_files:
                    # Sort to process files in order (e.g., seq001, seq002)
                    for filename in sorted(list(new_files)):
                        if filename.endswith('.mp4'):
                            filepath = os.path.join(self.directory, filename)
                            
                            # --- THIS IS WHERE YOU DO YOUR WORK ---
                            # Wait a moment to ensure FFmpeg has finished writing the file
                            time.sleep(0.5)
                            file_size = os.path.getsize(filepath)
                            print(f"New segment ready: {filename} | Size: {file_size / 1024:.2f} KB")
                            # Placeholder for more processing (e.g., sending the file)
                            # send_file(filepath)
                            # ----------------------------------------
                        
                        # Mark this file as processed
                        self.processed_files.add(filename)

                # Wait for a second before checking again
                time.sleep(1)
            except FileNotFoundError:
                # If the directory is created after the thread starts, just wait
                time.sleep(1)
            except Exception as e:
                print(f"Error in file polling thread: {e}")
                break

    def stop(self):
        self.running = False

