import numpy as np
import math

def digital_modulation(data: bytes, M: int) -> tuple[np.ndarray, int, int]:
    """
    The updated QAM modulation function.
    Map input bytes into M-QAM complex symbols.
    Returns (symbols, pad_bits, original_bit_length).
    """

    # unpack the bytes into bits
    bits = np.unpackbits(np.frombuffer(data, dtype=np.uint8), bitorder="big")
    original_bit_len = len(bits)

    L = int(math.log2(M))
    if L % 2 != 0:
        # ensure that M is a perfect square (e.g. 16, 64, 256)
        raise ValueError("M must be a perfect square (e.g. 16, 64, 256) for rectangular QAM")
    
    # pad the bits to make it a multiple of L
    pad = (-len(bits)) % L
    if pad:
        bits = np.pad(bits, (0, pad), mode="constant")

    # reshape into groups of L bits
    bits_2d = bits.reshape(-1, L)


    # split each group into I‑bits and Q‑bits
    half = L // 2
    i_bits = bits_2d[:, :half]
    q_bits = bits_2d[:, half:]

    # build axis levels (e.g. for sqrt(M)=4 you get [-3, -1, 1, 3])
    m_sqrt = int(np.sqrt(M))
    levels = np.arange(m_sqrt) * 2 - (m_sqrt - 1)
    # normalize so that E[I^2] = 1
    levels = levels / np.sqrt(np.mean(levels**2))

    # convert bit‑groups to integer indices
    weight = 2 ** np.arange(half - 1, -1, -1)
    i_idx = (i_bits * weight).sum(axis=1)
    q_idx = (q_bits * weight).sum(axis=1)

    # map indices to real and imag amplitudes
    i_sym = levels[i_idx]
    q_sym = levels[q_idx]

    # combine and normalize total power to 1
    symbols = (i_sym + 1j * q_sym) / math.sqrt(2)

    return symbols.astype(np.complex64), pad, original_bit_len


def digital_demodulation(symbols: np.ndarray, M: int, original_bit_len: int) -> bytes:
    """
    The demodulation function for M-QAM symbols.
    """

    L = int(math.log2(M))
    half = L // 2

    # rebuild axis levels and same normalization
    m_sqrt = int(np.sqrt(M))
    levels = np.arange(m_sqrt) * 2 - (m_sqrt - 1)
    levels = levels / np.sqrt(np.mean(levels**2))

    # undo the sqrt(2) power normalization
    symbols = symbols * math.sqrt(2)

    # separate I and Q
    i_sym = symbols.real
    q_sym = symbols.imag

    # find nearest level on each axis
    i_idx = np.argmin(np.abs(i_sym[:, None] - levels), axis=1)
    q_idx = np.argmin(np.abs(q_sym[:, None] - levels), axis=1)

    # convert indices back to bits
    weight = 2 ** np.arange(half - 1, -1, -1)
    i_bits = ((i_idx[:, None] & weight) != 0).astype(np.uint8)
    q_bits = ((q_idx[:, None] & weight) != 0).astype(np.uint8)

    # re‑stack, flatten, and trim padding away
    bits = np.hstack([i_bits, q_bits]).ravel()[:original_bit_len]

    # pack back into bytes
    return np.packbits(bits, bitorder="big").tobytes()







# def digital_modulation(data: bytes, M: int) -> tuple[np.ndarray, int]:
#     """
#     The updated PAM modulation function.
#     """

#     bits = np.unpackbits(np.frombuffer(data, dtype=np.uint8), bitorder="big")
#     original_bit_len = len(bits)
    
#     L = int(math.log2(M))
#     pad = (-len(bits)) % L

#     if pad > 0:
#         bits = np.pad(bits, (0, pad), mode='constant')

#     # reshape the bits into groups of L bits
#     # so we can assign each group to a symbol
#     groups = bits.reshape(-1, L)

#     # the levels of the modulation
#     # for M=16, they are -3, -1, 1, 3
#     levels = np.arange(M)*2 - (M-1)


#     # normalize the levels
#     # 1/M |Si|^2 = 1
#     levels = levels / np.sqrt(np.mean(levels**2))

#     # convert the groups of bits to symbols
#     # calculate the weighted sum
#     symbols = np.sum(groups * (2 ** np.arange(L)[::-1]), axis=1)

#     modulated_signal = levels[symbols]

#     return modulated_signal.astype(np.float32), pad



# def digital_demodulation(symbols: np.ndarray, M: int, original_bit_len: int) -> bytes:
#     """
#     Demodulate the symbols back to bytes.
    
#     Args:
#         symbols (np.ndarray): The modulated symbols.
#         M (int): The modulation order.
#         original_bit_len (int): The original number of bits before padding.
    
#     Returns:
#         bytes: The demodulated data.
#     """
#     levels = np.arange(M) * 2 - (M - 1)
#     levels = levels / np.sqrt(np.mean(levels**2))

#     L = int(math.log2(M))

#     # Find the closest level for each symbol
#     indices = np.argmin(np.abs(symbols[:, None] - levels), axis=1)

#     # Convert indices to L-bit groups
#     # (indices[:, None] >> np.arange(L-1, -1, -1)) creates a 2D array where each
#     # row contains the bits of the corresponding index.
#     bit_masks = 1 << np.arange(L - 1, -1, -1)

#     bits_2d = (indices[:, None] & bit_masks) != 0
#     bits_2d = bits_2d.astype(np.uint8)

#     # Flatten the 2D array of bits and trim to the original length
#     bits = bits_2d.flatten()[:original_bit_len]

#     return np.packbits(bits, bitorder="big").tobytes()


   