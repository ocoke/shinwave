# The main script for ShinWave sender application
# This script will send a compressed image to the receiver

import os
from src.image.compress_jpg import compress_jpg, read_image_flatten

INPUT_IMG = "assets/test_1_original.jpg" 
OUTPUT_IMG = "assets/.tmp.output.jpg"

def main():
    os.makedirs(os.path.dirname(OUTPUT_IMG), exist_ok=True)
    
    print("Starting image compression...")

    compress_jpg(INPUT_IMG, OUTPUT_IMG, quality=75)

    print(f"Image compressed and saved to {OUTPUT_IMG}")

    img_data = read_image_flatten(OUTPUT_IMG)
