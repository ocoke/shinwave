import numpy as np


def create_reed_solomon_generator_matrix(k, n, field_size):
    """
    Creates a Reed-Solomon generator matrix of size n x k.
    The elements must be from the field of size field_size.
    Field_size must be a prime.
    """
    # for field of 2^8
    if field_size != 256:
        raise ValueError("Field size must be 256 for GF(2^8)")
    
    G = np.zeros((n, k), dtype=np.uint8)
    
    for i in range(n):
        for j in range(k):
            G[i, j] = gf_exp[((i * j) % 255)]
    
    return G


def decode_rs_erasure(received, G, field_size):
    """
    Output the original message if it can be decoded.
    Otherwise, output None.
    """
    if field_size != 256:
        raise ValueError("Field size must be 256 for GF(2^8)")
    
    # Correctly define n and k from G's shape (n, k)
    n, k = G.shape[0], G.shape[1]  # n will be 255, k will be 223
    
    received_symbols = list(received)
    
    # We need at least k symbols to reconstruct the message.
    # For simple erasure decoding, we assume the first k symbols are correct.
    if len(received_symbols) >= k:
        # Take the first k symbols from the received chunk
        received_data = received_symbols[:k]
        
        # Take the first k rows of G to create a square (k x k) sub-matrix
        G_sub = G[:k, :]  # G_sub is now a (223, 223) matrix
        
        try:
            # Invert the k x k sub-matrix
            G_inv = gf_matrix_inverse(G_sub)
            if G_inv is not None:
                # Multiply the inverse by the received data to get the original message
                # Note: You could use your gf_matrix_multiply_optimized here if you pass in the lookup tables
                original_message = gf_matrix_multiply(G_inv, received_data)
                return bytes(original_message)
        except Exception:
            # If any error occurs during inversion or multiplication, fail gracefully
            pass
    
    return None

# math that i totally didn't get from the internet
gf_exp = [0] * 256
gf_log = [0] * 256

#totally didnt have chatgpt help me do init_gf LMAO

def init_gf():
    x = 1
    for i in range(255):
        gf_exp[i] = x
        gf_log[x] = i
        x = (x << 1) ^ (0x11d if x & 0x80 else 0)
    gf_exp[255] = gf_exp[0]

init_gf()

# chatgpt did the inverse logic bc i was lazy + the matrix multiply

def gf_matrix_multiply(A, b):
    # Convert inputs to numpy arrays
    b_array = np.array(b, dtype=np.uint8)
    
    # Pre-convert gf_log and gf_exp to numpy arrays for faster access
    gf_log_array = np.array(gf_log, dtype=np.uint16)
    gf_exp_array = np.array(gf_exp, dtype=np.uint8)
    
    # Initialize result
    result = np.zeros(A.shape[0], dtype=np.uint8)
    
    # Find all non-zero elements in A and b to avoid zero multiplication
    A_nonzero = A != 0
    b_nonzero = b_array != 0
    
    # For each row of A
    for i in range(A.shape[0]):
        # Get non-zero elements for this row
        row_mask = A_nonzero[i, :] & b_nonzero
        
        if np.any(row_mask):
            # Get the values
            A_vals = A[i, row_mask]
            b_vals = b_array[row_mask]
            
            # Galois field multiplication: gf_exp[(gf_log[a] + gf_log[b]) % 255]
            log_sum = (gf_log_array[A_vals] + gf_log_array[b_vals]) % 255
            mult_results = gf_exp_array[log_sum]
            
            # XOR reduction
            result[i] = np.bitwise_xor.reduce(mult_results) if len(mult_results) > 0 else 0
    
    return result.tolist()


