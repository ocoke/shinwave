import threading
import os
import sys
import time
import re
import struct
from concurrent.futures import ThreadPoolExecutor, as_completed
import queue

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.image.compress_jpg import compress_jpg, read_image_compressed
from src.fec import apply_fec_to_image
from src.comm.digital_mod import digital_modulation
from src.packetize import packetize_image_data
from src.comm.create_message import create_message
from src.comm.read_message import read_message
from src.comm.receive_image_packet import receive_message_packet
from src.packetize import depacketize_image_data

from comms_lib.pluto import Pluto
from comms_lib.system import DigitalCommSystem

fs = 10e6  # baseband sampling rate (samples per second)
ts = 1 / fs  # baseband sampling period (seconds per sample)
sps = 1
T = ts * sps  # time between data symbols (seconds per symbol)

# ---------------------------------------------------------------
# Initialize transmitter and receiver.
# ---------------------------------------------------------------
tx = Pluto("usb:1.1.5")  # change to your Pluto device
tx.tx_gain = 60  # set the transmitter gain


rx = tx
# Uncomment the line below to use different Pluto devices for tx and rx
# rx = Pluto("usb:7.6.5")
rx.rx_gain = 35  # set the receiver gain

# tx.carrier_frequency = 2.4e9  # set the transmitter frequency
# tx.carrier_frequency = 950e6  # set the transmitter frequency
tx.carrier_frequency = 1.8e9  # set the transmitter frequency
rx.carrier_frequency = tx.carrier_frequency  # set the receiver frequency to match the transmitter


# ---------------------------------------------------------------
# Initialize digital communication system and define system parameters.
# ---------------------------------------------------------------
system = DigitalCommSystem()

system.sps = 6
tx.sample_rate = .6e6
rx.sample_rate = .6e6
rx.rx_rf_bandwidth = int(rx.sample_rate / system.sps * 2)
tx.tx_rf_bandwidth = int(tx.sample_rate / system.sps * 2)

system.set_transmitter(tx)
system.set_receiver(rx)


rx.rx_buffer_size = int(.3e6) # 18360

IGNORE_LAST_PACKET_FAILURE = False

print("Transmitting on frequency:", tx.carrier_frequency / 1e6, "MHz")


def prepare_packet(packet_data, packet_index):
    """
    Prepare a single packet for transmission by applying FEC, modulation, and message creation.
    This function can be called in parallel for multiple packets.
    
    Args:
        packet_data: Raw packet data bytes
        packet_index: Index of the packet for logging
        
    Returns:
        tuple: (packet_index, prepared_packet_data) or (packet_index, None) if error
    """
    try:
        # Apply reed-solomon encoding to the packet
        rs_packet = apply_fec_to_image(packet_data)
        
        # Digital modulation of the packet
        symbols, padding, original_bit_len = digital_modulation(rs_packet, M=16)
        
        # Create the message to send
        prepared_packet_data = create_message(symbols, padding, M=16, sps=sps)
        
        return (packet_index, prepared_packet_data)
    except Exception as e:
        print(f"Error preparing packet {packet_index}: {e}")
        return (packet_index, None)



