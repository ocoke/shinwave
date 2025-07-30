# ruff: noqa: F405
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from comms_lib.pluto import Pluto
from comms_lib.system import DigitalCommSystem

import os, sys
import struct
import time

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.image.compress_jpg import compress_jpg, read_image_compressed
from src.fec import apply_fec_to_image, decode_image_data
from src.comm.digital_mod import digital_modulation
from src.packetize import packetize_image_data, depacketize_image_data
from src.comm.create_message import create_message
from src.comm.read_message import read_message


INPUT_IMG = "assets/myfavalbum.jpg" 
OUTPUT_IMG = "assets/.output.jpg.tmp"
RECONSTRUCTED_IMG = "assets/reconstructed_image.tmp.jpg"

HEADER_FMT = '>IIII'
HEADER_SIZE = struct.calcsize(HEADER_FMT)

# ---------------------------------------------------------------
# Digital communication system parameters.
# ---------------------------------------------------------------
fs = 10e6  # baseband sampling rate (samples per second)
ts = 1 / fs  # baseband sampling period (seconds per sample)
sps = 10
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

tx.carrier_frequency = 1.8e9  # set the transmitter frequency
rx.carrier_frequency = tx.carrier_frequency  # set the receiver frequency to match the transmitter


# ---------------------------------------------------------------
# Initialize digital communication system and define system parameters.
# ---------------------------------------------------------------
system = DigitalCommSystem()
system.set_transmitter(tx)
system.set_receiver(rx)


def receive_message_packet(packet):
    # Process the received packet
    try:
        fec_encoded = read_message(packet, M=16, sps=sps)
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
    print("Starting image compression...")
    time_start = time.time()
    compress_jpg(INPUT_IMG, OUTPUT_IMG, quality=20)

    print(f"Image compression completed in {time.time() - time_start:.2f} seconds")
    
    time_start = time.time()
    img_data = read_image_compressed(OUTPUT_IMG)
    packets = packetize_image_data(img_data, packet_size=207) # we tried it out and that's the max packet size that can fit in 5180 symbols

    # add a dummy packet at the very end with same size as the others
    # dummy_packet = np.zeros(1024, dtype=np.uint8)
    # packets.append(dummy_packet)
    

    final_packets = []

    current_packet_num = 0
    final_packets_len = 1

    MAX_RETRIES = 3
    
    start_time = time.time()
    for i, packet in enumerate(packets):
        print(f"Packet {i + 1}/{len(packets)}: {len(packet)} bytes")
        
        packet_successfully_received = False
        retry_count = 0
        #loop for retransmission
        while not packet_successfully_received and retry_count <= MAX_RETRIES:
            if retry_count > 0:
                print(f"Retransmitting packet {i + 1}, attempt {retry_count + 1}/{MAX_RETRIES + 1}")
            
            rs_img_data = apply_fec_to_image(packet)
            # print(f"Reed-Solomon encoded data length: {len(rs_img_data)} bytes")

            symbols, padding, original_bit_len = digital_modulation(rs_img_data, M=16)

            transmit_signal = create_message(symbols, padding, M=16, sps=sps)

            system.transmit_signal(transmit_signal)

            # print("Transmitted packet with symbols:", symbols[:64])  # Log first 64 symbols for debugging

            receive_signal = system.receive_signal()
            
            # print("Received signal with symbols:", receive_signal[:64])

            packet_data, packet_num, total_packets = receive_message_packet(receive_signal)

            final_packets_len = total_packets

            if final_packets_len is None:
                final_packets_len = 1  # Default to 1 if total_packets is None

            print('total packets: ', total_packets)
            print('total symbols in the packet: ', len(receive_signal))

            # if i == final_packets_len:
            #     print("Last packet received, is a dummy one, throw it away...")
            #     break

            if packet_data is None:
                print(f"WARNING!! Packet {i + 1} corrupted on attempt {retry_count + 1}")
                retry_count += 1
                if retry_count <= MAX_RETRIES:
                    print(f"Preparing to retransmit packet {i + 1}...")
                    time.sleep(0.1)
                else:
                    print(f"CRITICAL: Packet {i + 1} failed after {MAX_RETRIES + 1} attempts, skipping...")
                    current_packet_num += 1
                    break

                # plot transmitted and received signals
                plt.figure(figsize=(12, 8))
                plt.subplot(2, 1, 1)
                plt.plot(np.real(transmit_signal), color="blue", marker="o", label="Real Transmit")
                plt.plot(np.real(receive_signal), color="red", label="Real Receive")
                plt.title("Transmit and Receive Signals (Real)")
                plt.xlabel("Time Samples")
                plt.ylabel("Amplitude")
                plt.grid(True)
                plt.legend()

                plt.subplot(2, 1, 2)
                plt.plot(np.imag(transmit_signal), color="blue", marker="o", label="Imaginary Transmit")
                plt.plot(np.imag(receive_signal), color="red", label="Imaginary Receive")
                plt.title("Transmit and Receive Signals (Imaginary)")
                plt.xlabel("Time Samples")
                plt.ylabel("Amplitude")
                plt.grid(True)
                plt.legend()

                plt.show()


            else:
                print(f"Successfully received packet {packet_num + 1}/{total_packets}")
                if retry_count > 0:
                    print(f"Packet {i + 1} successfully received after {retry_count + 1} attempts")
                
                packet_successfully_received = True
                final_packets.append((packet_num, packet_data))
                current_packet_num += 1

                print(f"Time taken for packet {current_packet_num}: {time.time() - start_time:.2f} seconds")
                start_time = time.time()



        # plot transmitted and received signals
        # plt.figure(figsize=(12, 10))
        # plt.subplot(2, 1, 1)
        # plt.plot(np.real(transmit_signal), color="blue", marker="o", label="Real Transmit")
        # plt.plot(np.real(receive_signal), color="red", label="Real Receive")
        # plt.title("Transmit and Receive Signals (Real)")
        # plt.xlabel("Time Samples")
        # plt.ylabel("Amplitude")
        # plt.grid(True)
        # plt.legend()

        # plt.subplot(2, 1, 2)
        # plt.plot(np.imag(transmit_signal), color="blue", marker="o", label="Imaginary Transmit")
        # plt.plot(np.imag(receive_signal), color="red", label="Imaginary Receive")
        # plt.title("Transmit and Receive Signals (Imaginary)")
        # plt.xlabel("Time Samples")
        # plt.ylabel("Amplitude")
        # plt.grid(True)
        # plt.legend()

        # plt.savefig(f"assets/transmit_receive_signals_{current_packet_num}.png")
        # plt.show()

        # take every sps-th sample
        if packet_successfully_received:
            receive_symbols = receive_signal[sps // 2 :: sps]
            print("Number of receive symbols: ", len(receive_symbols))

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
    start = time.time()
    main()
    print(f"Demo completed in {time.time() - start:.2f} seconds")
    print("Demo complete.")