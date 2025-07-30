"""
The main script for ShinWave sender and receiver application
This script will transmit and then receive packets over the air using the same radio
"""

import os, sys
import time
import numpy as np
import adi
import struct

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.image.compress_jpg import compress_jpg, read_image_compressed
from src.fec import apply_fec_to_image, decode_image_data
from src.comm.digital_mod import digital_modulation
from src.packetize import packetize_image_data, depacketize_image_data
from src.comm.create_message import create_message
from src.comm.read_message import read_message

import matplotlib.pyplot as plt

INPUT_IMG = "assets/test_1_original.jpg"
OUTPUT_IMG = "assets/.output.jpg.tmp"
RECONSTRUCTED_IMG = "assets/reconstructed_image.tmp.jpg"

HEADER_FMT = '>IIII'
HEADER_SIZE = struct.calcsize(HEADER_FMT)

def log(message, debug=False):
    if debug:
        print(f"[DEBUG] {message}")

def receive_message_packet(packet):
    # Process the received packet

    fec_encoded = read_message(packet, M=16, sps=10)

    app_packet_bytes = decode_image_data(fec_encoded)


    if len(app_packet_bytes) < HEADER_SIZE:
        raise ValueError(f"Received data is too short ({len(app_packet_bytes)} bytes) to contain a header.")

    # extract the header info for logging
    # in this case, the header is 16 bytes
    header_size = HEADER_SIZE

    header = app_packet_bytes[:header_size]

    # unpack the header
    unpacked_header = struct.unpack(HEADER_FMT, header)
    packet_num, total_packets, chunk_size, total_size = unpacked_header

    print(f"Packet Number: {packet_num}, Total Packets: {total_packets}, Chunk Size: {chunk_size}, Total Size: {total_size}")

    # The FEC decoded data contains the original packet with potential padding
    # We need to extract only the valid data based on the header
    # The valid packet size is header_size + chunk_size
    valid_packet_size = header_size + chunk_size
    original_packet = app_packet_bytes[:valid_packet_size]

    # Return the original packet data without FEC padding
    return original_packet, packet_num, total_packets

def main(debug=False):    
    os.makedirs(os.path.dirname(OUTPUT_IMG), exist_ok=True)
    os.makedirs(os.path.dirname(RECONSTRUCTED_IMG), exist_ok=True)
    
    print("Starting image compression...")
    time_start = time.time()
    compress_jpg(INPUT_IMG, OUTPUT_IMG, quality=20)
    print(f"Image compression completed in {time.time() - time_start:.2f} seconds")
    
    time_start = time.time()
    img_data = read_image_compressed(OUTPUT_IMG)
    packets = packetize_image_data(img_data, packet_size=1024)
    
    print(f"Created {len(packets)} packets")
    
    # Setup SDR
    # sdr = adi.Pluto("ip:192.168.2.1")
    sdr = adi.Pluto("usb:1.1.5")
    sdr.carrier_frequency = 915e6
    sample_rate = 1e6
    sdr.sample_rate = int(sample_rate)

    processed_packets = []
    final_packets = []
    
    for i, packet in enumerate(packets):
        # start sending packets
        print(f"Transmitting packet {i+1}/{len(packets)}")
        
        # apply Reed-Solomon encoding (for error correction)
        rs_img_data = apply_fec_to_image(packet)
        log(f"Reed-Solomon encoded data length: {len(rs_img_data)} bytes", debug)
        
        symbols, padding, original_bit_len = digital_modulation(rs_img_data, M=16)
        log(f"Digital modulation applied to image data, first 64 symbols: {symbols[:64]}", debug)
        
        packet_data = create_message(symbols, padding, M=16, sps=10)
        tx_signal = packet_data.astype(np.complex64)
        stored_tx = tx_signal.copy()

        sdr.tx(tx_signal)


        log(f"Transmitted packet {i+1} with {len(packet_data)} samples", debug)
        
        sdr.rx_buffer_size = len(packet_data)


        rx_signal = sdr.rx()
        
        print(rx_signal)

        print(f"Received {len(rx_signal)} samples")

        # packet_data, packet_num, total_packets = receive_message_packet(rx_signal)
        # final_packets.append((packet_num, packet_data))

        # do the fft of the received signal
        if i < 5:
            sps = 10  # whatever you used in create_message
            # pick out one sample per symbol (e.g. the center of each symbol)
            indices = np.arange(sps//2, len(rx_signal), sps)

            plt.figure()
            plt.scatter(
                np.real(rx_signal[indices]),
                np.imag(rx_signal[indices]),
                s=5, alpha=0.6
            )
            plt.title("Received Constellation (sps=%d)"%sps)
            plt.xlabel("I")
            plt.ylabel("Q")
            plt.grid(True)
            plt.axis("equal")
            plt.show()



        # if i < 5:
        #     plt.figure()
        #     plt.plot(np.real(rx_signal), np.imag(rx_signal), ".")
        #     plt.xlabel("In-Phase (I)")
        #     plt.ylabel("Quadrature (Q)")
        #     plt.title("Received Signal in IQ Plane")
        #     plt.grid(True)
        #     plt.axis("equal")
        #     plt.show()

        processed_packets.append(len(rx_signal))

        time.sleep(3)

    
    
    final_packets = []
    
    rx_start_time = time.time()
    # for i in range(len(packets)):
    #     print(f"Receiving packet {i+1}/{len(packets)}")

    #     if i > 0:
    #         break
        
    #     try:
    #         expected_length = processed_packets[i] if i < len(processed_packets) else 1024
    #         sdr.rx_buffer_size = expected_length
            
    #         rx_samples = sdr.rx()
    #         log(f"Received {len(rx_samples)} samples", debug)
            
    #         packet_data, packet_num, total_packets = receive_message_packet(rx_samples)
            
    #         final_packets.append((packet_num, packet_data))
            
    #         print(f"Successfully received packet {packet_num+1}")
    #         print(f"Time taken for packet {i+1}: {time.time() - rx_start_time:.2f} seconds")
    #         rx_start_time = time.time()
            
    #     except Exception as e:
    #         print(f"Error receiving packet {i+1}: {e}")
    #         continue

    # print(f"Reception complete. Received: {len(final_packets)}/{len(packets)} packets")

    if final_packets:
        final_packets.sort(key=lambda x: x[0])
        
        sorted_data = [p[1] for p in final_packets]

        reconstructed_data = depacketize_image_data(sorted_data)
        print(f"Reconstructed data size: {len(reconstructed_data)} bytes")

        if len(reconstructed_data) >= 4:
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
        with open(RECONSTRUCTED_IMG, 'wb') as f:
            f.write(original_jpeg_data)

        print(f"Reconstructed image saved to {RECONSTRUCTED_IMG}")
        print(f"Success rate: {len(final_packets)}/{len(packets)} packets")
    else:
        print("No packets received successfully")

if __name__ == "__main__":
    debug_mode = "--debug" in sys.argv
    main(debug=debug_mode)
    print("Full demo complete.")







