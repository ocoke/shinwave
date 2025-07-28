# Compress JPG images

import os
import numpy as np
from PIL import Image

max_size = 1080


def compress_jpg(input_path, output_path, quality=50):
    with Image.open(input_path) as img:
        img = img.convert("RGB")
        while img.height > max_size:
            img = img.resize((img.width // 2, img.height // 2), Image.LANCZOS)
        img.save(output_path, "JPEG", quality=quality, optimize=True)
        print(f"Compressed {input_path} and saved to {output_path} with quality={quality}")

def read_image(file_path):
    # read jpg as bytes
    # INPUT: file_path: str
    # OUTPUT: list of pixel values
    img = Image.open('image.png').convert('RGB')
    data = np.array(img).flatten().tolist()
    return data
 

if __name__ == "__main__":
    input_file = "assets/test_1_original.jpg"  # Replace with your input file path
    output_file = "assets/output.jpg"  # Replace with your desired output file path
    compress_jpg(input_file, output_file, quality=75)
    print("Compression complete.")