class FileProcessingThread(threading.Thread):
    # the regex to match the sequence files
    SEQ_RE = re.compile(r"seq(\d+)\.mkv$")

    def __init__(self, directory_to_watch):
        super().__init__()
        self.directory = directory_to_watch
        self.processed_idxs = set()
        self.running = True
        self.daemon = True

    def run(self):
        """The main activity of the thread."""
        # print(f"Starting to watch for new files in '{self.directory}'...")

        all_packet_count = 0
        success_packet_count = 0
        avg_packet_time_total = 0
        avg_count_packet_time = 0

        avg_sequence_time = 0
        avg_sequence_time_total = 0
        avg_sequence_time_count = 0

        min_packet_time = float('inf')
        SAVE_ANALYSIS = True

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
                    filename = f"seq{idx:03d}.mkv"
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

                    # print(f"Read {len(video_data)} bytes from {filename} in {time.time() - time_start:.2f} seconds")
                    
                    # packetize the video data
                    packets = packetize_image_data(video_data, packet_size=5500) #1760

                    # print(f"Packetized {filename} into {len(packets)} packets {time.time() - time_start:.2f} seconds")

                    final_packets = []
                    final_packets_len = len(packets)  # We know total packets upfront

                    total_lost_packets = []
                    
                    MAX_RETRIES = 1
                    start_time = time.time()

                    # Step 1: Prepare packets in parallel
                    print(f"Preparing {len(packets)} packets in parallel...")
                    prepared_packets = {}  # Dictionary to store prepared packets by index
                    
                    # Use ThreadPoolExecutor for parallel packet preparation
                    with ThreadPoolExecutor(max_workers=min(8, len(packets))) as executor:
                        # Submit all packet preparation tasks
                        future_to_index = {
                            executor.submit(prepare_packet, packet, i): i 
                            for i, packet in enumerate(packets)
                        }
                        
                        # Collect results as they complete
                        for future in as_completed(future_to_index):
                            packet_index, prepared_data = future.result()
                            if prepared_data is not None:
                                prepared_packets[packet_index] = prepared_data
                                print(f"Packet {packet_index + 1} prepared successfully")
                            else:
                                print(f"Failed to prepare packet {packet_index + 1}")

                    preparation_time = time.time() - start_time
                    print(f"Packet preparation completed in {preparation_time:.2f} seconds")

                    # Step 2: Transmit packets sequentially (cannot be parallelized due to radio hardware)
                    print(f"Starting sequential transmission of {len(prepared_packets)} prepared packets...")
                    transmission_start = time.time()

                    for i in range(len(packets)):
                        print(f"{total_lost_packets} packets lost so far")

                        if i not in prepared_packets:
                            print(f"Skipping packet {i + 1} - preparation failed")
                            total_lost_packets.append(i + 1)
                            continue

                        packet_successfully_received = False
                        retry_count = 0
                        packet_data = prepared_packets[i]
                        
                        while not packet_successfully_received and retry_count <= MAX_RETRIES:

                            if retry_count > 0:
                                if i == final_packets_len and IGNORE_LAST_PACKET_FAILURE:
                                    # this is a super optimized thing for experimental purposes
                                    # the last packet is treated differently
                                    # we just throw it away
                                    break

                                print(f"Retransmitting packet {i + 1}, attempt {retry_count + 1}/{MAX_RETRIES + 1}")
                                # For retries, we need to re-prepare the packet
                                retry_result = prepare_packet(packets[i], i)
                                if retry_result[1] is not None:
                                    packet_data = retry_result[1]
                                else:
                                    print(f"Failed to re-prepare packet {i + 1} for retry")
                                    retry_count += 1
                                    continue

                            print(len(packet_data), "samples in packet", i+1)

                            system.transmit_signal(packet_data)
                            
                            receive_signal = system.receive_signal()

                            packet_data_received, packet_num, total_packets = receive_message_packet(receive_signal, sps=sps)
                            
                            if packet_data_received is None:
                                # print(f"WARNING!! Packet {i + 1} corrupted on attempt {retry_count + 1}")
                                retry_count += 1
                                if retry_count <= MAX_RETRIES:
                                    # print(f"Preparing to retransmit packet {i + 1}...")
                                    time.sleep(0.1)
                                else:
                                    print(f"CRITICAL: Packet {i + 1} failed after {MAX_RETRIES + 1} attempts, skipping...")
                                    total_lost_packets.append(i + 1)
                                    break
                            else:
                                print(f"Successfully received packet {packet_num + 1}/{total_packets if total_packets else len(packets)}")
                                if retry_count > 0:
                                    # print(f"Packet {i + 1} successfully received after {retry_count + 1} attempts")
                                    pass
                                
                                packet_successfully_received = True
                                final_packets.append((packet_num, packet_data_received))

                                avg_count_packet_time += 1
                                avg_packet_time_total += (time.time() - transmission_start)

                                min_packet_time = min(min_packet_time, time.time() - transmission_start)

                                print(f"Time taken for packet {i + 1}: {time.time() - transmission_start:.2f} seconds")
                                transmission_start = time.time()
                                
                        if packet_successfully_received:
                            receive_symbols = receive_signal[sps // 2 :: sps]
                            print("Number of receive symbols: ", len(receive_symbols))
                            success_packet_count += 1

                        all_packet_count += 1

                    final_packets.sort(key=lambda x: x[0])
    
                    # Check for missing packets and warn the user
                    received_packet_nums = set(p[0] for p in final_packets)
                    missing_packets = [i for i in range(len(packets)) if i not in received_packet_nums]
                    if missing_packets:
                        # print(f"Warning: Missing {len(missing_packets)} packets: {missing_packets[:10]}{'...' if len(missing_packets) > 10 else ''}")
                        pass
                    
                    # Extract just the data from the sorted packets
                    sorted_data = [p[1] for p in final_packets]

                    # Depacketize the image data
                    reconstructed_data = depacketize_image_data(sorted_data)
                    # print(f"Reconstructed data size: {len(reconstructed_data)} bytes")

                    # The reconstructed data contains the FEC header and padding added by read_image_compressed()
                    # We need to remove the 4-byte header and any padding to get the original video data
                    if len(reconstructed_data) >= 4:
                        # Read the FEC padding length from the header
                        pad_len = struct.unpack('>I', reconstructed_data[:4])[0]
                        # print(f"FEC padding length: {pad_len} bytes")
                        
                        # Extract the original video data (skip 4-byte header, remove padding)
                        if pad_len > 0:
                            original_video_data = reconstructed_data[4:-pad_len]
                        else:
                            original_video_data = reconstructed_data[4:]
                        
                        # print(f"Original video data size: {len(original_video_data)} bytes")
                    else:
                        print("Error: Reconstructed data is too short to contain FEC header")
                        original_video_data = reconstructed_data

                    # Save the reconstructed video data to a file
                    output_file = f".received_shinwave_cache/{filename}"
                    with open(output_file, 'wb') as f:
                        f.write(original_video_data)

                    print(f"Reconstructed video saved to {output_file}")
                    print(f"RECEIVED: Processed {filename} in {time.time() - time_start:.2f} seconds")
                    avg_sequence_time_total += (time.time() - time_start)
                    avg_sequence_time_count += 1

                    self.processed_idxs.add(idx)

            # Wait for a shorter interval before checking again for better responsiveness
            time.sleep(0.1)

            if SAVE_ANALYSIS:
                # Save the analysis results to a file
                with open("file_processing_analysis.txt", "w") as f:
                    f.write(f"Total packets sent: {all_packet_count}\n")
                    f.write(f"Total packets successfully received: {success_packet_count}\n")
                    f.write(f"Average packet time: {((avg_packet_time_total / avg_count_packet_time) if avg_count_packet_time > 0 else 0):.2f} seconds\n")
                    f.write(f"Minimum packet time: {min_packet_time:.2f} seconds\n")
                    f.write(f"Average sequence time: {((avg_sequence_time_total / avg_sequence_time_count) if avg_sequence_time_count > 0 else 0):.2f} seconds\n")

    def stop(self):
        self.running = False
