import threading
import os
import sys
import time
import re

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.image.compress_jpg import compress_jpg, read_image_compressed
from src.fec import apply_fec_to_image
from src.comm.digital_mod import digital_modulation
from src.packetize import packetize_image_data
from src.comm.create_message import create_message
from src.comm.read_message import read_message

class FileProcessingThread(threading.Thread):
    # the regex to match the sequence files
    SEQ_RE = re.compile(r"seq(\d+)\.mp4$")

    def __init__(self, directory_to_watch):
        super().__init__()
        self.directory = directory_to_watch
        self.processed_idxs = set()
        self.running = True
        self.daemon = True

    def run(self):
        """The main activity of the thread."""
        print(f"Starting to watch for new files in '{self.directory}'...")

        while self.running:
            try:
                files = os.listdir(self.directory)
            except FileNotFoundError:
                time.sleep(1)
                continue

            # extract all sequence indices in the dir
            idxs = []
            for fn in files:
                m = self.SEQ_RE.match(fn)
                if m:
                    idxs.append(int(m.group(1)))

            if idxs:
                max_idx = max(idxs) # get the latest index
                # (the latest file is unfinished)
                # anything strictly below max_idx is finished

                to_process = sorted(i for i in idxs
                                    if i < max_idx and i not in self.processed_idxs)

                for idx in to_process:
                    filename = f"seq{idx:03d}.mp4"
                    filepath = os.path.join(self.directory, filename)

                    # Wait a moment to ensure FFmpeg has finished writing the file
                    # a sequence is about 5 seconds long, so we wait a bit longer
                    # time.sleep(5.8)
                    file_size = os.path.getsize(filepath)
                    print(f"New segment ready: {filename} | Size: {file_size / 1024:.2f} KB")

                    time_start = time.time()
                    # we read the video as bytes
                    # although the function is named read_image_compressed, it can handle video files as well
                    video_data = read_image_compressed(filepath)

                    print(f"Read {len(video_data)} bytes from {filename} in {time.time() - time_start:.2f} seconds")
                    
                    # packetize the video data
                    packets = packetize_image_data(video_data, packet_size=207)

                    print(f"Packetized {filename} into {len(packets)} packets {time.time() - time_start:.2f} seconds")

                    for i, packet in enumerate(packets):
                        # apply reed-solomon encoding to each packet
                        rs_packet = apply_fec_to_image(packet)

                        # digital modulation of the packet
                        symbols, padding, original_bit_len = digital_modulation(rs_packet, M=16)

                        # create the message to send
                        packet_data = create_message(symbols, padding, M=16, sps=10)

                        # TODO: send the packet_data via SDR
                        print(len(packet_data), "samples in packet", i+1)


                        # simulate that we are reading the message
                        decoded_data_bytes = read_message(packet_data, M=16, sps=10)

                    # after sending all the packets we can delete the cache file
                    # os.remove(filepath)
                    print(f"Processed and removed {filename} after {time.time() - time_start:.2f} seconds")

                    self.processed_idxs.add(idx)

            # Wait for a second before checking again
            time.sleep(1)

    def stop(self):
        self.running = False
