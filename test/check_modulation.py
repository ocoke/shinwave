import numpy as np
import math, sys, os

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.comm.digital_mod import digital_modulation, digital_demodulation
from src.comm.create_message import create_message
from src.comm.read_message import read_message

# Generate random bits and convert to bytes (as expected by digital_modulation)
bits = np.random.randint(0, 2, 1000)
data_bytes = np.packbits(bits, bitorder="big").tobytes()

# Modulate the data
symbols, padding, original_bit_len = digital_modulation(data_bytes, M=16)
message = create_message(symbols, padding=padding, M=16, sps=10)

# Read the message back (this returns bytes)
decoded_data_bytes = read_message(message, M=16, sps=10)

# Compare the original data with decoded data
assert data_bytes == decoded_data_bytes, "Decoded data bytes do not match original data bytes"

# Also test the bit-level comparison
decoded_bits = np.unpackbits(np.frombuffer(decoded_data_bytes, dtype=np.uint8), bitorder="big")[:len(bits)]
assert np.array_equal(bits, decoded_bits), "Decoded bits do not match original bits"