# The main script for ShinWave sender application
# This script will send a compressed image to the receiver

import os
import argparse
from src.image.compress_jpg import compress_jpg, read_image_flatten
from src.fec import apply_fec_to_image

INPUT_IMG = "assets/test_1_original.jpg" 
OUTPUT_IMG = "assets/.output.jpg.tmp"

def main(debug=False):
    os.makedirs(os.path.dirname(OUTPUT_IMG), exist_ok=True)
    
    if debug:
        print("[DEBUG] Starting image compression...")
    else:
        print("Starting image compression...")

    compress_jpg(INPUT_IMG, OUTPUT_IMG, quality=75)

    if debug:
        print(f"[DEBUG] Image compressed and saved to {OUTPUT_IMG}")
    else:
        print(f"Image compressed and saved to {OUTPUT_IMG}")

    img_data = read_image_flatten(OUTPUT_IMG)
    
    if debug:
        print(f"[DEBUG] {img_data[:50]}")
    
    # Apply FEC to image data
    rs_img_data = apply_fec_to_image(img_data)
    
    if debug:
        print(f"[DEBUG] FEC applied successfully")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='ShinWave sender application')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    args = parser.parse_args()
    
    debug_mode = args.debug
    main(debug=debug_mode)
