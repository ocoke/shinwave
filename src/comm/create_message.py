import numpy as np
import math

# Create message 

def create_message(symbols: np.ndarray, sps: int) -> np.ndarray:
    """
    Create a message from the modulated symbols by repeating each symbol sps times.
    
    Args:
        symbols (np.ndarray): The modulated symbols.
        sps (int): Samples per symbol.
    
    Returns:
        np.ndarray: The message with each symbol repeated sps times.
    """
    # Repeat each symbol sps times
    
    # rectangular pulse shaping
    message = np.repeat(symbols, sps)
    return message.astype(np.float32)