# Compress JPG images

import os
import struct
import numpy as np
from PIL import Image

max_size = 1080

# for album
# max_size = 128


def compress_jpg(input_path: str, output_path: str, quality=50) -> bool:
    with Image.open(input_path) as img:
        img = img.convert("RGB")
        while img.height > max_size:
            img = img.resize((img.width // 2, img.height // 2), Image.LANCZOS)
        img.save(output_path, "JPEG", quality=quality, optimize=True)
        print(f"Compressed {input_path} and saved to {output_path} with quality={quality}")
        return True

def read_image_flatten(file_path: str) -> bytes:
    """
    Reads a JPEG image and returns its flattened byte representation,
    including the shape of the image and padding in the header.
    """
    # read jpg as bytes
    # INPUT: file_path: str
    # OUTPUT: bytes: the header and the flattened image data

    img = Image.open(file_path).convert('RGB')
    arr = np.array(img, dtype=np.uint8)

    # get the shape of the image
    H, W, C = arr.shape

    # flatten the image
    data = arr.flatten()

    # the number of symbols for reed-solomon encoding
    k = 223

    # the padding of 0 that we need to add so that the length of data is a multiple of k
    # because the reed-solomon function is not handling this
    pad_len = (-len(data)) % k

    flat = np.concatenate([data, np.zeros(pad_len, dtype=np.uint8)])

    # put the shape and length of padding into the header
    header = struct.pack('>4I', H, W, C, pad_len)  

    return header + flat.tobytes()


def read_image_compressed(file_path: str) -> bytes:
    """
    Reads the raw compressed bytes of a JPEG file and adds a header 
    with padding information for FEC.
    """

    with open(file_path, 'rb') as f:
        compressed_data = f.read()

    # the fec block size, 223 for now (255 - 32)
    k = 223

    # add padding to the compressed data
    pad_len = (-len(compressed_data)) % k
    padding = bytes([0] * pad_len)

    # the header contains the padding length
    header = struct.pack('>I', pad_len)  

    # return the bit
    return header + compressed_data + padding


if __name__ == "__main__":
    input_file = "assets/test_1_original.jpg"  # Replace with your input file path
    output_file = "assets/output.jpg"  # Replace with your desired output file path
    compress_jpg(input_file, output_file, quality=75)
    print("Compression complete.")