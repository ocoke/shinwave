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

import struct

# Configuration: Set to True to simulate transmission errors for testing error handling
SIMULATE_ERRORS = False

HEADER_FMT  = '>IIII'
HEADER_SIZE = struct.calcsize(HEADER_FMT)

def receive_message_packet(packet):
    # Process the received packet
    try:
        fec_encoded = read_message(packet, M=4, sps=10)
        app_packet_bytes = decode_image_data(fec_encoded)

        if len(app_packet_bytes) < HEADER_SIZE:
            return None, None, None

        # extract the header info for logging
        # in this case, the header is 16 bytes
        header_size = HEADER_SIZE

        header = app_packet_bytes[:header_size]

        # unpack the header
        unpacked_header = struct.unpack(HEADER_FMT, header)
        packet_num, total_packets, chunk_size, total_size = unpacked_header

        print(f"Packet Number: {packet_num}, Total Packets: {total_packets}, Chunk Size: {chunk_size}, Total Size: {total_size}")

        # Validate that the packet header makes sense
        # Packet numbers should be reasonable and chunk size should be positive but not too large
        if packet_num < 0 or packet_num > 100000 or total_packets < 1 or total_packets > 100000 or chunk_size < 0 or chunk_size > 10000:
            print(f"Warning: Invalid packet header detected, skipping packet (num={packet_num}, total={total_packets}, chunk_size={chunk_size})")
            return None, None, None

        # The FEC decoded data contains the original packet with potential padding
        # We need to extract only the valid data based on the header
        # The valid packet size is header_size + chunk_size
        valid_packet_size = header_size + chunk_size
        if valid_packet_size > len(app_packet_bytes):
            print(f"Warning: Packet claims to be larger than available data, skipping packet")
            return None, None, None
            
        original_packet = app_packet_bytes[:valid_packet_size]

        # Return the original packet data without FEC padding
        return original_packet, packet_num, total_packets
        
    except Exception as e:
        print(f"Warning: Failed to decode packet due to error: {e}")
        return None, None, None
    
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
        if SIMULATE_ERRORS and np.random.rand() < 0.6:  
            # each value in the msg[] can be 0.2 +- off
            msg += np.random.uniform(-0.45, 0.45, size=msg.shape)

        # apply random loss
        if np.random.rand() < 0.6:  
            # each value in the msg[] can be 0.2 +- off
            msg += np.random.uniform(-0.45, 0.45, size=msg.shape)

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
    
