# This is the demonstration function for sending a compressed image

import os, sys
import time
import numpy as np

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)


from src.image.compress_jpg import compress_jpg, read_image_compressed
from src.fec import apply_fec_to_image, decode_image_data
from src.packetize import depacketize_image_data
from src.comm.digital_mod import digital_modulation, digital_demodulation
from src.comm.create_message import create_message


import matplotlib.pyplot as plt

from sender.image.demo import generate_message_packets
from src.comm.read_message import read_message
from src.comm.receive_image_packet import receive_message_packet

import struct

# Configuration: Set to True to simulate transmission errors for testing error handling
SIMULATE_ERRORS = False



def main():    
    packets = generate_message_packets(debug=False)

    final_packets = []

    current_packet_num = 0
    final_packets_len = 1

    start_time = time.time()
    while current_packet_num < final_packets_len:
        # Simulate receiving a packet
        
        msg = packets[current_packet_num]
        
        # Simulate transmission errors
        if SIMULATE_ERRORS and np.random.rand() < 0.4:  
            # each value in the msg[] can be 0.2 +- off
            msg += np.random.uniform(-0.4, 0.4, size=msg.shape)

        packet_data, packet_num, total_packets = receive_message_packet(msg)
        
        # Skip corrupted packets
        if packet_data is None:
            print(f"Skipping corrupted packet {current_packet_num + 1}")
            current_packet_num += 1
            continue
            
        print(f"Received packet {packet_num + 1}/{total_packets}")

        # update it
        final_packets_len = total_packets
        final_packets.append((packet_num, packet_data))
        current_packet_num += 1

        print(f"Time taken for packet {current_packet_num}: {time.time() - start_time:.2f} seconds")
        start_time = time.time()

    print(f"Successfully received {len(final_packets)} out of {final_packets_len} packets")

    # Sort packets by packet number before depacketizing
    final_packets.sort(key=lambda x: x[0])
    
    # Check for missing packets and warn the user
    received_packet_nums = set(p[0] for p in final_packets)
    missing_packets = [i for i in range(final_packets_len) if i not in received_packet_nums]
    if missing_packets:
        print(f"Warning: Missing {len(missing_packets)} packets: {missing_packets[:10]}{'...' if len(missing_packets) > 10 else ''}")
    
    # Extract just the data from the sorted packets
    sorted_data = [p[1] for p in final_packets]

    # Depacketize the image data
    reconstructed_data = depacketize_image_data(sorted_data)
    print(f"Reconstructed data size: {len(reconstructed_data)} bytes")

    # The reconstructed data contains the FEC header and padding added by read_image_compressed()
    # We need to remove the 4-byte header and any padding to get the original JPEG
    if len(reconstructed_data) >= 4:
        # Read the FEC padding length from the header
        pad_len = struct.unpack('>I', reconstructed_data[:4])[0]
        print(f"FEC padding length: {pad_len} bytes")
        
        # Extract the original JPEG data (skip 4-byte header, remove padding)
        if pad_len > 0:
            original_jpeg_data = reconstructed_data[4:-pad_len]
        else:
            original_jpeg_data = reconstructed_data[4:]
        
        print(f"Original JPEG data size: {len(original_jpeg_data)} bytes")
    else:
        print("Error: Reconstructed data is too short to contain FEC header")
        original_jpeg_data = reconstructed_data

    # Save the reconstructed image data to a file
    output_file = "assets/reconstructed_image.tmp.jpg"
    with open(output_file, 'wb') as f:
        f.write(original_jpeg_data)

    print(f"Reconstructed image saved to {output_file}")

if __name__ == "__main__":
    main()
    
