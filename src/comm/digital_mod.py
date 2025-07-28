import numpy as np
import math

def digital_modulation(data: bytes, M: int) -> tuple[np.ndarray, int]:

    bits = np.unpackbits(np.frombuffer(data, dtype=np.uint8), bitorder="big")
    original_bit_len = len(bits)
    
    L = int(math.log2(M))
    pad = (-len(bits)) % L

    if pad > 0:
        bits = np.pad(bits, (0, pad), mode='constant')

    # reshape the bits into groups of L bits
    # so we can assign each group to a symbol
    groups = bits.reshape(-1, L)

    # the levels of the modulation
    # for M=4, they are -3, -1, 1, 3
    levels = np.arange(M)*2 - (M-1)


    # normalize the levels
    # 1/M |Si|^2 = 1
    levels = levels / np.sqrt(np.mean(levels**2))

    # convert the groups of bits to symbols
    # calculate the weighted sum
    symbols = np.sum(groups * (2 ** np.arange(L)[::-1]), axis=1)

    modulated_signal = levels[symbols]

    return modulated_signal.astype(np.float32), original_bit_len



def digital_demodulation(symbols: np.ndarray, M: int, original_bit_len: int) -> bytes:
    """
    Demodulate the symbols back to bytes.
    
    Args:
        symbols (np.ndarray): The modulated symbols.
        M (int): The modulation order.
        original_bit_len (int): The original number of bits before padding.
    
    Returns:
        bytes: The demodulated data.
    """
    levels = np.arange(M) * 2 - (M - 1)
    levels = levels / np.sqrt(np.mean(levels**2))

    L = int(math.log2(M))

    # Find the closest level for each symbol
    indices = np.argmin(np.abs(symbols[:, None] - levels), axis=1)

    # Convert indices to L-bit groups
    # (indices[:, None] >> np.arange(L-1, -1, -1)) creates a 2D array where each
    # row contains the bits of the corresponding index.
    bit_masks = 1 << np.arange(L - 1, -1, -1)

    bits_2d = (indices[:, None] & bit_masks) != 0
    bits_2d = bits_2d.astype(np.uint8)

    # Flatten the 2D array of bits and trim to the original length
    bits = bits_2d.flatten()[:original_bit_len]

    return np.packbits(bits, bitorder="big").tobytes()


   