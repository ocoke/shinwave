import numpy as np
import math

def digital_modulation(data: bytes, M: int) -> np.ndarray:

    bits = np.unpackbits(np.frombuffer(data, dtype=np.uint8), bitorder="big")
    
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

    return modulated_signal.astype(np.float32)





