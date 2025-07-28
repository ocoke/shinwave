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


def decode_rs_erasure(received, G_inv, k): # It no longer needs G or field_size
    """
    Decodes a message chunk using the pre-computed inverse of the generator sub-matrix.
    """
    received_symbols = list(received)
    
    if len(received_symbols) >= k:
        received_data = received_symbols[:k]
        try:
            # Directly use the provided inverse. No slow calculation here.
            # You would also pass the pre-computed lookup tables here for max speed.
            original_message = gf_matrix_multiply(G_inv, received_data)
            return bytes(original_message)
        except Exception:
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

# Pre-compute Reed-Solomon generator matrix and its inverse for performance
# This avoids recomputing the same matrix inverse for every decode operation
_RS_K = 223
_RS_N = 255
_RS_FIELD_SIZE = 256

# Cache for the generator matrix and its inverse
_cached_G = None
_cached_G_inv = None

def _ensure_rs_matrices():
    """Ensure the Reed-Solomon matrices are computed and cached."""
    global _cached_G, _cached_G_inv
    if _cached_G is None or _cached_G_inv is None:
        _cached_G = create_reed_solomon_generator_matrix(_RS_K, _RS_N, _RS_FIELD_SIZE)
        G_sub = _cached_G[:_RS_K, :]  # Create the k x k sub-matrix
        _cached_G_inv = gf_matrix_inverse(G_sub)  # Calculate the inverse once
        if _cached_G_inv is None:
            raise ValueError("Failed to compute inverse of generator matrix.")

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
    # Use cached matrices for better performance
    _ensure_rs_matrices()
    k = _RS_K
    n = _RS_N
    
    G = _cached_G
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
    # Use cached matrices for much better performance
    _ensure_rs_matrices()
    k = _RS_K
    n = _RS_N
    
    # Use pre-computed matrices instead of computing them each time
    G_inv = _cached_G_inv

    decoded_chunks = []
    
    # faster loop
    for i in range(0, len(encoded_data), n):
        chunk = encoded_data[i:i + n]
        if len(chunk) != n:
            # Handle padding or error appropriately
            continue
        
        # Pass the pre-computed inverse into the function
        decoded_chunk = decode_rs_erasure(chunk, G_inv, k)
        if decoded_chunk is None:
            raise ValueError("Failed to decode chunk")
        
        decoded_chunks.append(decoded_chunk)
    
    return b''.join(decoded_chunks)


def apply_fec_to_image(image_bytes: bytes) -> bytes:
    # apply fec to image data
    return encode_image_data(image_bytes)


# Initialize the cached matrices when the module is loaded
_ensure_rs_matrices()
