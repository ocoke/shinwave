import numpy as np

def read_message(message: np.ndarray, sps: int) -> np.ndarray:
    """
    Read a message by downsampling the repeated symbols.
    
    Args:
        message (np.ndarray): The message with repeated symbols.
        sps (int): Samples per symbol.
    
    Returns:
        np.ndarray: The downsampled symbols.
    """
    # Downsample the message by taking every sps/2 sample
    # if sps is 10,
    # we take every 5th sample to get the original symbols
    # 5, 10, 15, 20, ... -> 0, 1, 2, 3, ...

    offset = sps // 2
    downsampled_symbols = message[offset::sps]
    return downsampled_symbols.astype(np.float32)


    