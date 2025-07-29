import threading
import os, sys
import time

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)


from src.image.compress_jpg import compress_jpg, read_image_compressed
from src.fec import apply_fec_to_image
from src.fec import apply_fec_to_image
from src.comm.digital_mod import digital_modulation
from src.packetize import packetize_image_data
from src.comm.create_message import create_message



class FileProcessingThread(threading.Thread):
    def __init__(self, directory_to_watch):
        super().__init__()
        self.directory = directory_to_watch
        self.processed_files = set()
        self.running = True
        self.daemon = True

    def run(self):
        """The main activity of the thread."""
        print(f"Starting to watch for new files in '{self.directory}'...")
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
                            
                            # Wait a moment to ensure FFmpeg has finished writing the file
                            time.sleep(0.5)
                            file_size = os.path.getsize(filepath)
                            print(f"New segment ready: {filename} | Size: {file_size / 1024:.2f} KB")
                            # Placeholder for more processing (e.g., sending the file)

                            time_start = time.time()
                            # we read the video as bytes
                            # although the function is named read_image_compressed, it can handle video files as well
                            video_data = read_image_compressed(filepath)
                            
                            # packetize the video data
                            packets = packetize_image_data(video_data, packet_size=1024)

                            print(f"Packetized {filename} into {len(packets)} packets {time.time() - time_start:.2f} seconds")

                            for i, packet in enumerate(packets):
                                # apply reed-solomon encoding to each packet
                                rs_packet = apply_fec_to_image(packet)

                                # digital modulation of the packet
                                symbols, padding = digital_modulation(rs_packet, M=4)

                                # create the message to send
                                packet_data = create_message(symbols, padding, M=4, sps=10)

                                # TODO: send the packet_data via SDR

                                print(len(packet_data), "samples in packet", i+1)



                            # after sending all the packets we can delete the cache file
                            os.remove(filepath)
                            print(f"Processed and removed {filename} after {time.time() - time_start:.2f} seconds")



                            
                        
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

