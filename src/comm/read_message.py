import numpy as np
import math, sys, os

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.comm.digital_mod import digital_demodulation

HEADER_LEN_BYTES = 4 

def read_message(message: np.ndarray, M: int, sps: int) -> bytes:
    """
    Read a message by downsampling the repeated symbols.
    
    Args:
        message (np.ndarray): The message with repeated symbols.
        M (int): Modulation order.
        sps (int): Samples per symbol.

    Returns:
        np.ndarray: The downsampled symbols.
    """

    # Downsample the message by taking every sps/2 sample
    # if sps is 10,
    # we take every 2-9 sample to get the original symbols (avg)
    # 5, 10, 15, 20, ... -> 0, 1, 2, 3, ...
    # avg(1-9), avg(11-19), avg(21-29), ...
    offset = sps // 2

    sample_avg_range = 3

    start = 2


    L = int(math.log2(M))

    # how many symbols the header occupies
    header_bits = HEADER_LEN_BYTES * 8
    header_symbols_len = math.ceil(header_bits / L)

    # how many samples the header occupies
    header_samples_len = header_symbols_len * sps

    # extract the header samples
    header_samples = message[:header_samples_len]

    # header_symbols = header_samples[offset::sps] # this is the single downsampled header symbols

    header_symbols = np.array([np.mean(header_samples[i : i + sample_avg_range]) 
                        for i in range(start, len(header_samples), sps)])


    # demodulate the header symbols to get the padding length
    padding_len_bytes = digital_demodulation(header_symbols, M, original_bit_len=header_bits)

    padding_len = int.from_bytes(padding_len_bytes, 'big')


    # extract the data samples
    data_samples = message[header_samples_len:]

    print(len(data_samples), padding_len, len(message))

    # data_symbols = data_samples[offset::sps] # this is the single downsampled data symbols

    data_symbols = np.array([np.mean(data_samples[i : i + sample_avg_range]) 
                    for i in range(start, len(data_samples), sps)])

    total_data_bits = len(data_symbols) * L
    print(f"Total data bits: {total_data_bits}, Padding length: {padding_len}")
    original_data_bit_len = total_data_bits - padding_len

    original_data = digital_demodulation(data_symbols, M, original_bit_len=original_data_bit_len)

    return original_data

    