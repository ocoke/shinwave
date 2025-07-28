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
    
    k = G.shape[0]
    n = G.shape[1]
    
    # Convert received bytes to symbols
    received_symbols = list(received)
    
    # If we have enough symbols (k), try to decode
    if len(received_symbols) >= k:
        # Take first k symbols as received data
        received_data = received_symbols[:k]
        
        G_sub = G[:, :k]
        
        try:
            G_inv = gf_matrix_inverse(G_sub)
            if G_inv is not None:
                original_message = gf_matrix_multiply(G_inv, received_data)
                return bytes(original_message)
        except:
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
    result = []
    for i in range(A.shape[0]):
        sum_val = 0
        for j in range(A.shape[1]):
            if A[i, j] == 0 or b[j] == 0:
                mult_result = 0
            else:
                mult_result = gf_exp[(gf_log[A[i, j]] + gf_log[b[j]]) % 255]
            sum_val = sum_val ^ mult_result
        result.append(sum_val)
    return result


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
    
    encoded_chunks = []
    
    for i in range(0, len(image_data), k):
        chunk = image_data[i:i + k]
        if len(chunk) < k:
            chunk = chunk + b'\x00' * (k - len(chunk))
        
        chunk_symbols = list(chunk)
        encoded_symbols = gf_matrix_multiply(G, chunk_symbols)
        encoded_chunks.append(bytes(encoded_symbols))
    
    return b''.join(encoded_chunks)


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



