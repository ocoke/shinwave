# The main script for ShinWave sender application
# This script will send a compressed image to the receiver

import os, sys
import time
import numpy as np
import adi


project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)


from src.image.compress_jpg import compress_jpg, read_image_compressed
from src.fec import apply_fec_to_image
from src.fec import apply_fec_to_image
from src.comm.digital_mod import digital_modulation
from src.packetize import packetize_image_data
from src.comm.create_message import create_message

import matplotlib.pyplot as plt

# The image to be sent
INPUT_IMG = "assets/test_1_original.jpg" 
# The temporary output image
OUTPUT_IMG = "assets/.output.jpg.tmp"

def log(message, debug=False):
    if debug:
        print(f"[DEBUG] {message}")
    else:
        return


def main(debug=False):
    os.makedirs(os.path.dirname(OUTPUT_IMG), exist_ok=True)
    
    log("Starting image compression...", debug)

    # Compress the image
    compress_jpg(INPUT_IMG, OUTPUT_IMG, quality=20)

    log(f"Image compressed and saved to {OUTPUT_IMG}", debug)

    time_start = time.time()
    # Get the flattened image data
    img_data = read_image_compressed(OUTPUT_IMG)

    packets = packetize_image_data(img_data, packet_size=1024)

    for i, packet in enumerate(packets):
        log(packet[:64], debug)  # Log first 64 bytes of image data for debugging

        rs_img_data = apply_fec_to_image(packet)

        log(f"Reed-Solomon encoded data length: {len(rs_img_data)} bytes", debug)
        log(f"Original image data length: {len(packet)} bytes", debug)

        log(rs_img_data[:64], debug)  # Log first 64 bytes of RS encoded data for debugging
        log("Reed-Solomon encoding applied to image data", debug)

        symbols, padding, original_bit_len = digital_modulation(rs_img_data, M=16) 
        # print(symbols)  # Log first 64 symbols for debugging

        log(f"Digital modulation applied to image data, first 64 symbols: {symbols[:64]}", debug)

        
        packet_data = create_message(symbols, padding, M=16, sps=10)


        if debug and i < 5:  # Visualize only the first 5 packets
            plt.figure(figsize=(10, 5))
            plt.plot(packet_data[128:256], marker='o', linestyle='-', markersize=3)
            plt.title("Digital Modulation Symbols")
            plt.xlabel("Symbol Index")
            plt.ylabel("Symbol Value")
            plt.grid()
            plt.show()

    print(f"Total processing time: {time.time() - time_start:.2f} seconds")








if __name__ == "__main__":
    debug_mode = "--debug" in sys.argv
    main(debug=debug_mode)
    log("Image processing complete.", debug=debug_mode)