def gf_matrix_inverse(A):
    n = A.shape[0]
    # Create augmented matrix [A|I]
    aug = np.zeros((n, 2*n), dtype=np.uint8)
    aug[:, :n] = A
    for i in range(n):
        aug[i, n+i] = 1
    
    # Gaussian elimination, [1,0,0].. [0,1,0].. [0,0,1] 
    for i in range(n):
        pivot_row = i
        for j in range(i+1, n):
            if aug[j, i] != 0:
                pivot_row = j
                break
        
        if aug[pivot_row, i] == 0:
            return None
        
        if pivot_row != i:
            aug[i], aug[pivot_row] = aug[pivot_row].copy(), aug[i].copy()
        
        pivot = aug[i, i]
        # Division in GF(2^8)
        if pivot == 0:
            return None
        pivot_inv = gf_exp[(gf_log[1] - gf_log[pivot]) % 255]
        for j in range(2*n):
            # Multiplication in GF(2^8)
            if aug[i, j] == 0 or pivot_inv == 0:
                aug[i, j] = 0
            else:
                aug[i, j] = gf_exp[(gf_log[aug[i, j]] + gf_log[pivot_inv]) % 255]
        
        for j in range(n):
            if j != i and aug[j, i] != 0:
                factor = aug[j, i]
                for k in range(2*n):
                    # Addition in GF(2^8) is XOR
                    # Multiplication in GF(2^8)
                    if factor == 0 or aug[i, k] == 0:
                        mult_result = 0
                    else:
                        mult_result = gf_exp[(gf_log[factor] + gf_log[aug[i, k]]) % 255]
                    aug[j, k] = aug[j, k] ^ mult_result
    
    return aug[:, n:]


def encode_image_data(image_data: bytes) -> bytes:

    k = 223
    n = 255
    
    G = create_reed_solomon_generator_matrix(k, n, 256)
    G_T = G.T  # Pre-compute transpose once
    
    # Pre-convert gf_log and gf_exp to numpy arrays once
    gf_log_array = np.array(gf_log, dtype=np.uint16)
    gf_exp_array = np.array(gf_exp, dtype=np.uint8)
    
    encoded_chunks = []
    
    # Process chunks efficiently
    for i in range(0, len(image_data), k):
        chunk = image_data[i:i + k]
        if len(chunk) < k:
            chunk = chunk + b'\x00' * (k - len(chunk))
        
        chunk_symbols = np.array(list(chunk), dtype=np.uint8)
        
        # Optimized matrix multiplication
        encoded_symbols = gf_matrix_multiply_optimized(G, chunk_symbols, gf_log_array, gf_exp_array)
        encoded_chunks.append(bytes(encoded_symbols))
    
    return b''.join(encoded_chunks)


def gf_matrix_multiply_optimized(A, b, gf_log_array, gf_exp_array):
    """Optimized galois field matrix multiplication with pre-computed lookup tables."""
    # Find all non-zero elements in A and b to avoid zero multiplication
    A_nonzero = A != 0
    b_nonzero = b != 0
    
    # Initialize result
    result = np.zeros(A.shape[0], dtype=np.uint8)
    
    # For each row of A
    for i in range(A.shape[0]):
        # Get non-zero elements for this row
        row_mask = A_nonzero[i, :] & b_nonzero
        
        if np.any(row_mask):
            # Get the values
            A_vals = A[i, row_mask]
            b_vals = b[row_mask]
            
            # Galois field multiplication: gf_exp[(gf_log[a] + gf_log[b]) % 255]
            log_sum = (gf_log_array[A_vals] + gf_log_array[b_vals]) % 255
            mult_results = gf_exp_array[log_sum]
            
            # XOR reduction
            result[i] = np.bitwise_xor.reduce(mult_results) if len(mult_results) > 0 else 0
    
    return result.tolist()


def decode_image_data(encoded_data: bytes) -> bytes:
    k = 223
    n = 255
    
    G = create_reed_solomon_generator_matrix(k, n, 256)
    
    decoded_chunks = []
    
    for i in range(0, len(encoded_data), n):
        chunk = encoded_data[i:i + n]
        if len(chunk) != n:
            raise ValueError(f"Invalid chunk size: {len(chunk)}")
        
        decoded_chunk = decode_rs_erasure(chunk, G, 256)
        if decoded_chunk is None:
            raise ValueError("Failed to decode chunk")
        
        decoded_chunks.append(decoded_chunk)
    
    return b''.join(decoded_chunks)


def apply_fec_to_image(image_bytes: bytes) -> bytes:
    # apply fec to image data
    return encode_image_data(image_bytes)



