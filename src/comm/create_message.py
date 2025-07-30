import numpy as np
import math, sys, os

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.comm.digital_mod import digital_modulation

# Create message 

HEADER_LEN_BYTES = 4 

def create_message(symbols: np.ndarray, padding: int, M: int, sps: int) -> np.ndarray:
    """
    Create a message from the modulated symbols by repeating each symbol sps times.
    
    Args:
        symbols (np.ndarray): The modulated symbols.
        sps (int): Samples per symbol.
    
    Returns:
        np.ndarray: The message with each symbol repeated sps times.
    """
    header_data = padding.to_bytes(HEADER_LEN_BYTES, 'big') # store the padding length in the header
    header_symbols, _, _ = digital_modulation(header_data, M)  # Modulate the header data

    final_symbols = np.concatenate([header_symbols, symbols])

    
    # rectangular pulse shaping
    message = np.repeat(final_symbols, sps)
    return message.astype(np.complex64)