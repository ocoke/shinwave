import numpy as np
import os
import pickle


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
            original_message = gf_matrix_multiply_fast(G_inv, received_data)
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


_gf_log_array = np.array(gf_log, dtype=np.uint16)
_gf_exp_array = np.array(gf_exp, dtype=np.uint8)

def gf_matrix_multiply_fast(A, b):
    """Ultra-fast matrix multiply using global lookup tables."""
    global _gf_log_array, _gf_exp_array
    
    b_array = np.array(b, dtype=np.uint8)
    result = np.zeros(A.shape[0], dtype=np.uint8)
    
    # Use pre-computed global arrays
    A_nonzero = A != 0
    b_nonzero = b_array != 0
    
    for i in range(A.shape[0]):
        row_mask = A_nonzero[i, :] & b_nonzero
        if np.any(row_mask):
            A_vals = A[i, row_mask]
            b_vals = b_array[row_mask]
            log_sum = (_gf_log_array[A_vals] + _gf_log_array[b_vals]) % 255
            mult_results = _gf_exp_array[log_sum]
            result[i] = np.bitwise_xor.reduce(mult_results) if len(mult_results) > 0 else 0
    
    return result.tolist()

# chatgpt did the inverse logic bc i was lazy + the matrix multiply



cached_inverse = None

def load_matrix_from_cache():
    """Load the pre-computed matrix inverse from disk."""
    # Look for cache file in project root
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    cache_file = os.path.join(project_root, "src/utils/rs_matrix_inverse_cache.pkl")
    
    try:
        if os.path.exists(cache_file):
            with open(cache_file, 'rb') as f:
                matrix = pickle.load(f)
            print("Loaded Reed-Solomon matrix inverse from cache")
            return matrix
    except Exception as e:
        print(f"Warning: Failed to load matrix cache: {e}")
    
    return None

def get_cached_inverse():
    global cached_inverse
    if cached_inverse is None:
        # Try to load from disk cache first
        cached_inverse = load_matrix_from_cache()
        
        if cached_inverse is None:
            # Fallback: compute on-demand (for development/first-time setup)
            print("No cache found. Computing Reed-Solomon matrix inverse...")
            print("This will take ~6 seconds (only happens once)...")
            k, n = 223, 255
            G = create_reed_solomon_generator_matrix(k, n, 256)
            G_sub = G[:k, :]
            cached_inverse = gf_matrix_inverse(G_sub)
            
            if cached_inverse is not None:
                print("Matrix computed successfully")
                print("Tip: Run 'python generate_rs_cache.py' to create a persistent cache")
    
    return cached_inverse

def gf_matrix_inverse(A):
    n = A.shape[0]
    aug = np.zeros((n, 2*n), dtype=np.uint8)
    aug[:, :n] = A
    for i in range(n):
        aug[i,i+n]=1
    gf_log_np = np.array(gf_log, dtype=np.uint16)
    gf_exp_np = np.array(gf_exp, dtype=np.uint8)
    
    # Gaussian elimination, [1,0,0].. [0,1,0].. [0,0,1] 
    for i in range(n):
        pivot_row = i
        for j in range(i, n):
            if aug[j, i] != 0:
                pivot_row = j
                break
    
        if aug[pivot_row, i] == 0:
            return None
        
        if pivot_row != i:
            aug[i], aug[pivot_row] = aug[pivot_row].copy(), aug[i].copy()
        
        pivot = aug[i, i]
        if pivot == 0:
            return None
        pivot_inv = gf_exp_np[(255 - gf_log_np[pivot]) % 255] if pivot != 1 else 1
        
        nonzero_mask = aug[i] !=0
        if pivot!=1:
            aug[i,nonzero_mask] = gf_exp_np[(gf_log_np[aug[i,nonzero_mask]] + gf_log_np[pivot_inv]) % 255]
        
        for j in range(n):
            if j != i and aug[j, i] != 0:
                factor = aug[j, i]
                for k in range(2*n):
                    if aug[i,k]!=0:
                        mult_result = gf_exp_np[(gf_log_np[factor] + gf_log_np[aug[i, k]]) % 255]
                        aug[j,k] ^= mult_result
    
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
        encoded_symbols = gf_matrix_multiply_fast(G, chunk_symbols)
        encoded_chunks.append(bytes(encoded_symbols))
    
    return b''.join(encoded_chunks)






def decode_image_data(encoded_data: bytes) -> bytes:
    k = 223
    n = 255
    
    # pre-compute
    G_inv = get_cached_inverse()
    
    if G_inv is None:
        raise ValueError("Failed to compute inverse of generator matrix.")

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






